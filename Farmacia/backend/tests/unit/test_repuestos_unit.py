from datetime import datetime, timezone
from unittest.mock import MagicMock

from fastapi import HTTPException
import pytest
from sqlalchemy.exc import IntegrityError

from app.models.pedido_compra import EstadoPedido, PedidoCompra
from app.models.repuesto import Repuesto, RepuestoCreate, RepuestoUpdate
from app.services.repuesto_service import RepuestoService


def _repuesto(
    rid: int = 1,
    codigo: str = "SKU-01",
    disponible: int = 10,
    minimo: int = 4,
    activo: bool = True,
) -> Repuesto:
    return Repuesto(
        id=rid,
        codigo=codigo,
        nombre="Rodamiento SKF",
        disponible=disponible,
        minimo=minimo,
        unidad="unid.",
        ubicacion="Pasillo A",
        activo=activo,
    )


@pytest.mark.parametrize(
    "libre,minimo,esperado",
    [
        (-1, 5, "Agotado"),
        (0, 5, "Agotado"),
        (3, 5, "Stock Bajo"),
        (5, 5, "Stock Bajo"),
        (6, 5, "Disponible"),
    ],
)
def test_repuesto_calcular_estado(libre, minimo, esperado):
    svc = RepuestoService(repository=MagicMock(), reserva_repository=MagicMock())
    assert svc.calcular_estado(libre, minimo) == esperado


def test_repuesto_convertir_respuesta_calcula_disponible_libre():
    svc = RepuestoService(repository=MagicMock(), reserva_repository=MagicMock())
    dto = svc.convertir_respuesta(_repuesto(disponible=10, minimo=3), reservado=7)
    assert dto.disponible == 10
    assert dto.reservado == 7
    assert dto.disponible_libre == 3
    assert dto.estado == "Stock Bajo"


def test_repuesto_convertir_respuesta_no_devuelve_libre_negativo():
    svc = RepuestoService(repository=MagicMock(), reserva_repository=MagicMock())
    dto = svc.convertir_respuesta(_repuesto(disponible=2, minimo=3), reservado=5)
    assert dto.disponible_libre == 0
    assert dto.estado == "Agotado"


def test_repuesto_listar_cruza_mapa_de_reservas():
    repo = MagicMock()
    res_repo = MagicMock()
    repo.listar.return_value = [_repuesto(rid=1, disponible=10), _repuesto(rid=2, codigo="SKU-02", disponible=5)]
    res_repo.mapa_reservado_activo.return_value = {1: 4}
    svc = RepuestoService(repository=repo, reserva_repository=res_repo)
    lista = svc.listar(MagicMock())
    assert lista[0].reservado == 4
    assert lista[0].disponible_libre == 6
    assert lista[1].reservado == 0
    assert lista[1].disponible_libre == 5


def test_repuesto_obtener_por_id_ok_y_404():
    repo = MagicMock()
    res_repo = MagicMock()
    res_repo.sumar_reservado_activo.return_value = 2
    repo.obtener_por_id.return_value = _repuesto(disponible=8)
    svc = RepuestoService(repository=repo, reserva_repository=res_repo)
    assert svc.obtener_por_id(MagicMock(), 1).disponible_libre == 6

    repo.obtener_por_id.return_value = None
    with pytest.raises(HTTPException) as ctx:
        svc.obtener_por_id(MagicMock(), 99)
    assert ctx.value.status_code == 404


def test_repuesto_obtener_por_codigo_ok_y_404():
    repo = MagicMock()
    res_repo = MagicMock()
    res_repo.sumar_reservado_activo.return_value = 0
    repo.obtener_por_codigo.return_value = _repuesto(codigo="SKU-99")
    svc = RepuestoService(repository=repo, reserva_repository=res_repo)
    assert svc.obtener_por_codigo(MagicMock(), "SKU-99").codigo == "SKU-99"

    repo.obtener_por_codigo.return_value = None
    with pytest.raises(HTTPException) as ctx:
        svc.obtener_por_codigo(MagicMock(), "INEXISTENTE")
    assert ctx.value.status_code == 404


def test_repuesto_crear_codigo_o_nombre_vacios_422():
    svc = RepuestoService(repository=MagicMock(), reserva_repository=MagicMock())
    with pytest.raises(HTTPException) as c1:
        svc.crear(MagicMock(), RepuestoCreate(codigo="   ", nombre="Valido"))
    assert c1.value.status_code == 422
    with pytest.raises(HTTPException) as c2:
        svc.crear(MagicMock(), RepuestoCreate(codigo="SKU-1", nombre="   "))
    assert c2.value.status_code == 422


def test_repuesto_crear_duplicado_409():
    repo = MagicMock()
    repo.obtener_por_codigo.return_value = _repuesto()
    svc = RepuestoService(repository=repo, reserva_repository=MagicMock())
    with pytest.raises(HTTPException) as ctx:
        svc.crear(MagicMock(), RepuestoCreate(codigo="SKU-01", nombre="Otro"))
    assert ctx.value.status_code == 409


def test_repuesto_crear_siempre_inicia_con_disponible_cero():
    repo = MagicMock()
    repo.obtener_por_codigo.return_value = None
    repo.crear.side_effect = lambda s, r: setattr(r, "id", 5) or r
    svc = RepuestoService(repository=repo, reserva_repository=MagicMock())
    creado = svc.crear(MagicMock(), RepuestoCreate(codigo=" SKU-NEW ", nombre=" Sello ", minimo=6))
    assert creado.codigo == "SKU-NEW"
    assert creado.nombre == "Sello"
    assert creado.disponible == 0
    assert creado.minimo == 6


