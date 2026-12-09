from unittest.mock import MagicMock

from fastapi import HTTPException
import pytest
from sqlalchemy.exc import IntegrityError

from app.models.maquina import (
    Maquina,
    MaquinaAltaBOMCreate,
    MaquinaCreate,
    MaquinaUpdate,
    RepuestoBOMCreate,
)
from app.models.repuesto import Repuesto
from app.services.maquina_service import MaquinaService


def _maquina(mid: int = 1, codigo: str = "MAQ-01", activo: bool = True) -> Maquina:
    return Maquina(
        id=mid,
        codigo=codigo,
        nombre="Blistera 01",
        tipo="Blistera",
        sector="Envasado",
        estado="Operativa",
        activo=activo,
    )


def _create_dto(**kw) -> MaquinaCreate:
    base = dict(codigo="MAQ-10", nombre="Estuchadora", tipo="Empaque", sector="Línea B", estado="Operativa")
    base.update(kw)
    return MaquinaCreate(**base)


def _session_bom(repuesto_existente=None):
    session = MagicMock()
    seq = {"n": 1}

    def _add(obj):
        if getattr(obj, "id", None) is None:
            seq["n"] += 1
            obj.id = seq["n"]

    session.add.side_effect = _add
    session.exec.return_value.first.return_value = repuesto_existente
    return session


def test_maquina_listar_y_obtener_por_id_ok_y_404():
    repo = MagicMock()
    repo.listar.return_value = [_maquina()]
    repo.obtener_por_id.return_value = _maquina(mid=3)
    svc = MaquinaService(repo)
    assert len(svc.listar()) == 1
    assert svc.obtener_por_id(3).id == 3

    repo.obtener_por_id.return_value = None
    with pytest.raises(ValueError):
        svc.obtener_por_id(99)


@pytest.mark.parametrize("campo", ["codigo", "nombre", "tipo", "sector"])
def test_maquina_validar_campos_obligatorios_vacios_422(campo):
    repo = MagicMock()
    svc = MaquinaService(repo)
    with pytest.raises(HTTPException) as ctx:
        svc._validar_y_preparar(_create_dto(**{campo: "   "}))
    assert ctx.value.status_code == 422


def test_maquina_crear_codigo_duplicado_409():
    repo = MagicMock()
    repo.obtener_por_codigo.return_value = _maquina(codigo="MAQ-10")
    svc = MaquinaService(repo)
    with pytest.raises(HTTPException) as ctx:
        svc.crear(_create_dto(codigo="MAQ-10"))
    assert ctx.value.status_code == 409


def test_maquina_crear_ok_y_integrity_error_409():
    repo = MagicMock()
    repo.obtener_por_codigo.return_value = None
    repo.crear.side_effect = lambda m: setattr(m, "id", 8) or m
    svc = MaquinaService(repo)
    creada = svc.crear(_create_dto(codigo=" MAQ-NEW ", nombre=" Nueva "))
    assert creada.codigo == "MAQ-NEW"
    assert creada.nombre == "Nueva"

    repo.crear.side_effect = IntegrityError("stmt", {}, Exception("dup"))
    with pytest.raises(HTTPException) as ctx:
        svc.crear(_create_dto(codigo="MAQ-ERR"))
    assert ctx.value.status_code == 409


def test_maquina_actualizar_null_y_vacio_422():
    repo = MagicMock()
    repo.obtener_por_id.return_value = _maquina()
    svc = MaquinaService(repo)
    with pytest.raises(HTTPException) as c1:
        svc.actualizar(1, MaquinaUpdate(sector=None))
    assert c1.value.status_code == 422
    with pytest.raises(HTTPException) as c2:
        svc.actualizar(1, MaquinaUpdate(nombre="   "))
    assert c2.value.status_code == 422


def test_maquina_actualizar_codigo_duplicado_en_otra_409():
    repo = MagicMock()
    repo.obtener_por_id.return_value = _maquina(mid=1, codigo="MAQ-01")
    repo.obtener_por_codigo.return_value = _maquina(mid=2, codigo="MAQ-02")
    svc = MaquinaService(repo)
    with pytest.raises(HTTPException) as ctx:
        svc.actualizar(1, MaquinaUpdate(codigo="MAQ-02"))
    assert ctx.value.status_code == 409


def test_maquina_actualizar_exitoso_y_cambiar_activo():
    repo = MagicMock()
    maq = _maquina(mid=1, codigo="MAQ-01", activo=True)
    repo.obtener_por_id.return_value = maq
    repo.obtener_por_codigo.return_value = maq
    repo.actualizar.side_effect = lambda m: m
    svc = MaquinaService(repo)

    actualizada = svc.actualizar(1, MaquinaUpdate(codigo="MAQ-01", sector="Zona Estéril"))
    assert actualizada.sector == "Zona Estéril"
    assert svc.cambiar_activo(1, False).activo is False
    assert svc.cambiar_activo(1, True).activo is True


def test_maquina_crear_con_bom_por_defecto_crea_3_repuestos_con_disponible_cero():
    repo = MagicMock()
    repo.obtener_por_codigo.return_value = None
    repo.session = _session_bom()
    svc = MaquinaService(repo)
    svc.notificaciones = MagicMock()

    res = svc.crear_con_bom(_create_dto(codigo="MAQ-BOM"))
    assert len(res.repuestos_generados) == 3
    assert all(r.disponible == 0 for r in res.repuestos_generados)
    repo.session.commit.assert_called_once()


