from sqlmodel import SQLModel, Field


class Repuesto(SQLModel, table=True):
    __tablename__ = "repuestos"

    id: int | None = Field(default=None, primary_key=True)

    codigo: str = Field(index=True, unique=True, max_length=50)
    nombre: str = Field(max_length=200)

    disponible: int = Field(default=0, ge=0)
    minimo: int = Field(default=0, ge=0)

    unidad: str = Field(default="unid.", max_length=30)
    ubicacion: str = Field(default="Sin ubicación", max_length=200)

    activo: bool = Field(default=True)


class RepuestoRead(SQLModel):
    id: int
    codigo: str
    nombre: str
    disponible: int
    reservado: int = 0
    disponible_libre: int = 0
    minimo: int
    unidad: str
    ubicacion: str
    estado: str
    activo: bool


class RepuestoCreate(SQLModel):
    codigo: str = Field(min_length=1, max_length=50)
    nombre: str = Field(min_length=1, max_length=200)
    minimo: int = Field(default=0, ge=0)
    unidad: str = Field(default="unid.", min_length=1, max_length=30)
    ubicacion: str = Field(default="Sin ubicación", max_length=200)


class RepuestoUpdate(SQLModel):
    codigo: str | None = Field(default=None, min_length=1, max_length=50)
    nombre: str | None = Field(default=None, min_length=1, max_length=200)
    minimo: int | None = Field(default=None, ge=0)
    unidad: str | None = Field(default=None, min_length=1, max_length=30)
    ubicacion: str | None = Field(default=None, max_length=200)


class PedidoActivoResumen(SQLModel):
    id: int
    codigo_pedido: str
    cantidad: int
    unidad: str
    estado: str
    prioridad: str


class NecesidadReposicionItem(SQLModel):
    id: int
    codigo: str
    nombre: str
    disponible: int
    reservado: int
    disponible_libre: int
    minimo: int
    deficit: int
    reposicion_sugerida: int
    unidad: str
    ubicacion: str
    estado: str
    critico: bool
    pedido_activo: PedidoActivoResumen | None = None


class NecesidadesReposicionRead(SQLModel):
    total_repuestos: int
    total_criticos: int
    pedidos_en_tramite: int
    nivel_cobertura: int
    criticos: list[NecesidadReposicionItem]
    normales: list[NecesidadReposicionItem]
