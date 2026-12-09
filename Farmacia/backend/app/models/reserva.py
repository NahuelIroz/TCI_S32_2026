from datetime import datetime, timezone
from enum import Enum

from pydantic import field_validator
from sqlalchemy import Column, DateTime, String
from sqlmodel import SQLModel, Field


class EstadoReserva(str, Enum):
    ACTIVA = "Activa"
    LIBERADA = "Liberada"
    CONSUMIDA = "Consumida"


class ReservaRepuesto(SQLModel, table=True):
    __tablename__ = "reservas_repuesto"

    id: int | None = Field(default=None, primary_key=True)
    codigo: str = Field(index=True, unique=True, max_length=50)
    repuesto_id: int = Field(foreign_key="repuestos.id", index=True)
    tarea_id: int | None = Field(default=None, foreign_key="tareas.id", index=True)
    cantidad: int = Field(gt=0)
    maquina: str = Field(max_length=200)
    fecha_programada: str = Field(default="", max_length=50)
    motivo: str = Field(max_length=500)
    solicitante_id: int | None = Field(default=None, foreign_key="usuarios.id")
    solicitante: str = Field(max_length=200)
    estado: str = Field(
        default=EstadoReserva.ACTIVA.value,
        sa_column=Column(String(30), nullable=False, index=True),
    )
    motivo_liberacion: str | None = Field(default=None, max_length=500)
    autorizado_por_id: int | None = Field(default=None, foreign_key="usuarios.id")
    autorizado_por: str | None = Field(default=None, max_length=200)
    fecha_liberacion: datetime | None = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), nullable=True),
    )
    ejecutado_por_id: int | None = Field(default=None, foreign_key="usuarios.id")
    ejecutado_por: str | None = Field(default=None, max_length=200)
    fecha_ejecucion: datetime | None = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), nullable=True),
    )
    fecha_creacion: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class ReservaCreate(SQLModel):
    repuesto_id: int = Field(gt=0)
    tarea_id: int | None = Field(default=None, gt=0)
    cantidad: int = Field(gt=0)
    maquina: str = Field(min_length=1, max_length=200)
    fecha_programada: str = Field(default="", max_length=50)
    motivo: str = Field(min_length=1, max_length=500)

    @field_validator("maquina", "motivo")
    @classmethod
    def validar_no_vacio(cls, valor: str) -> str:
        valor = valor.strip()
        if not valor:
            raise ValueError("El campo no puede estar vacío")
        return valor


class ReservaLiberarRequest(SQLModel):
    motivo_liberacion: str = Field(min_length=1, max_length=500)

    @field_validator("motivo_liberacion")
    @classmethod
    def validar_motivo(cls, valor: str) -> str:
        valor = valor.strip()
        if not valor:
            raise ValueError("El motivo de liberación es obligatorio")
        return valor


class ReservaEjecutarRequest(SQLModel):
    orden_trabajo: str = Field(default="", max_length=100)
    observaciones: str = Field(default="", max_length=500)


class ReservaRead(SQLModel):
    id: int
    codigo: str
    repuesto_id: int
    tarea_id: int | None = None
    repuesto_codigo: str
    repuesto_nombre: str
    unidad: str
    cantidad: int
    maquina: str
    fecha_programada: str
    motivo: str
    solicitante: str
    estado: EstadoReserva
    motivo_liberacion: str | None = None
    autorizado_por: str | None = None
    fecha_liberacion: datetime | None = None
    ejecutado_por: str | None = None
    fecha_ejecucion: datetime | None = None
    fecha_creacion: datetime


class ReservaEjecutarRead(SQLModel):
    reserva: ReservaRead
    movimiento_id: int
    stock_anterior: int
    stock_actual: int
    stock_disponible_libre: int
    alerta_umbral_emitida: bool = False
