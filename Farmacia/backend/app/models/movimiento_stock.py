
from datetime import datetime, timezone
from enum import Enum

from sqlmodel import SQLModel, Field


class TipoMovimientoStock(str, Enum):
    INGRESO = "INGRESO"
    CONSUMO = "CONSUMO"
    AJUSTE = "AJUSTE"


class MovimientoStock(SQLModel, table=True):
    __tablename__ = "movimientos_stock"

    id: int | None = Field(default=None, primary_key=True)

    repuesto_id: int = Field(
        foreign_key="repuestos.id",
        index=True
    )

    incidencia_id: int | None = Field(
        default=None,
        foreign_key="incidencias.id",
        index=True
    )


    pedido_compra_id: int | None = Field(
        default=None,
        foreign_key="pedidos_compra.id",
        index=True
    )


    tipo: TipoMovimientoStock

    cantidad: int = Field(gt=0)

    motivo: str = Field(max_length=300)

    fecha: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    remito: str | None = Field(default=None, max_length=100)

    ubicacion: str | None = Field(default=None, max_length=200)

    proveedor: str | None = Field(default=None, max_length=200)

    tecnico_delegado: str | None = Field(
        default=None,
        max_length=200
    )

    observaciones: str | None = Field(default=None)


    maquina: str | None = Field(
        default=None,
        max_length=200
    )

    orden_trabajo: str | None = Field(
        default=None,
        max_length=100
    )

    tecnico: str | None = Field(
        default=None,
        max_length=200
    )



class IngresoStockCreate(SQLModel):
    cantidad: int = Field(gt=0)

    remito: str = Field(min_length=1, max_length=100)

    ubicacion: str = Field(min_length=1, max_length=200)

    proveedor: str = Field(min_length=1, max_length=200)

    tecnico_delegado: str = Field(
        min_length=1,
        max_length=200
    )

    observaciones: str = ""


class MovimientoStockRead(SQLModel):
    id: int
    repuesto_id: int
    tipo: TipoMovimientoStock
    cantidad: int
    motivo: str
    fecha: datetime
    incidencia_id: int | None = None
    remito: str | None = None
    ubicacion: str | None = None
    proveedor: str | None = None
    tecnico_delegado: str | None = None
    observaciones: str | None = None
    pedido_compra_id: int | None = None
    maquina: str | None = None
    orden_trabajo: str | None = None
    tecnico: str | None = None


class IngresoStockRead(SQLModel):
    movimiento: MovimientoStockRead
    stock_anterior: int
    stock_actual: int
    maquina: str | None = None
    orden_trabajo: str | None = None
    tecnico: str | None = None




class ConsumoStockCreate(SQLModel):
    cantidad: int = Field(gt=0)

    maquina: str = Field(min_length=1, max_length=200)

    incidencia_id: int = Field(gt=0)

    orden_trabajo: str = Field(
        min_length=1,
        max_length=100
    )

    motivo: str = Field(min_length=1, max_length=300)

    tecnico: str | None = Field(default=None, max_length=200)


class ConsumoStockRead(SQLModel):
    movimiento: MovimientoStockRead
    stock_anterior: int
    stock_actual: int
    stock_reservado: int = 0
    stock_disponible_libre: int = 0
    alerta_umbral_emitida: bool = False
    notificacion_umbral_id: int | None = None


class RecepcionCompraCreate(IngresoStockCreate):
    pass


class RecepcionCompraRead(IngresoStockRead):
    pedido_compra_id: int
    cantidad_solicitada: int
    cantidad_recibida_acumulada: int
    cantidad_pendiente: int
    estado_pedido: str

