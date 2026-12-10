from fastapi import HTTPException
from sqlalchemy import func
from sqlmodel import Session, select

from app.models.incidencia import EstadoIncidencia, Incidencia
from app.models.maquina import Maquina
from app.models.movimiento_stock import (
    ConsumoStockCreate,
    ConsumoStockRead,
    IngresoStockCreate,
    IngresoStockRead,
    MovimientoStock,
    MovimientoStockRead,
    RecepcionCompraCreate,
    RecepcionCompraRead,
    TipoMovimientoStock,
)
from app.models.notificacion import TipoNotificacion
from app.models.pedido_compra import EstadoPedido, PedidoCompra
from app.models.usuario import Usuario
from app.repositories.movimiento_stock_repository import MovimientoStockRepository
from app.repositories.reserva_repository import ReservaRepository
from app.services.notificacion_service import NotificacionService


class MovimientoStockService:

    def __init__(
        self,
        repository: MovimientoStockRepository | None = None,
        reserva_repository: ReservaRepository | None = None,
        notificaciones: NotificacionService | None = None,
    ):
        self.repository = repository or MovimientoStockRepository()
        self.reserva_repository = reserva_repository or ReservaRepository()
        self.notificaciones = notificaciones or NotificacionService()

    def registrar_ingreso(
        self,
        session: Session,
        repuesto_id: int,
        datos: IngresoStockCreate,
        usuario: Usuario | None = None,
    ) -> IngresoStockRead:
        if datos.cantidad <= 0:
            raise HTTPException(
                status_code=422,
                detail="La cantidad debe ser mayor a cero",
            )

        tecnico_responsable = (
            datos.tecnico_delegado.strip()
            or (f"{usuario.nombre} ({usuario.rol.value})" if usuario else "")
        )

        if not all([
            datos.remito.strip(),
            datos.ubicacion.strip(),
            datos.proveedor.strip(),
            tecnico_responsable,
        ]):
            raise HTTPException(
                status_code=422,
                detail="Los campos obligatorios no pueden estar vacíos",
            )

        try:
            repuesto = self.repository.obtener_repuesto_para_actualizar(
                session,
                repuesto_id,
            )

            if repuesto is None:
                raise HTTPException(status_code=404, detail="Repuesto no encontrado")

            stock_anterior = repuesto.disponible

            repuesto.disponible += datos.cantidad
            repuesto.ubicacion = datos.ubicacion.strip()
            session.add(repuesto)

            movimiento = MovimientoStock(
                repuesto_id=repuesto_id,
                tipo=TipoMovimientoStock.INGRESO,
                cantidad=datos.cantidad,
                motivo="Recepción de compra RN-08",
                remito=datos.remito.strip(),
                ubicacion=datos.ubicacion.strip(),
                proveedor=datos.proveedor.strip(),
                tecnico_delegado=tecnico_responsable,
                observaciones=datos.observaciones.strip(),
            )

            self.repository.crear_movimiento(session, movimiento)

            self.notificaciones.emitir_sin_commit(
                session=session,
                tipo=TipoNotificacion.CAMBIO_PARTE,
                asunto=f"CARGA RN-08: {datos.cantidad} {repuesto.unidad} ingresadas de {repuesto.nombre}",
                destinatarios=[
                    "encargados@planta.farmacia.com",
                    "compras@planta.farmacia.com",
                ],
                cuerpo=(
                    f"Remito {datos.remito.strip()}: ingresaron {datos.cantidad} {repuesto.unidad} "
                    f"de {repuesto.codigo} en {datos.ubicacion.strip()}. "
                    f"Stock físico actual: {repuesto.disponible} {repuesto.unidad}."
                ),
                repuesto_id=repuesto.id,
            )

            session.commit()
            session.refresh(movimiento)
            session.refresh(repuesto)

            return IngresoStockRead(
                movimiento=MovimientoStockRead.model_validate(movimiento),
                stock_anterior=stock_anterior,
                stock_actual=repuesto.disponible,
            )

        except Exception:
            session.rollback()
            raise

    def registrar_consumo(
        self,
        session: Session,
        repuesto_id: int,
        datos: ConsumoStockCreate,
        usuario: Usuario | None = None,
    ) -> ConsumoStockRead:
        autor_consumo = (
            f"{usuario.nombre} ({usuario.rol.value})"
            if usuario is not None
            else (datos.tecnico or "").strip()
        )

        if not all([
            datos.maquina.strip(),
            datos.orden_trabajo.strip(),
            datos.motivo.strip(),
            autor_consumo,
        ]):
            raise HTTPException(
                status_code=422,
                detail="Los campos obligatorios no pueden estar vacíos",
            )

        incidencia = session.get(Incidencia, datos.incidencia_id)
        if incidencia is None:
            raise HTTPException(
                status_code=404,
                detail="La incidencia seleccionada no existe",
            )

        if incidencia.estado != EstadoIncidencia.EN_REPARACION:
            raise HTTPException(
                status_code=409,
                detail=(
                    "Solo se pueden registrar consumos "
                    "en incidencias que estén En reparación"
                ),
            )

        maquina_incidencia = session.get(Maquina, incidencia.maquina_id)
        if maquina_incidencia is None:
            raise HTTPException(
                status_code=404,
                detail="La máquina asociada a la incidencia no existe",
            )

        if datos.maquina.strip() != maquina_incidencia.nombre:
            raise HTTPException(
                status_code=422,
                detail="La máquina no coincide con la incidencia seleccionada",
            )

        try:
            repuesto = self.repository.obtener_repuesto_para_actualizar(
                session,
                repuesto_id,
            )
            if repuesto is None:
                raise HTTPException(status_code=404, detail="Repuesto no encontrado")

            stock_reservado = self.reserva_repository.sumar_reservado_activo(
                session,
                repuesto.id,
            )
            disponible_libre = max(0, repuesto.disponible - stock_reservado)

            if datos.cantidad > disponible_libre:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Stock disponible insuficiente. "
                        f"Físico: {repuesto.disponible}. "
                        f"Reservado (RN-05): {stock_reservado}. "
                        f"Disponible libre: {disponible_libre}. "
                        f"Solicitado: {datos.cantidad}."
                    ),
                )

            stock_anterior = repuesto.disponible
            repuesto.disponible -= datos.cantidad
            session.add(repuesto)

            movimiento = MovimientoStock(
                repuesto_id=repuesto_id,
                incidencia_id=incidencia.id,
                tipo=TipoMovimientoStock.CONSUMO,
                cantidad=datos.cantidad,
                motivo=datos.motivo.strip(),
                maquina=maquina_incidencia.nombre,
                orden_trabajo=datos.orden_trabajo.strip(),
                tecnico=autor_consumo,
            )

            self.repository.crear_movimiento(session, movimiento)

            disponible_libre_post = max(0, repuesto.disponible - stock_reservado)

            self.notificaciones.emitir_sin_commit(
                session=session,
                tipo=TipoNotificacion.CAMBIO_PARTE,
                asunto=f"USO RN-01: {datos.cantidad} {repuesto.unidad} consumidas en {maquina_incidencia.nombre}",
                destinatarios=[
                    "encargados@planta.farmacia.com",
                    "supervisores@planta.farmacia.com",
                ],
                cuerpo=(
                    f"Orden {datos.orden_trabajo.strip()} por {autor_consumo}: "
                    f"{repuesto.nombre} ({repuesto.codigo}). "
                    f"Stock físico restante: {repuesto.disponible} {repuesto.unidad} "
                    f"(disponible libre: {disponible_libre_post})."
                ),
                repuesto_id=repuesto.id,
                incidencia_id=incidencia.id,
            )

            alerta_umbral_emitida = False
            notificacion_umbral_id = None
            if disponible_libre_post <= repuesto.minimo:
                alerta_umbral_emitida = True
                notif_umbral = self.notificaciones.emitir_sin_commit(
                    session=session,
                    tipo=TipoNotificacion.ALERTA_UMBRAL,
                    asunto=f"ALERTA RN-02: Stock mínimo alcanzado para {repuesto.nombre}",
                    destinatarios=[
                        "encargados@planta.farmacia.com",
                        "gerencia@planta.farmacia.com",
                        "compras@planta.farmacia.com",
                    ],
                    cuerpo=(
                        f"El repuesto {repuesto.codigo} cayó a {disponible_libre_post} "
                        f"{repuesto.unidad} disponibles libres (stock físico: {repuesto.disponible}, "
                        f"reservado: {stock_reservado}, umbral mínimo: {repuesto.minimo}). "
                        f"Incluido en lista de necesidades de reposición."
                    ),
                    repuesto_id=repuesto.id,
                    incidencia_id=incidencia.id,
                )
                notificacion_umbral_id = notif_umbral.id

            session.commit()
            session.refresh(movimiento)
            session.refresh(repuesto)

            return ConsumoStockRead(
                movimiento=MovimientoStockRead.model_validate(movimiento),
                stock_anterior=stock_anterior,
                stock_actual=repuesto.disponible,
                stock_reservado=stock_reservado,
                stock_disponible_libre=disponible_libre_post,
                alerta_umbral_emitida=alerta_umbral_emitida,
                notificacion_umbral_id=notificacion_umbral_id,
            )

        except Exception:
            session.rollback()
            raise

    def listar_movimientos(
        self,
        session: Session,
        repuesto_id: int,
    ) -> list[MovimientoStockRead]:
        movimientos = self.repository.listar_por_repuesto(session, repuesto_id)
        return [
            MovimientoStockRead.model_validate(movimiento)
            for movimiento in movimientos
        ]

    def registrar_recepcion_compra(
        self,
        session: Session,
        pedido_id: int,
        datos: RecepcionCompraCreate,
        usuario: Usuario | None = None,
    ) -> RecepcionCompraRead:
        tecnico_responsable = (
            datos.tecnico_delegado.strip()
            or (f"{usuario.nombre} ({usuario.rol.value})" if usuario else "")
        )

        if not all([
            datos.remito.strip(),
            datos.ubicacion.strip(),
            datos.proveedor.strip(),
            tecnico_responsable,
        ]):
            raise HTTPException(
                status_code=422,
                detail="Completá todos los campos obligatorios.",
            )

        try:
            pedido = session.exec(
                select(PedidoCompra)
                .where(PedidoCompra.id == pedido_id)
                .with_for_update()
            ).first()

            if pedido is None:
                raise HTTPException(
                    status_code=404,
                    detail="Pedido de compra no encontrado.",
                )

            if pedido.estado != EstadoPedido.APROBADO:
                raise HTTPException(
                    status_code=409,
                    detail="Solo se pueden recibir pedidos con estado Aprobado.",
                )

            cantidad_recibida = int(
                session.exec(
                    select(
                        func.coalesce(func.sum(MovimientoStock.cantidad), 0)
                    ).where(
                        MovimientoStock.pedido_compra_id == pedido_id,
                        MovimientoStock.tipo == TipoMovimientoStock.INGRESO,
                    )
                ).one()
            )

            cantidad_pendiente = pedido.cantidad - cantidad_recibida

            if datos.cantidad > cantidad_pendiente:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        f"El pedido tiene {cantidad_pendiente} "
                        "unidades pendientes de recepción. "
                        f"No se pueden recibir {datos.cantidad}."
                    ),
                )

            repuesto = self.repository.obtener_repuesto_para_actualizar(
                session,
                pedido.repuesto_id,
            )
            if repuesto is None:
                raise HTTPException(
                    status_code=404,
                    detail="Repuesto asociado no encontrado.",
                )

            stock_anterior = repuesto.disponible

            repuesto.disponible += datos.cantidad
            repuesto.ubicacion = datos.ubicacion.strip()
            session.add(repuesto)

            movimiento = MovimientoStock(
                repuesto_id=pedido.repuesto_id,
                pedido_compra_id=pedido.id,
                tipo=TipoMovimientoStock.INGRESO,
                cantidad=datos.cantidad,
                motivo="Recepción de compra RN-08",
                remito=datos.remito.strip(),
                ubicacion=datos.ubicacion.strip(),
                proveedor=datos.proveedor.strip(),
                tecnico_delegado=tecnico_responsable,
                observaciones=datos.observaciones.strip(),
            )
            session.add(movimiento)

            total_recibido = cantidad_recibida + datos.cantidad
            pendiente = pedido.cantidad - total_recibido

            if pendiente == 0:
                pedido.estado = EstadoPedido.RECIBIDO
                session.add(pedido)

            self.notificaciones.emitir_sin_commit(
                session=session,
                tipo=TipoNotificacion.CAMBIO_PARTE,
                asunto=f"RECEPCIÓN RN-08: {datos.cantidad} {repuesto.unidad} recibidas para pedido #{pedido.id}",
                destinatarios=[
                    "encargados@planta.farmacia.com",
                    "compras@planta.farmacia.com",
                ],
                cuerpo=(
                    f"Remito {datos.remito.strip()}: ingresaron {datos.cantidad} {repuesto.unidad} "
                    f"de {repuesto.nombre} ({repuesto.codigo}) en {datos.ubicacion.strip()}. "
                    f"Pendiente del pedido: {pendiente}."
                ),
                repuesto_id=repuesto.id,
                pedido_compra_id=pedido.id,
            )

            session.commit()
            session.refresh(movimiento)
            session.refresh(repuesto)
            session.refresh(pedido)

            return RecepcionCompraRead(
                movimiento=MovimientoStockRead.model_validate(movimiento),
                stock_anterior=stock_anterior,
                stock_actual=repuesto.disponible,
                pedido_compra_id=pedido.id,
                cantidad_solicitada=pedido.cantidad,
                cantidad_recibida_acumulada=total_recibido,
                cantidad_pendiente=pendiente,
                estado_pedido=pedido.estado.value,
            )

        except Exception:
            session.rollback()
            raise

    def listar_recepciones_compra(
        self,
        session: Session,
        pedido_id: int,
    ) -> list[MovimientoStockRead]:
        pedido = session.get(PedidoCompra, pedido_id)
        if pedido is None:
            raise HTTPException(
                status_code=404,
                detail="Pedido de compra no encontrado",
            )

        movimientos = session.exec(
            select(MovimientoStock)
            .where(
                MovimientoStock.pedido_compra_id == pedido_id,
                MovimientoStock.tipo == TipoMovimientoStock.INGRESO,
            )
            .order_by(MovimientoStock.fecha.desc())
        ).all()

        return [
            MovimientoStockRead.model_validate(movimiento)
            for movimiento in movimientos
        ]
