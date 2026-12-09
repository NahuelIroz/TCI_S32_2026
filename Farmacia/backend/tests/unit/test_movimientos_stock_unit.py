from datetime import datetime, timezone
from unittest.mock import MagicMock

from fastapi import HTTPException
import pytest

from app.models.incidencia import EstadoIncidencia, Incidencia, PrioridadIncidencia, Turno
from app.models.maquina import Maquina
from app.models.movimiento_stock import (
    ConsumoStockCreate,
    IngresoStockCreate,
    MovimientoStock,
    RecepcionCompraCreate,
    TipoMovimientoStock,
)
from app.models.notificacion import TipoNotificacion
from app.models.pedido_compra import EstadoPedido, PedidoCompra
from app.models.repuesto import Repuesto
from app.models.usuario import RolUsuario, Usuario
from app.services.movimiento_stock_service import MovimientoStockService


def _usuario(rol: RolUsuario = RolUsuario.MANTENIMIENTO) -> Usuario:
    return Usuario(id=2, username="tec", nombre="Carlos", rol=rol, password_hash="x", activo=True)


def _repuesto(disponible: int = 10, minimo: int = 4) -> Repuesto:
    return Repuesto(
        id=1,
        codigo="SKU-01",
        nombre="Rodamiento",
        disponible=disponible,
        minimo=minimo,
        unidad="unid.",
        ubicacion="A1",
        activo=True,
    )


def _incidencia(estado: EstadoIncidencia = EstadoIncidencia.EN_REPARACION) -> Incidencia:
    return Incidencia(
        id=5,
        codigo="INC-0005",
        maquina_id=3,
        usuario_reportante_id=1,
        descripcion="Falla",
        turno=Turno.MANANA,
        prioridad=PrioridadIncidencia.ALTA,
        estado=estado,
    )


def _maquina() -> Maquina:
    return Maquina(id=3, codigo="MAQ-03", nombre="Envasadora 3", tipo="Env", sector="A", estado="Operativa")


def _ingreso_dto(**kw) -> IngresoStockCreate:
    base = dict(
        cantidad=5,
        remito="REM-1",
        ubicacion="Pasillo B",
        proveedor="SKF",
        tecnico_delegado="Carlos",
        observaciones="OK",
    )
    base.update(kw)
    return IngresoStockCreate(**base)


def _consumo_dto(**kw) -> ConsumoStockCreate:
    base = dict(
        cantidad=2,
        maquina="Envasadora 3",
        incidencia_id=5,
        orden_trabajo="OT-1",
        motivo="Reemplazo",
    )
    base.update(kw)
    return ConsumoStockCreate(**base)


def _patch_crear_movimiento(repo):
    def _crear(session, mov):
        mov.id = 99
        mov.fecha = datetime.now(timezone.utc)
        return mov

    repo.crear_movimiento.side_effect = _crear


def test_mov_ingreso_campos_vacios_422():
    svc = MovimientoStockService(repository=MagicMock(), reserva_repository=MagicMock(), notificaciones=MagicMock())
    with pytest.raises(HTTPException) as ctx:
        svc.registrar_ingreso(MagicMock(), 1, _ingreso_dto(remito="   "))
    assert ctx.value.status_code == 422


def test_mov_ingreso_repuesto_404():
    repo = MagicMock()
    repo.obtener_repuesto_para_actualizar.return_value = None
    svc = MovimientoStockService(repository=repo, reserva_repository=MagicMock(), notificaciones=MagicMock())
    with pytest.raises(HTTPException) as ctx:
        svc.registrar_ingreso(MagicMock(), 1, _ingreso_dto())
    assert ctx.value.status_code == 404


def test_mov_ingreso_suma_stock_actualiza_ubicacion_y_notifica():
    repo = MagicMock()
    notis = MagicMock()
    rep = _repuesto(disponible=10)
    repo.obtener_repuesto_para_actualizar.return_value = rep
    _patch_crear_movimiento(repo)
    session = MagicMock()
    svc = MovimientoStockService(repository=repo, reserva_repository=MagicMock(), notificaciones=notis)

    res = svc.registrar_ingreso(session, 1, _ingreso_dto(cantidad=4, ubicacion="Estante Z"), usuario=_usuario())
    assert res.stock_anterior == 10
    assert res.stock_actual == 14
    assert rep.ubicacion == "Estante Z"
    notis.emitir_sin_commit.assert_called_once()
    session.commit.assert_called_once()