def test_repuesto_crear_integrity_error_hace_rollback_y_409():
    repo = MagicMock()
    repo.obtener_por_codigo.return_value = None
    repo.crear.side_effect = IntegrityError("stmt", {}, Exception("dup"))
    session = MagicMock()
    svc = RepuestoService(repository=repo, reserva_repository=MagicMock())
    with pytest.raises(HTTPException) as ctx:
        svc.crear(session, RepuestoCreate(codigo="SKU-DUP", nombre="Rep"))
    assert ctx.value.status_code == 409
    session.rollback.assert_called_once()


def test_repuesto_actualizar_404():
    repo = MagicMock()
    repo.obtener_por_id.return_value = None
    svc = RepuestoService(repository=repo, reserva_repository=MagicMock())
    with pytest.raises(HTTPException) as ctx:
        svc.actualizar(MagicMock(), 1, RepuestoUpdate(nombre="Nuevo"))
    assert ctx.value.status_code == 404


def test_repuesto_actualizar_campo_vacio_o_null_422():
    repo = MagicMock()
    repo.obtener_por_id.return_value = _repuesto()
    svc = RepuestoService(repository=repo, reserva_repository=MagicMock())
    with pytest.raises(HTTPException) as c1:
        svc.actualizar(MagicMock(), 1, RepuestoUpdate(nombre="   "))
    assert c1.value.status_code == 422
    with pytest.raises(HTTPException) as c2:
        svc.actualizar(MagicMock(), 1, RepuestoUpdate(minimo=None))
    assert c2.value.status_code == 422


def test_repuesto_actualizar_codigo_en_uso_por_otro_409():
    repo = MagicMock()
    repo.obtener_por_id.return_value = _repuesto(rid=1, codigo="SKU-01")
    repo.obtener_por_codigo.return_value = _repuesto(rid=2, codigo="SKU-02")
    svc = RepuestoService(repository=repo, reserva_repository=MagicMock())
    with pytest.raises(HTTPException) as ctx:
        svc.actualizar(MagicMock(), 1, RepuestoUpdate(codigo="SKU-02"))
    assert ctx.value.status_code == 409


def test_repuesto_actualizar_exitoso_y_mismo_codigo_permitido():
    repo = MagicMock()
    res_repo = MagicMock()
    rep = _repuesto(rid=1, codigo="SKU-01", disponible=10, minimo=4)
    repo.obtener_por_id.return_value = rep
    repo.obtener_por_codigo.return_value = rep
    repo.actualizar.side_effect = lambda s, r: r
    res_repo.sumar_reservado_activo.return_value = 1
    svc = RepuestoService(repository=repo, reserva_repository=res_repo)
    dto = svc.actualizar(MagicMock(), 1, RepuestoUpdate(codigo="SKU-01", minimo=8))
    assert dto.minimo == 8
    assert dto.disponible_libre == 9


def test_repuesto_cambiar_activo_desactivar_reactivar_y_404():
    repo = MagicMock()
    res_repo = MagicMock()
    res_repo.sumar_reservado_activo.return_value = 0
    rep = _repuesto(rid=1, activo=True)
    repo.obtener_por_id.return_value = rep
    repo.actualizar.side_effect = lambda s, r: r
    svc = RepuestoService(repository=repo, reserva_repository=res_repo)

    assert svc.cambiar_activo(MagicMock(), 1, False).activo is False
    assert svc.cambiar_activo(MagicMock(), 1, True).activo is True

    repo.obtener_por_id.return_value = None
    with pytest.raises(HTTPException) as ctx:
        svc.cambiar_activo(MagicMock(), 77, False)
    assert ctx.value.status_code == 404


def test_repuesto_listar_necesidades_separa_criticos_normales_y_pedido_activo():
    repo = MagicMock()
    res_repo = MagicMock()
    repo.listar.return_value = [
        _repuesto(rid=1, codigo="SKU-CRIT", disponible=10, minimo=5),
        _repuesto(rid=2, codigo="SKU-OK", disponible=20, minimo=5),
    ]
    res_repo.mapa_reservado_activo.return_value = {1: 7, 2: 0}
    pedido = PedidoCompra(
        id=14,
        repuesto_id=1,
        cantidad=10,
        prioridad="urgente",
        estado=EstadoPedido.PENDIENTE,
        justificacion="Faltante",
        solicitante="Carlos",
        fecha=datetime(2026, 11, 1, tzinfo=timezone.utc),
    )
    session = MagicMock()
    session.exec.return_value.all.return_value = [pedido]
    svc = RepuestoService(repository=repo, reserva_repository=res_repo)

    res = svc.listar_necesidades(session)
    assert res.total_repuestos == 2
    assert res.total_criticos == 1
    assert res.nivel_cobertura == 50
    assert res.criticos[0].disponible_libre == 3
    assert res.criticos[0].deficit == 2
    assert res.criticos[0].reposicion_sugerida == 5
    assert res.criticos[0].pedido_activo.codigo_pedido == "PED-2026-00014"
    assert res.normales[0].codigo == "SKU-OK"


def test_repuesto_listar_necesidades_sin_repuestos_cobertura_100():
    repo = MagicMock()
    res_repo = MagicMock()
    repo.listar.return_value = []
    res_repo.mapa_reservado_activo.return_value = {}
    session = MagicMock()
    session.exec.return_value.all.return_value = []
    svc = RepuestoService(repository=repo, reserva_repository=res_repo)
    res = svc.listar_necesidades(session)
    assert res.total_repuestos == 0
    assert res.nivel_cobertura == 100
