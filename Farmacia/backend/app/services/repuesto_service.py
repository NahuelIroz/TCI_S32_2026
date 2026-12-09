from datetime import datetime

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.models.movimiento_stock import MovimientoStock, TipoMovimientoStock
from app.models.pedido_compra import EstadoPedido, PedidoCompra
from app.models.repuesto import (
    NecesidadReposicionItem,
    NecesidadesReposicionRead,
    PedidoActivoResumen,
    Repuesto,
    RepuestoCreate,
    RepuestoRead,
    RepuestoUpdate,
)
from app.repositories.repuesto_repository import RepuestoRepository
from app.repositories.reserva_repository import ReservaRepository


class RepuestoService:

    def __init__(
        self,
        repository: RepuestoRepository | None = None,
        reserva_repository: ReservaRepository | None = None,
    ):
        self.repository = repository or RepuestoRepository()
        self.reserva_repository = reserva_repository or ReservaRepository()

    def calcular_estado(self, disponible_libre: int, minimo: int) -> str:
        if disponible_libre <= 0:
            return "Agotado"
        if disponible_libre <= minimo:
            return "Stock Bajo"
        return "Disponible"

    def convertir_respuesta(
        self,
        repuesto: Repuesto,
        reservado: int = 0,
    ) -> RepuestoRead:
        disponible_libre = max(0, repuesto.disponible - reservado)
        return RepuestoRead(
            id=repuesto.id,
            codigo=repuesto.codigo,
            nombre=repuesto.nombre,
            disponible=repuesto.disponible,
            reservado=reservado,
            disponible_libre=disponible_libre,
            minimo=repuesto.minimo,
            unidad=repuesto.unidad,
            ubicacion=repuesto.ubicacion,
            estado=self.calcular_estado(disponible_libre, repuesto.minimo),
            activo=repuesto.activo,
        )

    def listar(
        self,
        session: Session,
        buscar: str | None = None,
        incluir_inactivos: bool = False,
    ) -> list[RepuestoRead]:
        repuestos = self.repository.listar(session, buscar, incluir_inactivos)
        mapa_reservado = self.reserva_repository.mapa_reservado_activo(session)
        return [
            self.convertir_respuesta(r, mapa_reservado.get(r.id or 0, 0))
            for r in repuestos
        ]

    def obtener_por_id(
        self,
        session: Session,
        repuesto_id: int,
    ) -> RepuestoRead:
        repuesto = self.repository.obtener_por_id(session, repuesto_id)
        if repuesto is None:
            raise HTTPException(404, "Repuesto no encontrado")
        reservado = self.reserva_repository.sumar_reservado_activo(session, repuesto.id)
        return self.convertir_respuesta(repuesto, reservado)

    def obtener_por_codigo(
        self,
        session: Session,
        codigo: str,
    ) -> RepuestoRead:
        repuesto = self.repository.obtener_por_codigo(session, codigo)
        if repuesto is None:
            raise HTTPException(
                404,
                f"No se encontró ningún repuesto con el código '{codigo}'",
            )
        reservado = self.reserva_repository.sumar_reservado_activo(session, repuesto.id)
        return self.convertir_respuesta(repuesto, reservado)

    def listar_necesidades(self, session: Session) -> NecesidadesReposicionRead:
        repuestos = self.repository.listar(session, buscar=None, incluir_inactivos=False)
        mapa_reservado = self.reserva_repository.mapa_reservado_activo(session)

        pedidos_activos = list(
            session.exec(
                select(PedidoCompra)
                .where(
                    PedidoCompra.estado.notin_(
                        [EstadoPedido.RECIBIDO, EstadoPedido.RECHAZADO]
                    )
                )
                .order_by(PedidoCompra.id.desc())
            ).all()
        )
        mapa_pedido_por_repuesto: dict[int, PedidoCompra] = {}
        for ped in pedidos_activos:
            if ped.repuesto_id not in mapa_pedido_por_repuesto:
                mapa_pedido_por_repuesto[ped.repuesto_id] = ped

        criticos: list[NecesidadReposicionItem] = []
        normales: list[NecesidadReposicionItem] = []

        for rep in repuestos:
            rep_id = rep.id or 0
            reservado = mapa_reservado.get(rep_id, 0)
            disponible_libre = max(0, rep.disponible - reservado)
            es_critico = disponible_libre <= rep.minimo
            deficit = max(0, rep.minimo - disponible_libre)
            reposicion_sugerida = max(deficit * 2, 5) if es_critico else 0

            pedido = mapa_pedido_por_repuesto.get(rep_id)
            pedido_resumen = None
            if pedido is not None:
                anio = pedido.fecha.year if isinstance(pedido.fecha, datetime) else 2026
                pedido_resumen = PedidoActivoResumen(
                    id=pedido.id or 0,
                    codigo_pedido=f"PED-{anio}-{pedido.id:05d}",
                    cantidad=pedido.cantidad,
                    unidad=rep.unidad,
                    estado=pedido.estado.value if hasattr(pedido.estado, "value") else str(pedido.estado),
                    prioridad=str(pedido.prioridad),
                )

            item = NecesidadReposicionItem(
                id=rep_id,
                codigo=rep.codigo,
                nombre=rep.nombre,
                disponible=rep.disponible,
                reservado=reservado,
                disponible_libre=disponible_libre,
                minimo=rep.minimo,
                deficit=deficit,
                reposicion_sugerida=reposicion_sugerida,
                unidad=rep.unidad,
                ubicacion=rep.ubicacion,
                estado=self.calcular_estado(disponible_libre, rep.minimo),
                critico=es_critico,
                pedido_activo=pedido_resumen,
            )
            if es_critico:
                criticos.append(item)
            else:
                normales.append(item)

        total = len(repuestos)
        cobertura = round((len(normales) / total) * 100) if total > 0 else 100

        return NecesidadesReposicionRead(
            total_repuestos=total,
            total_criticos=len(criticos),
            pedidos_en_tramite=len(pedidos_activos),
            nivel_cobertura=cobertura,
            criticos=criticos,
            normales=normales,
        )

    def crear(
        self,
        session: Session,
        datos: RepuestoCreate,
    ) -> RepuestoRead:
        codigo = datos.codigo.strip()
        nombre = datos.nombre.strip()

        if not codigo or not nombre:
            raise HTTPException(422, "Código y nombre son obligatorios")

        if self.repository.obtener_por_codigo(session, codigo):
            raise HTTPException(409, "Ya existe un repuesto con ese código")

        repuesto = Repuesto(
            **datos.model_dump(exclude={"codigo", "nombre"}),
            codigo=codigo,
            nombre=nombre,
            disponible=0,
            activo=True,
        )

        try:
            repuesto = self.repository.crear(session, repuesto)
        except IntegrityError as error:
            session.rollback()
            raise HTTPException(409, "Ya existe un repuesto con ese código") from error

        return self.convertir_respuesta(repuesto, 0)

    def actualizar(
        self,
        session: Session,
        repuesto_id: int,
        datos: RepuestoUpdate,
    ) -> RepuestoRead:
        repuesto = self.repository.obtener_por_id(session, repuesto_id)
        if repuesto is None:
            raise HTTPException(404, "Repuesto no encontrado")

        cambios = datos.model_dump(exclude_unset=True)

        for campo in ("codigo", "nombre"):
            if campo in cambios:
                valor = cambios[campo]
                if valor is None or not valor.strip():
                    raise HTTPException(422, f"El campo {campo} es obligatorio")
                cambios[campo] = valor.strip()

        if "codigo" in cambios:
            existente = self.repository.obtener_por_codigo(session, cambios["codigo"])
            if existente is not None and existente.id != repuesto_id:
                raise HTTPException(409, "Ya existe otro repuesto con ese código")

        for campo, valor in cambios.items():
            if valor is None:
                raise HTTPException(422, f"El campo {campo} no admite null")
            setattr(repuesto, campo, valor)

        try:
            repuesto = self.repository.actualizar(session, repuesto)
        except IntegrityError as error:
            session.rollback()
            raise HTTPException(409, "Ya existe otro repuesto con ese código") from error

        reservado = self.reserva_repository.sumar_reservado_activo(session, repuesto.id)
        return self.convertir_respuesta(repuesto, reservado)

    def cambiar_activo(
        self,
        session: Session,
        repuesto_id: int,
        activo: bool,
    ) -> RepuestoRead:
        repuesto = self.repository.obtener_por_id(session, repuesto_id)
        if repuesto is None:
            raise HTTPException(404, "Repuesto no encontrado")

        repuesto.activo = activo
        repuesto = self.repository.actualizar(session, repuesto)
        reservado = self.reserva_repository.sumar_reservado_activo(session, repuesto.id)
        return self.convertir_respuesta(repuesto, reservado)