def test_mov_ingreso_error_hace_rollback():
    repo = MagicMock()
    repo.obtener_repuesto_para_actualizar.return_value = _repuesto()
    repo.crear_movimiento.side_effect = RuntimeError("db error")
    session = MagicMock()
    svc = MovimientoStockService(repository=repo, reserva_repository=MagicMock(), notificaciones=MagicMock())
    with pytest.raises(RuntimeError):
        svc.registrar_ingreso(session, 1, _ingreso_dto())
    session.rollback.assert_called_once()


def test_mov_consumo_campos_vacios_422():
    svc = MovimientoStockService(repository=MagicMock(), reserva_repository=MagicMock(), notificaciones=MagicMock())
    with pytest.raises(HTTPException) as ctx:
        svc.registrar_consumo(MagicMock(), 1, _consumo_dto(motivo="   "), usuario=_usuario())
    assert ctx.value.status_code == 422


def test_mov_consumo_incidencia_404():
    session = MagicMock()
    session.get.return_value = None
    svc = MovimientoStockService(repository=MagicMock(), reserva_repository=MagicMock(), notificaciones=MagicMock())
    with pytest.raises(HTTPException) as ctx:
        svc.registrar_consumo(session, 1, _consumo_dto(), usuario=_usuario())
    assert ctx.value.status_code == 404


def test_mov_consumo_incidencia_no_en_reparacion_409():
    session = MagicMock()
    session.get.return_value = _incidencia(estado=EstadoIncidencia.REPORTADA)
    svc = MovimientoStockService(repository=MagicMock(), reserva_repository=MagicMock(), notificaciones=MagicMock())
    with pytest.raises(HTTPException) as ctx:
        svc.registrar_consumo(session, 1, _consumo_dto(), usuario=_usuario())
    assert ctx.value.status_code == 409


def test_mov_consumo_maquina_no_existe_404():
    session = MagicMock()
    session.get.side_effect = [_incidencia(), None]
    svc = MovimientoStockService(repository=MagicMock(), reserva_repository=MagicMock(), notificaciones=MagicMock())
    with pytest.raises(HTTPException) as ctx:
        svc.registrar_consumo(session, 1, _consumo_dto(), usuario=_usuario())
    assert ctx.value.status_code == 404


def test_mov_consumo_maquina_no_coincide_422():
    session = MagicMock()
    session.get.side_effect = [_incidencia(), _maquina()]
    svc = MovimientoStockService(repository=MagicMock(), reserva_repository=MagicMock(), notificaciones=MagicMock())
    with pytest.raises(HTTPException) as ctx:
        svc.registrar_consumo(session, 1, _consumo_dto(maquina="Otra Maquina"), usuario=_usuario())
    assert ctx.value.status_code == 422


def test_mov_consumo_repuesto_404():
    session = MagicMock()
    session.get.side_effect = [_incidencia(), _maquina()]
    repo = MagicMock()
    repo.obtener_repuesto_para_actualizar.return_value = None
    svc = MovimientoStockService(repository=repo, reserva_repository=MagicMock(), notificaciones=MagicMock())
    with pytest.raises(HTTPException) as ctx:
        svc.registrar_consumo(session, 1, _consumo_dto(), usuario=_usuario())
    assert ctx.value.status_code == 404


def test_mov_consumo_protege_stock_reservado_409():
    session = MagicMock()
    session.get.side_effect = [_incidencia(), _maquina()]
    repo = MagicMock()
    res_repo = MagicMock()
    repo.obtener_repuesto_para_actualizar.return_value = _repuesto(disponible=5, minimo=2)
    res_repo.sumar_reservado_activo.return_value = 4
    svc = MovimientoStockService(repository=repo, reserva_repository=res_repo, notificaciones=MagicMock())
    with pytest.raises(HTTPException) as ctx:
        svc.registrar_consumo(session, 1, _consumo_dto(cantidad=2), usuario=_usuario())
    assert ctx.value.status_code == 409
    session.rollback.assert_called_once()


def test_mov_consumo_exitoso_sin_umbral_usa_autor_token():
    session = MagicMock()
    session.get.side_effect = [_incidencia(), _maquina()]
    repo = MagicMock()
    res_repo = MagicMock()
    notis = MagicMock()
    rep = _repuesto(disponible=10, minimo=3)
    repo.obtener_repuesto_para_actualizar.return_value = rep
    res_repo.sumar_reservado_activo.return_value = 2
    _patch_crear_movimiento(repo)
    svc = MovimientoStockService(repository=repo, reserva_repository=res_repo, notificaciones=notis)

    res = svc.registrar_consumo(session, 1, _consumo_dto(cantidad=2, tecnico="Impostor"), usuario=_usuario())
    assert res.stock_anterior == 10
    assert res.stock_actual == 8
    assert res.stock_disponible_libre == 6
    assert res.alerta_umbral_emitida is False
    assert res.movimiento.tecnico == "Carlos (MANTENIMIENTO)"
    assert notis.emitir_sin_commit.call_count == 1