def test_maquina_crear_con_bom_personalizado_sin_existencia_ficticia():
    repo = MagicMock()
    repo.obtener_por_codigo.return_value = None
    repo.session = _session_bom()
    svc = MaquinaService(repo)
    svc.notificaciones = MagicMock()

    dto = MaquinaAltaBOMCreate(
        codigo="MAQ-P1",
        nombre="Prensa",
        tipo="Prensa",
        sector="Prensas",
        estado="Operativa",
        repuestos_bom=[
            RepuestoBOMCreate(codigo="SKU-P1", nombre="Sensor", minimo=5, unidad="unid.", ubicacion="E1")
        ],
    )
    res = svc.crear_con_bom(dto)
    assert len(res.repuestos_generados) == 1
    assert res.repuestos_generados[0].minimo_sugerido == 5
    assert res.repuestos_generados[0].disponible == 0


def test_maquina_crear_con_bom_reutiliza_repuesto_existente():
    existente = Repuesto(id=44, codigo="SKU-EX", nombre="Existente", disponible=12, minimo=4, unidad="unid.", ubicacion="A1")
    repo = MagicMock()
    repo.obtener_por_codigo.return_value = None
    repo.session = _session_bom(repuesto_existente=existente)
    svc = MaquinaService(repo)
    svc.notificaciones = MagicMock()

    dto = MaquinaAltaBOMCreate(
        codigo="MAQ-EX",
        nombre="Prensa",
        tipo="Prensa",
        sector="Prensas",
        estado="Operativa",
        repuestos_bom=[
            RepuestoBOMCreate(codigo="SKU-EX", nombre="Existente", minimo=4, unidad="unid.", ubicacion="A1")
        ],
    )
    res = svc.crear_con_bom(dto)
    assert res.repuestos_generados[0].id == 44
    assert res.repuestos_generados[0].disponible == 12


def test_maquina_crear_con_bom_codigo_vacio_en_bom_422_y_rollback():
    repo = MagicMock()
    repo.obtener_por_codigo.return_value = None
    repo.session = _session_bom()
    svc = MaquinaService(repo)
    dto = MaquinaAltaBOMCreate(
        codigo="MAQ-ERR1",
        nombre="Prensa",
        tipo="Prensa",
        sector="Prensas",
        estado="Operativa",
        repuestos_bom=[
            RepuestoBOMCreate(codigo="   ", nombre="Sensor", minimo=2, unidad="unid.", ubicacion="A1")
        ],
    )
    with pytest.raises(HTTPException) as ctx:
        svc.crear_con_bom(dto)
    assert ctx.value.status_code == 422
    repo.session.rollback.assert_called_once()


def test_maquina_crear_con_bom_duplicado_en_mismo_bom_409_y_rollback():
    repo = MagicMock()
    repo.obtener_por_codigo.return_value = None
    repo.session = _session_bom()
    svc = MaquinaService(repo)
    dto = MaquinaAltaBOMCreate(
        codigo="MAQ-ERR2",
        nombre="Prensa",
        tipo="Prensa",
        sector="Prensas",
        estado="Operativa",
        repuestos_bom=[
            RepuestoBOMCreate(codigo="SKU-DUP", nombre="A", minimo=2, unidad="unid.", ubicacion="A1"),
            RepuestoBOMCreate(codigo="SKU-DUP", nombre="B", minimo=2, unidad="unid.", ubicacion="A2"),
        ],
    )
    with pytest.raises(HTTPException) as ctx:
        svc.crear_con_bom(dto)
    assert ctx.value.status_code == 409
    repo.session.rollback.assert_called_once()


def test_maquina_crear_con_bom_fallo_notificacion_revierte_transaccion():
    repo = MagicMock()
    repo.obtener_por_codigo.return_value = None
    repo.session = _session_bom()
    svc = MaquinaService(repo)
    svc.notificaciones = MagicMock()
    svc.notificaciones.emitir_sin_commit.side_effect = RuntimeError("error notif")

    with pytest.raises(RuntimeError):
        svc.crear_con_bom(_create_dto(codigo="MAQ-RB"))
    repo.session.rollback.assert_called_once()


def test_maquina_crear_con_bom_integrity_error_409_y_rollback():
    repo = MagicMock()
    repo.obtener_por_codigo.return_value = None
    repo.session = _session_bom()
    repo.session.commit.side_effect = IntegrityError("stmt", {}, Exception("dup"))
    svc = MaquinaService(repo)
    svc.notificaciones = MagicMock()
    with pytest.raises(HTTPException) as ctx:
        svc.crear_con_bom(_create_dto(codigo="MAQ-INT"))
    assert ctx.value.status_code == 409
    repo.session.rollback.assert_called_once()


def test_maquina_actualizar_integrity_error_409():
    repo = MagicMock()
    repo.obtener_por_id.return_value = _maquina()
    repo.obtener_por_codigo.return_value = None
    repo.actualizar.side_effect = IntegrityError("stmt", {}, Exception("dup"))
    svc = MaquinaService(repo)
    with pytest.raises(HTTPException) as ctx:
        svc.actualizar(1, MaquinaUpdate(codigo="MAQ-OTRA"))
    assert ctx.value.status_code == 409