def seed_repuestos_si_no_existen(session: Session) -> None:
    repuestos_base = [
        Repuesto(
            codigo="SKU-6204-2R",
            nombre="Rodamiento Rígido de Bolas SKF 6204-2RSH",
            disponible=28,
            minimo=10,
            unidad="unid.",
            ubicacion="Pasillo A · Estante 2 (Nivel 1)",
        ),
        Repuesto(
            codigo="SKU-VLV-420",
            nombre="Válvula Solenoide Festo 24V DC 5/2",
            disponible=2,
            minimo=5,
            unidad="unid.",
            ubicacion="Pasillo B · Gabinete 4 (Nivel 3)",
        ),
        Repuesto(
            codigo="SKU-FLT-880",
            nombre="Filtro de Aire Compresor Atlas Copco",
            disponible=15,
            minimo=4,
            unidad="unid.",
            ubicacion="Pasillo A · Estante 1 (Nivel 2)",
        ),
        Repuesto(
            codigo="SKU-COR-900",
            nombre="Correa Dentada Sincrónica 8M",
            disponible=0,
            minimo=3,
            unidad="unid.",
            ubicacion="Pasillo C · Estante 3 (Nivel 1)",
        ),
    ]

    for repuesto in repuestos_base:
        existente = session.exec(
            select(Repuesto).where(Repuesto.codigo == repuesto.codigo)
        ).first()
        if existente is None:
            session.add(repuesto)
            session.flush()
            if repuesto.disponible > 0:
                session.add(
                    MovimientoStock(
                        repuesto_id=repuesto.id,
                        tipo=TipoMovimientoStock.INGRESO,
                        cantidad=repuesto.disponible,
                        motivo="Inventario inicial verificado",
                        remito=f"INV-INI-{repuesto.codigo}",
                        ubicacion=repuesto.ubicacion,
                        proveedor="Inventario Base",
                        tecnico_delegado="Sistema",
                        observaciones="Carga inicial de stock",
                    )
                )

    session.commit()