def test_mov_consumo_alcanza_umbral_emite_alerta_rn02():
    session = MagicMock()
    session.get.side_effect = [_incidencia(), _maquina()]
    repo = MagicMock()
    res_repo = MagicMock()
    notis = MagicMock()
    notis.emitir_sin_commit.side_effect = [MagicMock(id=1), MagicMock(id=77)]
    rep = _repuesto(disponible=10, minimo=3)
    repo.obtener_repuesto_para_actualizar.return_value = rep
    res_repo.sumar_reservado_activo.return_value = 5
    _patch_crear_movimiento(repo)
    svc = MovimientoStockService(repository=repo, reserva_repository=res_repo, notificaciones=notis)

    res = svc.registrar_consumo(session, 1, _consumo_dto(cantidad=2), usuario=_usuario())
    assert res.stock_disponible_libre == 3
    assert res.alerta_umbral_emitida is True
    assert res.notificacion_umbral_id == 77
    assert notis.emitir_sin_commit.call_count == 2
    assert notis.emitir_sin_commit.call_args_list[1].kwargs["tipo"] == TipoNotificacion.ALERTA_UMBRAL


def test_mov_consumo_error_hace_rollback():
    session = MagicMock()
    session.get.side_effect = [_incidencia(), _maquina()]
    repo = MagicMock()
    res_repo = MagicMock()
    repo.obtener_repuesto_para_actualizar.return_value = _repuesto(disponible=10)
    res_repo.sumar_reservado_activo.return_value = 0
    repo.crear_movimiento.side_effect = RuntimeError("fail")
    svc = MovimientoStockService(repository=repo, reserva_repository=res_repo, notificaciones=MagicMock())
    with pytest.raises(RuntimeError):
        svc.registrar_consumo(session, 1, _consumo_dto(cantidad=1), usuario=_usuario())
    session.rollback.assert_called_once()


def test_mov_recepcion_campos_vacios_422():
    svc = MovimientoStockService(repository=MagicMock(), reserva_repository=MagicMock(), notificaciones=MagicMock())
    dto = RecepcionCompraCreate(
        cantidad=2, remito="   ", ubicacion="A", proveedor="P", tecnico_delegado="T"
    )
    with pytest.raises(HTTPException) as ctx:
        svc.registrar_recepcion_compra(MagicMock(), 1, dto)
    assert ctx.value.status_code == 422


def test_mov_recepcion_pedido_404():
    session = MagicMock()
    session.exec.return_value.first.return_value = None
    svc = MovimientoStockService(repository=MagicMock(), reserva_repository=MagicMock(), notificaciones=MagicMock())
    dto = RecepcionCompraCreate(cantidad=2, remito="R1", ubicacion="A", proveedor="P", tecnico_delegado="T")
    with pytest.raises(HTTPException) as ctx:
        svc.registrar_recepcion_compra(session, 1, dto)
    assert ctx.value.status_code == 404


def test_mov_recepcion_pedido_no_aprobado_409():
    ped = PedidoCompra(
        id=1, repuesto_id=1, cantidad=5, prioridad="normal", estado=EstadoPedido.PENDIENTE, justificacion="J", solicitante="S"
    )
    session = MagicMock()
    session.exec.return_value.first.return_value = ped
    svc = MovimientoStockService(repository=MagicMock(), reserva_repository=MagicMock(), notificaciones=MagicMock())
    dto = RecepcionCompraCreate(cantidad=2, remito="R1", ubicacion="A", proveedor="P", tecnico_delegado="T")
    with pytest.raises(HTTPException) as ctx:
        svc.registrar_recepcion_compra(session, 1, dto)
    assert ctx.value.status_code == 409


def test_mov_recepcion_excede_pendiente_409():
    ped = PedidoCompra(
        id=1, repuesto_id=1, cantidad=5, prioridad="normal", estado=EstadoPedido.APROBADO, justificacion="J", solicitante="S"
    )
    session = MagicMock()
    exec1 = MagicMock()
    exec1.first.return_value = ped
    exec2 = MagicMock()
    exec2.one.return_value = 3
    session.exec.side_effect = [exec1, exec2]
    svc = MovimientoStockService(repository=MagicMock(), reserva_repository=MagicMock(), notificaciones=MagicMock())
    dto = RecepcionCompraCreate(cantidad=3, remito="R1", ubicacion="A", proveedor="P", tecnico_delegado="T")
    with pytest.raises(HTTPException) as ctx:
        svc.registrar_recepcion_compra(session, 1, dto)
    assert ctx.value.status_code == 409


