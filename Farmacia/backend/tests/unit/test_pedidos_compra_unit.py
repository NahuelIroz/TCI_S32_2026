from datetime import datetime, timezone
from unittest.mock import MagicMock

from fastapi import HTTPException
from pydantic import ValidationError
import pytest

from app.models.notificacion import TipoNotificacion
from app.models.pedido_compra import (
    EstadoPedido,
    PedidoCompra,
    PedidoCompraCotizacionUpdate,
    PedidoCompraCreate,
    PedidoCompraEstadoUpdate,
    PrioridadPedido,
    normalizar_urgencia,
)
from app.models.repuesto import Repuesto
from app.models.usuario import RolUsuario, Usuario
from app.services.pedido_compra_service import PedidoCompraService, TRANSICIONES_COMPRA


def _usuario(rol: RolUsuario = RolUsuario.MANTENIMIENTO) -> Usuario:
    return Usuario(id=2, username="tec", nombre="Carlos", rol=rol, password_hash="x", activo=True)


def _repuesto() -> Repuesto:
    return Repuesto(id=1, codigo="SKU-01", nombre="Rodamiento", disponible=2, minimo=5, unidad="unid.", ubicacion="A1")


def _session(repuesto=None):
    s = MagicMock()
    s.get.return_value = repuesto
    return s


def _pedido(
    estado: EstadoPedido = EstadoPedido.PENDIENTE,
    proveedor: str = "",
    monto: float = 0.0,
    pid: int = 7,
) -> PedidoCompra:
    return PedidoCompra(
        id=pid,
        repuesto_id=1,
        cantidad=5,
        prioridad=PrioridadPedido.URGENTE.value,
        estado=estado,
        justificacion="Stock crítico",
        solicitante="Carlos (MANTENIMIENTO)",
        proveedor=proveedor,
        monto_estimado=monto,
        notificacion_leida=False,
        fecha=datetime(2026, 11, 15, tzinfo=timezone.utc),
    )


@pytest.mark.parametrize(
    "entrada,esperado",
    [
        ("normal", PrioridadPedido.NORMAL),
        ("urgente", PrioridadPedido.URGENTE),
        ("NORMAL", PrioridadPedido.NORMAL),
        ("URGENTE", PrioridadPedido.URGENTE),
        ("Media", PrioridadPedido.NORMAL),
        ("Baja", PrioridadPedido.NORMAL),
        ("Alta", PrioridadPedido.URGENTE),
    ],
)
def test_pedido_normalizar_urgencia_valida(entrada, esperado):
    assert normalizar_urgencia(entrada) == esperado


@pytest.mark.parametrize("invalida", ["", "   ", "inmediata", "super_alta"])
def test_pedido_normalizar_urgencia_invalida(invalida):
    with pytest.raises(ValueError):
        normalizar_urgencia(invalida)


def test_pedido_matriz_transiciones_sin_atajos():
    assert EstadoPedido.APROBADO not in TRANSICIONES_COMPRA[EstadoPedido.PENDIENTE]
    assert TRANSICIONES_COMPRA[EstadoPedido.PENDIENTE] == {EstadoPedido.COTIZACION, EstadoPedido.RECHAZADO}
    assert TRANSICIONES_COMPRA[EstadoPedido.COTIZACION] == {EstadoPedido.APROBADO, EstadoPedido.RECHAZADO}
    assert TRANSICIONES_COMPRA[EstadoPedido.APROBADO] == {EstadoPedido.RECIBIDO}
    assert TRANSICIONES_COMPRA[EstadoPedido.RECIBIDO] == set()
    assert TRANSICIONES_COMPRA[EstadoPedido.RECHAZADO] == set()


