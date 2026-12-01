from fastapi import APIRouter, Depends, status
from sqlmodel import Session

from app.database import get_session
from app.dependencies import requerir_roles
from app.models.movimiento_stock import (
    ConsumoStockCreate,
    ConsumoStockRead,
    IngresoStockCreate,
    IngresoStockRead,
    MovimientoStockRead,
    RecepcionCompraCreate,
    RecepcionCompraRead,
)
from app.models.usuario import RolUsuario, Usuario
from app.services.movimiento_stock_service import MovimientoStockService


router = APIRouter(
    prefix="/api/v1/repuestos",
    tags=["Movimientos de Stock"],
)

service = MovimientoStockService()


@router.post(
    "/{repuesto_id}/ingresos",
    response_model=IngresoStockRead,
    status_code=status.HTTP_201_CREATED,
)
def registrar_ingreso(
    repuesto_id: int,
    datos: IngresoStockCreate,
    session: Session = Depends(get_session),
    usuario: Usuario = Depends(
        requerir_roles(RolUsuario.MANTENIMIENTO, RolUsuario.ENCARGADO)
    ),
):
    return service.registrar_ingreso(session, repuesto_id, datos, usuario=usuario)


@router.get(
    "/{repuesto_id}/movimientos",
    response_model=list[MovimientoStockRead],
)
def listar_movimientos(
    repuesto_id: int,
    session: Session = Depends(get_session),
):
    return service.listar_movimientos(session, repuesto_id)


@router.post(
    "/{repuesto_id}/consumos",
    response_model=ConsumoStockRead,
    status_code=status.HTTP_201_CREATED,
)
def registrar_consumo(
    repuesto_id: int,
    datos: ConsumoStockCreate,
    session: Session = Depends(get_session),
    usuario: Usuario = Depends(
        requerir_roles(RolUsuario.MANTENIMIENTO, RolUsuario.ENCARGADO)
    ),
):
    return service.registrar_consumo(session, repuesto_id, datos, usuario=usuario)


@router.post(
    "/pedidos-compra/{pedido_id}/recepciones",
    response_model=RecepcionCompraRead,
    status_code=status.HTTP_201_CREATED,
)
def registrar_recepcion_compra(
    pedido_id: int,
    datos: RecepcionCompraCreate,
    session: Session = Depends(get_session),
    usuario: Usuario = Depends(
        requerir_roles(RolUsuario.MANTENIMIENTO, RolUsuario.ENCARGADO)
    ),
):
    return service.registrar_recepcion_compra(
        session,
        pedido_id,
        datos,
        usuario=usuario,
    )


@router.get(
    "/pedidos-compra/{pedido_id}/recepciones",
    response_model=list[MovimientoStockRead],
)
def listar_recepciones_compra(
    pedido_id: int,
    session: Session = Depends(get_session),
):
    return service.listar_recepciones_compra(session, pedido_id)