def test_mov_recepcion_parcial_mantiene_aprobado():
    ped = PedidoCompra(
        id=1, repuesto_id=1, cantidad=5, prioridad="normal", estado=EstadoPedido.APROBADO, justificacion="J", solicitante="S"
    )
    rep = _repuesto(disponible=0)
    session = MagicMock()
    exec1 = MagicMock()
    exec1.first.return_value = ped
    exec2 = MagicMock()
    exec2.one.return_value = 0
    session.exec.side_effect = [exec1, exec2]

    def _add(obj):
        if isinstance(obj, MovimientoStock) and obj.id is None:
            obj.id = 50
            obj.fecha = datetime.now(timezone.utc)

    session.add.side_effect = _add
    repo = MagicMock()
    repo.obtener_repuesto_para_actualizar.return_value = rep
    svc = MovimientoStockService(repository=repo, reserva_repository=MagicMock(), notificaciones=MagicMock())
    dto = RecepcionCompraCreate(cantidad=2, remito="R1", ubicacion="A", proveedor="P", tecnico_delegado="T")
    res = svc.registrar_recepcion_compra(session, 1, dto, usuario=_usuario())
    assert res.stock_actual == 2
    assert res.cantidad_pendiente == 3
    assert res.estado_pedido == EstadoPedido.APROBADO.value


def test_mov_recepcion_total_cambia_a_recibido():
    ped = PedidoCompra(
        id=1, repuesto_id=1, cantidad=5, prioridad="normal", estado=EstadoPedido.APROBADO, justificacion="J", solicitante="S"
    )
    rep = _repuesto(disponible=2)
    session = MagicMock()
    exec1 = MagicMock()
    exec1.first.return_value = ped
    exec2 = MagicMock()
    exec2.one.return_value = 2
    session.exec.side_effect = [exec1, exec2]

    def _add(obj):
        if isinstance(obj, MovimientoStock) and obj.id is None:
            obj.id = 51
            obj.fecha = datetime.now(timezone.utc)

    session.add.side_effect = _add
    repo = MagicMock()
    repo.obtener_repuesto_para_actualizar.return_value = rep
    svc = MovimientoStockService(repository=repo, reserva_repository=MagicMock(), notificaciones=MagicMock())
    dto = RecepcionCompraCreate(cantidad=3, remito="R2", ubicacion="A", proveedor="P", tecnico_delegado="T")
    res = svc.registrar_recepcion_compra(session, 1, dto, usuario=_usuario())
    assert res.stock_actual == 5
    assert res.cantidad_pendiente == 0
    assert res.estado_pedido == EstadoPedido.RECIBIDO.value


def test_mov_listar_movimientos_y_recepciones_404():
    repo = MagicMock()
    mov = MovimientoStock(
        id=1,
        repuesto_id=1,
        tipo=TipoMovimientoStock.INGRESO,
        cantidad=3,
        motivo="Ingreso",
        fecha=datetime.now(timezone.utc),
    )
    repo.listar_por_repuesto.return_value = [mov]
    svc = MovimientoStockService(repository=repo, reserva_repository=MagicMock(), notificaciones=MagicMock())
    assert len(svc.listar_movimientos(MagicMock(), 1)) == 1

    session = MagicMock()
    session.get.return_value = None
    with pytest.raises(HTTPException) as ctx:
        svc.listar_recepciones_compra(session, 99)
    assert ctx.value.status_code == 404


def test_mov_listar_recepciones_compra_ok():
    session = MagicMock()
    session.get.return_value = PedidoCompra(
        id=1, repuesto_id=1, cantidad=5, prioridad="normal", estado=EstadoPedido.APROBADO, justificacion="J", solicitante="S"
    )
    mov = MovimientoStock(
        id=2,
        repuesto_id=1,
        pedido_compra_id=1,
        tipo=TipoMovimientoStock.INGRESO,
        cantidad=2,
        motivo="Recepción",
        fecha=datetime.now(timezone.utc),
    )
    session.exec.return_value.all.return_value = [mov]
    svc = MovimientoStockService(repository=MagicMock(), reserva_repository=MagicMock(), notificaciones=MagicMock())
    lista = svc.listar_recepciones_compra(session, 1)
    assert len(lista) == 1
    assert lista[0].cantidad == 2