def test_pedido_convertir_a_read_formatea_codigo_y_404_sin_repuesto():
    svc = PedidoCompraService(repository=MagicMock(), notificaciones=MagicMock())
    dto = svc.convertir_a_read(_session(_repuesto()), _pedido(pid=42))
    assert dto.codigo_pedido == "PED-2026-00042"
    assert dto.codigo == "SKU-01"
    assert dto.prioridad == PrioridadPedido.URGENTE

    with pytest.raises(HTTPException) as ctx:
        svc.convertir_a_read(_session(None), _pedido(pid=42))
    assert ctx.value.status_code == 404


def test_pedido_listar_y_obtener_por_id_404():
    repo = MagicMock()
    repo.listar.return_value = [_pedido()]
    repo.obtener_por_id.return_value = None
    svc = PedidoCompraService(repository=repo, notificaciones=MagicMock())

    assert len(svc.listar(_session(_repuesto()))) == 1
    with pytest.raises(HTTPException) as ctx:
        svc.obtener_por_id(_session(_repuesto()), 999)
    assert ctx.value.status_code == 404


def test_pedido_crear_repuesto_404():
    svc = PedidoCompraService(repository=MagicMock(), notificaciones=MagicMock())
    with pytest.raises(HTTPException) as ctx:
        svc.crear(
            _session(None),
            PedidoCompraCreate(repuesto_id=99, cantidad=5, prioridad="normal", justificacion="Falta"),
            usuario=_usuario(),
        )
    assert ctx.value.status_code == 404


def test_pedido_crear_justificacion_vacia_lanza_validation_error():
    with pytest.raises(ValidationError):
        PedidoCompraCreate(repuesto_id=1, cantidad=5, prioridad="normal", justificacion="   ")


def test_pedido_crear_impone_solicitante_desde_token_y_emite_aviso():
    session = _session(_repuesto())
    repo = MagicMock()

    def _crear(s, p):
        p.id = 15
        p.fecha = datetime(2026, 11, 15, tzinfo=timezone.utc)
        return p

    repo.crear.side_effect = _crear
    notis = MagicMock()
    svc = PedidoCompraService(repository=repo, notificaciones=notis)

    dto = svc.crear(
        session,
        PedidoCompraCreate(
            repuesto_id=1,
            cantidad=5,
            prioridad="urgente",
            justificacion="Reposición urgente",
            solicitante="Impostor",
        ),
        usuario=_usuario(),
    )
    assert dto.solicitante == "Carlos (MANTENIMIENTO)"
    assert dto.prioridad == PrioridadPedido.URGENTE
    assert dto.estado == EstadoPedido.PENDIENTE
    notis.emitir_sin_commit.assert_called_once()
    assert notis.emitir_sin_commit.call_args.kwargs["tipo"] == TipoNotificacion.SOLICITUD_COMPRA
    session.commit.assert_called_once()


def test_pedido_cotizacion_404_y_estado_incorrecto_409():
    repo = MagicMock()
    repo.obtener_por_id.return_value = None
    svc = PedidoCompraService(repository=repo, notificaciones=MagicMock())
    with pytest.raises(HTTPException) as c1:
        svc.actualizar_cotizacion(_session(_repuesto()), 1, PedidoCompraCotizacionUpdate(proveedor="SKF", monto_estimado=100))
    assert c1.value.status_code == 404

    repo.obtener_por_id.return_value = _pedido(estado=EstadoPedido.PENDIENTE)
    with pytest.raises(HTTPException) as c2:
        svc.actualizar_cotizacion(_session(_repuesto()), 1, PedidoCompraCotizacionUpdate(proveedor="SKF", monto_estimado=100))
    assert c2.value.status_code == 409


