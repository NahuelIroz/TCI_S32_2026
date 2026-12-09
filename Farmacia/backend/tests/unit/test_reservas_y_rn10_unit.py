from datetime import datetime, timezone
from unittest.mock import MagicMock

from fastapi import HTTPException
from pydantic import ValidationError
import pytest

from app.models.movimiento_stock import MovimientoStock
from app.models.notificacion import TipoNotificacion
from app.models.repuesto import Repuesto
from app.models.reserva import (
    EstadoReserva,
    ReservaCreate,
    ReservaEjecutarRequest,
    ReservaLiberarRequest,
    ReservaRepuesto,
)
from app.models.tarea import Tarea
from app.models.usuario import RolUsuario, Usuario
from app.services.reserva_service import ReservaService


def _usuario(rol: RolUsuario = RolUsuario.MANTENIMIENTO, nombre: str = "Carlos") -> Usuario:
    return Usuario(id=2, username="u", nombre=nombre, rol=rol, password_hash="x", activo=True)


def _repuesto(disponible: int = 10, minimo: int = 3, activo: bool = True) -> Repuesto:
    return Repuesto(
        id=1,
        codigo="SKU-01",
        nombre="Válvula 24V",
        disponible=disponible,
        minimo=minimo,
        unidad="unid.",
        ubicacion="B2",
        activo=activo,
    )


def _reserva(estado: EstadoReserva = EstadoReserva.ACTIVA, cantidad: int = 3, rid: int = 5) -> ReservaRepuesto:
    return ReservaRepuesto(
        id=rid,
        codigo=f"RES-2026-{rid:03d}",
        repuesto_id=1,
        cantidad=cantidad,
        maquina="Prensa H-12",
        fecha_programada="2026-12-20",
        motivo="Preventivo",
        solicitante="Carlos (MANTENIMIENTO)",
        estado=estado.value,
        fecha_creacion=datetime.now(timezone.utc),
    )


def _session_con_seq(tarea=None, repuesto=None):
    session = MagicMock()
    seq = {"n": 10}

    def _get(model, pk):
        if model is Tarea:
            return tarea
        if model is Repuesto:
            return repuesto
        return None

    def _add(obj):
        if getattr(obj, "id", None) is None:
            seq["n"] += 1
            obj.id = seq["n"]

    session.get.side_effect = _get
    session.add.side_effect = _add
    return session


def test_reserva_schema_valida_campos_no_vacios():
    with pytest.raises(ValidationError):
        ReservaCreate(repuesto_id=1, cantidad=1, maquina="   ", motivo="OK")
    with pytest.raises(ValidationError):
        ReservaCreate(repuesto_id=1, cantidad=1, maquina="M1", motivo="   ")
    with pytest.raises(ValidationError):
        ReservaLiberarRequest(motivo_liberacion="   ")


def test_reserva_convertir_a_read_con_y_sin_repuesto():
    svc = ReservaService(repository=MagicMock(), notificaciones=MagicMock())
    dto1 = svc.convertir_a_read(_reserva(), _repuesto())
    assert dto1.repuesto_codigo == "SKU-01"
    dto2 = svc.convertir_a_read(_reserva(), None)
    assert dto2.repuesto_codigo == "N/A"
    assert dto2.repuesto_nombre == "Repuesto no encontrado"


def test_reserva_listar_convierte_todas_las_filas():
    repo = MagicMock()
    repo.listar.return_value = [(_reserva(), _repuesto())]
    svc = ReservaService(repository=repo, notificaciones=MagicMock())
    res = svc.listar(MagicMock(), estado=EstadoReserva.ACTIVA)
    assert len(res) == 1
    assert res[0].codigo == "RES-2026-005"


def test_reserva_crear_tarea_asociada_inexistente_404():
    session = _session_con_seq(tarea=None)
    svc = ReservaService(repository=MagicMock(), notificaciones=MagicMock())
    with pytest.raises(HTTPException) as ctx:
        svc.crear(
            session,
            ReservaCreate(repuesto_id=1, tarea_id=99, cantidad=2, maquina="M1", motivo="Prev"),
            _usuario(),
        )
    assert ctx.value.status_code == 404
    session.rollback.assert_called_once()


def test_reserva_crear_repuesto_inexistente_o_inactivo_404():
    repo = MagicMock()
    repo.obtener_repuesto_para_actualizar.return_value = None
    svc = ReservaService(repository=repo, notificaciones=MagicMock())
    with pytest.raises(HTTPException) as c1:
        svc.crear(_session_con_seq(), ReservaCreate(repuesto_id=1, cantidad=1, maquina="M1", motivo="P"), _usuario())
    assert c1.value.status_code == 404

    repo.obtener_repuesto_para_actualizar.return_value = _repuesto(activo=False)
    with pytest.raises(HTTPException) as c2:
        svc.crear(_session_con_seq(), ReservaCreate(repuesto_id=1, cantidad=1, maquina="M1", motivo="P"), _usuario())
    assert c2.value.status_code == 404


