from unittest.mock import MagicMock

import pytest

from app.models.maquina import Maquina
from app.models.repuesto import Repuesto
from app.models.reserva import EstadoReserva, ReservaRepuesto
from app.models.scanner import TipoEntidadQR
from app.models.tarea import EstadoTarea, PrioridadTarea, Tarea, TareaCreate, TipoTarea
from app.models.usuario import RolUsuario, Usuario
from app.services.scanner_service import ScannerService
from app.services.tarea_service import TareaService


def _tarea(estado: EstadoTarea = EstadoTarea.PENDIENTE, progreso: int = 0, tid: int = 1) -> Tarea:
    return Tarea(
        id=tid,
        codigo=f"TAR-{tid:03d}",
        titulo="Preventivo cabezal",
        descripcion="Cambio programado",
        maquina_id=1,
        tecnico_asignado_id=2,
        prioridad=PrioridadTarea.ALTA,
        tipo=TipoTarea.PREVENTIVO,
        estado=estado,
        fecha_limite="2026-12-20",
        progreso=progreso,
    )


def _maquina() -> Maquina:
    return Maquina(id=1, codigo="MAQ-01", nombre="Envasadora 01", tipo="Env", sector="A", estado="Operativa")


def _usuario() -> Usuario:
    return Usuario(id=2, username="tec", nombre="Carlos", rol=RolUsuario.MANTENIMIENTO, password_hash="x", activo=True)


def test_tarea_listar_con_y_sin_maquina_y_tecnico():
    repo = MagicMock()
    repo.listar.return_value = [
        (_tarea(tid=1), _maquina(), _usuario()),
        (_tarea(tid=2), None, None),
    ]
    svc = TareaService(repo)
    res = svc.listar()
    assert res[0].maquina == "Envasadora 01"
    assert res[0].tecnico_asignado == "Carlos"
    assert res[1].maquina == "Máquina no encontrada"
    assert res[1].codigo_maquina == "N/A"
    assert res[1].tecnico_asignado == "Sin asignar"


def test_tarea_obtener_por_id_ok_y_error():
    repo = MagicMock()
    repo.obtener_por_id.return_value = (_tarea(), _maquina(), _usuario())
    svc = TareaService(repo)
    assert svc.obtener_por_id(1).codigo == "TAR-001"

    repo.obtener_por_id.return_value = None
    with pytest.raises(ValueError):
        svc.obtener_por_id(99)


def test_tarea_crear_delega_y_retorna_read():
    repo = MagicMock()
    t = _tarea(tid=5)
    repo.crear.return_value = t
    repo.obtener_por_id.return_value = (t, _maquina(), _usuario())
    svc = TareaService(repo)
    dto = svc.crear(
        TareaCreate(codigo="TAR-005", titulo="Rev", descripcion="D", maquina_id=1, tecnico_asignado_id=2)
    )
    assert dto.id == 5


def test_tarea_actualizar_progreso_inexistente_lanza_value_error():
    repo = MagicMock()
    repo.session = MagicMock()
    repo.session.exec.return_value.first.return_value = None
    svc = TareaService(repo)
    with pytest.raises(ValueError):
        svc.actualizar_progreso(999, 50)
    repo.session.rollback.assert_called_once()


def test_tarea_actualizar_progreso_cero_pendiente_y_clamp_negativo():
    repo = MagicMock()
    t = _tarea(estado=EstadoTarea.EN_CURSO, progreso=20)
    repo.session = MagicMock()
    repo.session.exec.return_value.first.return_value = t
    repo.obtener_por_id.return_value = (t, _maquina(), _usuario())
    svc = TareaService(repo)

    res = svc.actualizar_progreso(1, -15)
    assert res.progreso == 0
    assert res.estado == EstadoTarea.PENDIENTE


def test_tarea_actualizar_progreso_parcial_en_curso():
    repo = MagicMock()
    t = _tarea(estado=EstadoTarea.PENDIENTE, progreso=0)
    repo.session = MagicMock()
    repo.session.exec.return_value.first.return_value = t
    repo.obtener_por_id.return_value = (t, _maquina(), _usuario())
    svc = TareaService(repo)

    res = svc.actualizar_progreso(1, 60, observaciones="En avance")
    assert res.progreso == 60
    assert res.estado == EstadoTarea.EN_CURSO
    assert res.observaciones == "En avance"


def test_tarea_actualizar_progreso_conserva_demorada_si_menor_a_100():
    repo = MagicMock()
    t = _tarea(estado=EstadoTarea.DEMORADA, progreso=40)
    repo.session = MagicMock()
    repo.session.exec.return_value.first.return_value = t
    repo.obtener_por_id.return_value = (t, _maquina(), _usuario())
    svc = TareaService(repo)

    res = svc.actualizar_progreso(1, 80)
    assert res.estado == EstadoTarea.DEMORADA


def test_tarea_completar_ejecuta_rn10_en_reservas_vinculadas():
    repo = MagicMock()
    t = _tarea(estado=EstadoTarea.EN_CURSO, progreso=50)
    res_vinculada = ReservaRepuesto(
        id=9, codigo="RES-9", repuesto_id=1, tarea_id=1, cantidad=3, maquina="M1", motivo="Prev", solicitante="S", estado=EstadoReserva.ACTIVA.value
    )
    session = MagicMock()
    exec1 = MagicMock()
    exec1.first.return_value = t
    exec2 = MagicMock()
    exec2.all.return_value = [res_vinculada]
    session.exec.side_effect = [exec1, exec2]
    repo.session = session
    repo.obtener_por_id.return_value = (t, _maquina(), _usuario())

    res_svc = MagicMock()
    svc = TareaService(repo, reserva_service=res_svc)
    out = svc.actualizar_progreso(1, 120, observaciones="Listo", usuario=_usuario())
    assert out.progreso == 100
    assert out.estado == EstadoTarea.COMPLETADA
    res_svc.ejecutar_sin_commit.assert_called_once()
    session.commit.assert_called_once()