def test_pedido_cotizacion_schema_invalido_y_exito():
    with pytest.raises(ValidationError):
        PedidoCompraCotizacionUpdate(proveedor="   ", monto_estimado=500)
    with pytest.raises(ValidationError):
        PedidoCompraCotizacionUpdate(proveedor="SKF", monto_estimado=0)

    repo = MagicMock()
    ped = _pedido(estado=EstadoPedido.COTIZACION)
    repo.obtener_por_id.return_value = ped
    repo.actualizar.side_effect = lambda s, p: p
    session = _session(_repuesto())
    svc = PedidoCompraService(repository=repo, notificaciones=MagicMock())

    dto = svc.actualizar_cotizacion(session, 7, PedidoCompraCotizacionUpdate(proveedor=" SKF ", monto_estimado=1200))
    assert dto.proveedor == "SKF"
    assert dto.monto_estimado == 1200
    session.commit.assert_called_once()


def test_pedido_estado_404_y_salto_invalido_409():
    repo = MagicMock()
    repo.obtener_por_id.return_value = None
    svc = PedidoCompraService(repository=repo, notificaciones=MagicMock())
    with pytest.raises(HTTPException) as c1:
        svc.actualizar_estado(_session(_repuesto()), 1, PedidoCompraEstadoUpdate(estado=EstadoPedido.COTIZACION))
    assert c1.value.status_code == 404

    repo.obtener_por_id.return_value = _pedido(estado=EstadoPedido.PENDIENTE)
    with pytest.raises(HTTPException) as c2:
        svc.actualizar_estado(_session(_repuesto()), 7, PedidoCompraEstadoUpdate(estado=EstadoPedido.APROBADO))
    assert c2.value.status_code == 409


def test_pedido_estado_aprobar_sin_proveedor_o_monto_409():
    repo = MagicMock()
    svc = PedidoCompraService(repository=repo, notificaciones=MagicMock())

    repo.obtener_por_id.return_value = _pedido(estado=EstadoPedido.COTIZACION, proveedor="", monto=1000)
    with pytest.raises(HTTPException) as c1:
        svc.actualizar_estado(_session(_repuesto()), 7, PedidoCompraEstadoUpdate(estado=EstadoPedido.APROBADO))
    assert c1.value.status_code == 409

    repo.obtener_por_id.return_value = _pedido(estado=EstadoPedido.COTIZACION, proveedor="SKF", monto=0)
    with pytest.raises(HTTPException) as c2:
        svc.actualizar_estado(_session(_repuesto()), 7, PedidoCompraEstadoUpdate(estado=EstadoPedido.APROBADO))
    assert c2.value.status_code == 409


def test_pedido_estado_aprobar_con_cotizacion_valida_y_rechazar():
    repo = MagicMock()
    repo.actualizar.side_effect = lambda s, p: p
    svc = PedidoCompraService(repository=repo, notificaciones=MagicMock())

    ped_ok = _pedido(estado=EstadoPedido.COTIZACION, proveedor="SKF", monto=15000)
    repo.obtener_por_id.return_value = ped_ok
    dto = svc.actualizar_estado(_session(_repuesto()), 7, PedidoCompraEstadoUpdate(estado=EstadoPedido.APROBADO))
    assert dto.estado == EstadoPedido.APROBADO
    assert dto.notificacion_leida is True

    ped_rej = _pedido(estado=EstadoPedido.PENDIENTE)
    repo.obtener_por_id.return_value = ped_rej
    dto2 = svc.actualizar_estado(_session(_repuesto()), 7, PedidoCompraEstadoUpdate(estado=EstadoPedido.RECHAZADO))
    assert dto2.estado == EstadoPedido.RECHAZADO


def test_pedido_marcar_notificacion_leida_ok_y_404():
    repo = MagicMock()
    ped = _pedido()
    repo.obtener_por_id.return_value = ped
    repo.actualizar.side_effect = lambda s, p: p
    session = _session(_repuesto())
    svc = PedidoCompraService(repository=repo, notificaciones=MagicMock())

    assert svc.marcar_notificacion_leida(session, 7, True).notificacion_leida is True

    repo.obtener_por_id.return_value = None
    with pytest.raises(HTTPException) as ctx:
        svc.marcar_notificacion_leida(session, 99, True)
    assert ctx.value.status_code == 404