def test_reserva_crear_excede_disponible_libre_409():
    repo = MagicMock()
    repo.obtener_repuesto_para_actualizar.return_value = _repuesto(disponible=5)
    repo.sumar_reservado_activo.return_value = 4
    session = _session_con_seq()
    svc = ReservaService(repository=repo, notificaciones=MagicMock())
    with pytest.raises(HTTPException) as ctx:
        svc.crear(session, ReservaCreate(repuesto_id=1, cantidad=2, maquina="M1", motivo="P"), _usuario())
    assert ctx.value.status_code == 409
    session.rollback.assert_called_once()


def test_reserva_crear_sin_alcanzar_umbral_no_emite_alerta():
    repo = MagicMock()
    repo.obtener_repuesto_para_actualizar.return_value = _repuesto(disponible=10, minimo=3)
    repo.sumar_reservado_activo.return_value = 0
    notis = MagicMock()
    session = _session_con_seq()
    svc = ReservaService(repository=repo, notificaciones=notis)

    creada = svc.crear(session, ReservaCreate(repuesto_id=1, cantidad=2, maquina="M1", motivo="P"), _usuario())
    assert creada.codigo.startswith("RES-2026-")
    assert creada.estado == EstadoReserva.ACTIVA
    notis.emitir_sin_commit.assert_not_called()
    session.commit.assert_called_once()


def test_reserva_crear_alcanza_umbral_emite_alerta_rn02():
    repo = MagicMock()
    repo.obtener_repuesto_para_actualizar.return_value = _repuesto(disponible=10, minimo=3)
    repo.sumar_reservado_activo.return_value = 0
    notis = MagicMock()
    session = _session_con_seq()
    svc = ReservaService(repository=repo, notificaciones=notis)

    svc.crear(session, ReservaCreate(repuesto_id=1, cantidad=7, maquina="M1", motivo="P"), _usuario())
    notis.emitir_sin_commit.assert_called_once()
    assert notis.emitir_sin_commit.call_args.kwargs["tipo"] == TipoNotificacion.ALERTA_UMBRAL


def test_reserva_liberar_404():
    repo = MagicMock()
    repo.obtener_para_actualizar.return_value = None
    svc = ReservaService(repository=repo, notificaciones=MagicMock())
    with pytest.raises(HTTPException) as ctx:
        svc.liberar(MagicMock(), 1, ReservaLiberarRequest(motivo_liberacion="Urgencia"), _usuario(RolUsuario.ENCARGADO))
    assert ctx.value.status_code == 404


@pytest.mark.parametrize("estado", [EstadoReserva.LIBERADA, EstadoReserva.CONSUMIDA])
def test_reserva_liberar_estado_no_activo_409(estado):
    repo = MagicMock()
    repo.obtener_para_actualizar.return_value = _reserva(estado=estado)
    svc = ReservaService(repository=repo, notificaciones=MagicMock())
    with pytest.raises(HTTPException) as ctx:
        svc.liberar(MagicMock(), 5, ReservaLiberarRequest(motivo_liberacion="Dup"), _usuario(RolUsuario.ENCARGADO))
    assert ctx.value.status_code == 409


def test_reserva_liberar_exitoso_emite_aviso_rn05():
    repo = MagicMock()
    repo.obtener_para_actualizar.return_value = _reserva(estado=EstadoReserva.ACTIVA)
    notis = MagicMock()
    session = _session_con_seq(repuesto=_repuesto())
    svc = ReservaService(repository=repo, notificaciones=notis)

    res = svc.liberar(
        session,
        5,
        ReservaLiberarRequest(motivo_liberacion="Parada de línea"),
        _usuario(RolUsuario.ENCARGADO, nombre="Marta"),
    )
    assert res.estado == EstadoReserva.LIBERADA
    assert res.autorizado_por == "Marta (ENCARGADO)"
    notis.emitir_sin_commit.assert_called_once()
    assert notis.emitir_sin_commit.call_args.kwargs["tipo"] == TipoNotificacion.LIBERACION_RESERVA
    session.commit.assert_called_once()


def test_reserva_liberar_error_hace_rollback():
    repo = MagicMock()
    repo.obtener_para_actualizar.return_value = _reserva(estado=EstadoReserva.ACTIVA)
    notis = MagicMock()
    notis.emitir_sin_commit.side_effect = RuntimeError("fail")
    session = _session_con_seq(repuesto=_repuesto())
    svc = ReservaService(repository=repo, notificaciones=notis)
    with pytest.raises(RuntimeError):
        svc.liberar(session, 5, ReservaLiberarRequest(motivo_liberacion="M"), _usuario(RolUsuario.ENCARGADO))
    session.rollback.assert_called_once()


def test_reserva_ejecutar_404():
    repo = MagicMock()
    repo.obtener_para_actualizar.return_value = None
    svc = ReservaService(repository=repo, notificaciones=MagicMock())
    with pytest.raises(HTTPException) as ctx:
        svc.ejecutar_preventivo(MagicMock(), 99, ReservaEjecutarRequest(), _usuario())
    assert ctx.value.status_code == 404