def test_tarea_ya_completada_no_re_ejecuta_rn10():
    repo = MagicMock()
    t = _tarea(estado=EstadoTarea.COMPLETADA, progreso=100)
    session = MagicMock()
    session.exec.return_value.first.return_value = t
    repo.session = session
    repo.obtener_por_id.return_value = (t, _maquina(), _usuario())

    res_svc = MagicMock()
    svc = TareaService(repo, reserva_service=res_svc)
    svc.actualizar_progreso(1, 100, observaciones="Revisión", usuario=_usuario())
    res_svc.ejecutar_sin_commit.assert_not_called()


def test_tarea_completar_fallo_rn10_hace_rollback():
    repo = MagicMock()
    t = _tarea(estado=EstadoTarea.EN_CURSO, progreso=50)
    res_vinculada = ReservaRepuesto(
        id=9, codigo="RES-9", repuesto_id=1, tarea_id=1, cantidad=3, maquina="M1", motivo="Prev", solicitante="S", estado=EstadoReserva.ACTIVA.value
    )
    session = MagicMock()
    exec1 = MagicMock()
    exec1.first.return_value = t
    exec2 = MagicMock()
    exec2.all.return_value = [res_vinculada]
    session.exec.side_effect = [exec1, exec2]
    repo.session = session

    res_svc = MagicMock()
    res_svc.ejecutar_sin_commit.side_effect = RuntimeError("stock insuficiente")
    svc = TareaService(repo, reserva_service=res_svc)
    with pytest.raises(RuntimeError):
        svc.actualizar_progreso(1, 100, usuario=_usuario())
    session.rollback.assert_called_once()
    session.commit.assert_not_called()


def test_scanner_resuelve_repuesto_con_disponible_libre():
    svc = ScannerService()
    svc.repository = MagicMock()
    svc.repuesto_service.reserva_repository = MagicMock()
    rep = Repuesto(id=1, codigo="SKU-01", nombre="Rodamiento", disponible=10, minimo=4, unidad="unid.", ubicacion="A1")
    svc.repository.buscar_repuesto.return_value = rep
    svc.repuesto_service.reserva_repository.sumar_reservado_activo.return_value = 3

    res = svc.resolver_codigo(MagicMock(), "  SKU-01  ")
    assert res.encontrado is True
    assert res.tipo == TipoEntidadQR.REPUESTO
    assert res.codigo == "SKU-01"
    assert res.repuesto.reservado == 3
    assert res.repuesto.disponible_libre == 7


def test_scanner_resuelve_maquina_cuando_no_es_repuesto():
    svc = ScannerService()
    svc.repository = MagicMock()
    svc.repository.buscar_repuesto.return_value = None
    svc.repository.buscar_maquina.return_value = _maquina()

    res = svc.resolver_codigo(MagicMock(), "MAQ-01")
    assert res.encontrado is True
    assert res.tipo == TipoEntidadQR.MAQUINA
    assert res.maquina.codigo == "MAQ-01"


def test_scanner_codigo_desconocido():
    svc = ScannerService()
    svc.repository = MagicMock()
    svc.repository.buscar_repuesto.return_value = None
    svc.repository.buscar_maquina.return_value = None

    res = svc.resolver_codigo(MagicMock(), "ZZZ-999")
    assert res.encontrado is False
    assert res.tipo == TipoEntidadQR.DESCONOCIDO
    assert "ZZZ-999" in res.mensaje


def test_scanner_prioriza_repuesto_si_coincide_codigo():
    svc = ScannerService()
    svc.repository = MagicMock()
    svc.repuesto_service.reserva_repository = MagicMock()
    rep = Repuesto(id=1, codigo="DUP-01", nombre="Pieza", disponible=5, minimo=2, unidad="unid.", ubicacion="A1")
    svc.repository.buscar_repuesto.return_value = rep
    svc.repository.buscar_maquina.return_value = _maquina()
    svc.repuesto_service.reserva_repository.sumar_reservado_activo.return_value = 0

    res = svc.resolver_codigo(MagicMock(), "DUP-01")
    assert res.tipo == TipoEntidadQR.REPUESTO
    svc.repository.buscar_maquina.assert_not_called()


def test_scanner_repuesto_agotado_por_reservas_refleja_estado():
    svc = ScannerService()
    svc.repository = MagicMock()
    svc.repuesto_service.reserva_repository = MagicMock()
    rep = Repuesto(id=1, codigo="SKU-02", nombre="Filtro", disponible=4, minimo=2, unidad="unid.", ubicacion="A1")
    svc.repository.buscar_repuesto.return_value = rep
    svc.repuesto_service.reserva_repository.sumar_reservado_activo.return_value = 4

    res = svc.resolver_codigo(MagicMock(), "SKU-02")
    assert res.repuesto.disponible_libre == 0
    assert res.repuesto.estado == "Agotado"


def test_scanner_trim_espacios_vacios():
    svc = ScannerService()
    svc.repository = MagicMock()
    svc.repository.buscar_repuesto.return_value = None
    svc.repository.buscar_maquina.return_value = None
    res = svc.resolver_codigo(MagicMock(), "   ")
    assert res.codigo == ""
    assert res.encontrado is False
