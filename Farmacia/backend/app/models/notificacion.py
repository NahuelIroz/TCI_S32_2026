from datetime import datetime, timezone
from enum import Enum
import json

from sqlalchemy import Column, DateTime, String
from sqlmodel import SQLModel, Field


class TipoNotificacion(str, Enum):
    INCIDENTE = "incidente"
    CAMBIO_PARTE = "cambio_parte"
    SOLICITUD_COMPRA = "solicitud_compra"
    INFORME_RESOLUCION = "informe_resolucion"
    ALERTA_UMBRAL = "alerta_umbral"
    LIBERACION_RESERVA = "liberacion_reserva"


class Notificacion(SQLModel, table=True):
    __tablename__ = "notificaciones"

    id: int | None = Field(default=None, primary_key=True)
    codigo: str = Field(index=True, unique=True, max_length=50)
    tipo: str = Field(sa_column=Column(String(50), nullable=False, index=True))
    asunto: str = Field(max_length=300)
    destinatarios_json: str = Field(default="[]")
    cuerpo: str
    leido: bool = Field(default=False)
    repuesto_id: int | None = Field(default=None, foreign_key="repuestos.id")
    incidencia_id: int | None = Field(default=None, foreign_key="incidencias.id")
    pedido_compra_id: int | None = Field(default=None, foreign_key="pedidos_compra.id")
    reserva_id: int | None = Field(default=None)
    fecha: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )

    @property
    def destinatarios(self) -> list[str]:
        try:
            valor = json.loads(self.destinatarios_json)
            return valor if isinstance(valor, list) else []
        except Exception:
            return []


class NotificacionRead(SQLModel):
    id: int
    codigo: str
    tipo: TipoNotificacion
    asunto: str
    destinatarios: list[str]
    cuerpo: str
    leido: bool
    repuesto_id: int | None = None
    incidencia_id: int | None = None
    pedido_compra_id: int | None = None
    reserva_id: int | None = None
    fecha: datetime