@pytest.mark.parametrize("estado", [EstadoReserva.CONSUMIDA, EstadoReserva.LIBERADA])
def test_reserva_ejecutar_estado_no_activo_409(estado):
    repo = MagicMock()
    repo.obtener_para_actualizar.return_value = _reserva(estado=estado)
    svc = ReservaService(repository=repo, notificaciones=MagicMock())
    with pytest.raises(HTTPException) as ctx:
        svc.ejecutar_preventivo(MagicMock(), 5, ReservaEjecutarRequest(), _usuario())
    assert ctx.value.status_code == 409


def test_reserva_ejecutar_repuesto_404_y_fisico_insuficiente_409():
    repo = MagicMock()
    repo.obtener_para_actualizar.return_value = _reserva(cantidad=5)
    repo.obtener_repuesto_para_actualizar.return_value = None
    svc = ReservaService(repository=repo, notificaciones=MagicMock())
    with pytest.raises(HTTPException) as c1:
        svc.ejecutar_preventivo(MagicMock(), 5, ReservaEjecutarRequest(), _usuario())
    assert c1.value.status_code == 404

    repo.obtener_repuesto_para_actualizar.return_value = _repuesto(disponible=2)
    with pytest.raises(HTTPException) as c2:
        svc.ejecutar_preventivo(MagicMock(), 5, ReservaEjecutarRequest(), _usuario())
    assert c2.value.status_code == 409


def test_reserva_ejecutar_exitoso_descuenta_fisico_y_marca_consumida():
    repo = MagicMock()
    rep = _repuesto(disponible=10, minimo=3)
    res_obj = _reserva(cantidad=3)
    repo.obtener_para_actualizar.return_value = res_obj
    repo.obtener_repuesto_para_actualizar.return_value = rep
    repo.sumar_reservado_activo.return_value = 0
    notis = MagicMock()
    session = _session_con_seq()
    svc = ReservaService(repository=repo, notificaciones=notis)

    out = svc.ejecutar_preventivo(session, 5, ReservaEjecutarRequest(orden_trabajo="OT-9"), _usuario())
    assert out.stock_anterior == 10
    assert out.stock_actual == 7
    assert out.stock_disponible_libre == 7
    assert out.reserva.estado == EstadoReserva.CONSUMIDA
    assert out.alerta_umbral_emitida is False
    assert notis.emitir_sin_commit.call_count == 1
    session.commit.assert_called_once()


def test_reserva_ejecutar_emite_alerta_umbral_si_cae_al_minimo():
    repo = MagicMock()
    rep = _repuesto(disponible=6, minimo=3)
    res_obj = _reserva(cantidad=3)
    repo.obtener_para_actualizar.return_value = res_obj
    repo.obtener_repuesto_para_actualizar.return_value = rep
    repo.sumar_reservado_activo.return_value = 0
    notis = MagicMock()
    session = _session_con_seq()
    svc = ReservaService(repository=repo, notificaciones=notis)

    out = svc.ejecutar_preventivo(session, 5, ReservaEjecutarRequest(), _usuario())
    assert out.stock_actual == 3
    assert out.alerta_umbral_emitida is True
    assert notis.emitir_sin_commit.call_count == 2
    assert notis.emitir_sin_commit.call_args_list[1].kwargs["tipo"] == TipoNotificacion.ALERTA_UMBRAL


def test_reserva_ejecutar_error_intermedio_hace_rollback():
    repo = MagicMock()
    repo.obtener_para_actualizar.return_value = _reserva(cantidad=3)
    repo.obtener_repuesto_para_actualizar.return_value = _repuesto(disponible=10)
    repo.sumar_reservado_activo.return_value = 0
    notis = MagicMock()
    notis.emitir_sin_commit.side_effect = RuntimeError("fallo notif")
    session = _session_con_seq()
    svc = ReservaService(repository=repo, notificaciones=notis)
    with pytest.raises(RuntimeError):
        svc.ejecutar_preventivo(session, 5, ReservaEjecutarRequest(), _usuario())
    session.rollback.assert_called_once()


def test_reserva_ejecutar_sin_usuario_usa_sistema():
    repo = MagicMock()
    rep = _repuesto(disponible=10, minimo=2)
    res_obj = _reserva(cantidad=2)
    repo.obtener_para_actualizar.return_value = res_obj
    repo.obtener_repuesto_para_actualizar.return_value = rep
    repo.sumar_reservado_activo.return_value = 0
    session = _session_con_seq()
    svc = ReservaService(repository=repo, notificaciones=MagicMock())
    reserva, _, mov, _, _, _ = svc.ejecutar_sin_commit(session, 5, ReservaEjecutarRequest(), None)
    assert reserva.ejecutado_por == "Sistema"
    assert isinstance(mov, MovimientoStock)
