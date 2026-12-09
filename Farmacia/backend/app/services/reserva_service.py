from datetime import datetime, timezone
from uuid import uuid4

from fastapi import HTTPException
from sqlmodel import Session, select

from app.models.movimiento_stock import MovimientoStock, TipoMovimientoStock
from app.models.notificacion import TipoNotificacion
from app.models.repuesto import Repuesto
from app.models.reserva import (
    EstadoReserva,
    ReservaCreate,
    ReservaEjecutarRead,
    ReservaEjecutarRequest,
    ReservaLiberarRequest,
    ReservaRead,
    ReservaRepuesto,
)
from app.models.tarea import Tarea
from app.models.usuario import Usuario
from app.repositories.reserva_repository import ReservaRepository
from app.services.notificacion_service import NotificacionService


class ReservaService:

    def __init__(
        self,
        repository: ReservaRepository | None = None,
        notificaciones: NotificacionService | None = None,
    ):
        self.repository = repository or ReservaRepository()
        self.notificaciones = notificaciones or NotificacionService()

    def convertir_a_read(
        self,
        reserva: ReservaRepuesto,
        repuesto: Repuesto | None,
    ) -> ReservaRead:
        return ReservaRead(
            id=reserva.id or 0,
            codigo=reserva.codigo,
            repuesto_id=reserva.repuesto_id,
            tarea_id=reserva.tarea_id,
            repuesto_codigo=repuesto.codigo if repuesto else "N/A",
            repuesto_nombre=repuesto.nombre if repuesto else "Repuesto no encontrado",
            unidad=repuesto.unidad if repuesto else "unid.",
            cantidad=reserva.cantidad,
            maquina=reserva.maquina,
            fecha_programada=reserva.fecha_programada,
            motivo=reserva.motivo,
            solicitante=reserva.solicitante,
            estado=EstadoReserva(reserva.estado),
            motivo_liberacion=reserva.motivo_liberacion,
            autorizado_por=reserva.autorizado_por,
            fecha_liberacion=reserva.fecha_liberacion,
            ejecutado_por=reserva.ejecutado_por,
            fecha_ejecucion=reserva.fecha_ejecucion,
            fecha_creacion=reserva.fecha_creacion,
        )

    def listar(
        self,
        session: Session,
        estado: EstadoReserva | None = None,
        repuesto_id: int | None = None,
    ) -> list[ReservaRead]:
        filas = self.repository.listar(session, estado=estado, repuesto_id=repuesto_id)
        return [self.convertir_a_read(res, rep) for res, rep in filas]

    def crear(
        self,
        session: Session,
        datos: ReservaCreate,
        usuario: Usuario,
    ) -> ReservaRead:
        try:
            if datos.tarea_id is not None:
                tarea = session.get(Tarea, datos.tarea_id)
                if tarea is None:
                    raise HTTPException(status_code=404, detail="Tarea asociada no encontrada")

            repuesto = self.repository.obtener_repuesto_para_actualizar(
                session, datos.repuesto_id
            )
            if repuesto is None or not repuesto.activo:
                raise HTTPException(status_code=404, detail="Repuesto no encontrado o inactivo")

            reservado_actual = self.repository.sumar_reservado_activo(session, repuesto.id)
            disponible_libre = repuesto.disponible - reservado_actual

            if datos.cantidad > disponible_libre:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        f"Stock disponible insuficiente para reservar. "
                        f"Físico: {repuesto.disponible}, reservado: {reservado_actual}, "
                        f"disponible libre: {disponible_libre}, solicitado: {datos.cantidad}."
                    ),
                )

            reserva = ReservaRepuesto(
                codigo=f"TMP-{uuid4().hex[:10]}",
                repuesto_id=repuesto.id,
                tarea_id=datos.tarea_id,
                cantidad=datos.cantidad,
                maquina=datos.maquina.strip(),
                fecha_programada=datos.fecha_programada.strip(),
                motivo=datos.motivo.strip(),
                solicitante_id=usuario.id,
                solicitante=f"{usuario.nombre} ({usuario.rol.value})",
                estado=EstadoReserva.ACTIVA.value,
            )
            session.add(reserva)
            session.flush()
            reserva.codigo = f"RES-2026-{reserva.id:03d}"
            session.add(reserva)

            disponible_post = disponible_libre - datos.cantidad
            if disponible_post <= repuesto.minimo:
                self.notificaciones.emitir_sin_commit(
                    session=session,
                    tipo=TipoNotificacion.ALERTA_UMBRAL,
                    asunto=f"ALERTA RN-02: Stock disponible en umbral mínimo para {repuesto.nombre}",
                    destinatarios=[
                        "encargados@planta.farmacia.com",
                        "gerencia@planta.farmacia.com",
                        "compras@planta.farmacia.com",
                    ],
                    cuerpo=(
                        f"Tras la reserva {reserva.codigo} ({datos.cantidad} {repuesto.unidad}), "
                        f"el stock disponible libre de {repuesto.codigo} cayó a "
                        f"{disponible_post} {repuesto.unidad} (umbral mínimo: {repuesto.minimo})."
                    ),
                    repuesto_id=repuesto.id,
                    reserva_id=reserva.id,
                )

            session.commit()
            session.refresh(reserva)
            return self.convertir_a_read(reserva, repuesto)
        except Exception:
            session.rollback()
            raise

    def liberar(
        self,
        session: Session,
        reserva_id: int,
        datos: ReservaLiberarRequest,
        usuario: Usuario,
    ) -> ReservaRead:
        try:
            reserva = self.repository.obtener_para_actualizar(session, reserva_id)
            if reserva is None:
                raise HTTPException(status_code=404, detail="Reserva no encontrada")

            if reserva.estado != EstadoReserva.ACTIVA.value:
                raise HTTPException(
                    status_code=409,
                    detail=f"La reserva {reserva.codigo} ya se encuentra en estado '{reserva.estado}' y no puede liberarse nuevamente.",
                )

            repuesto = session.get(Repuesto, reserva.repuesto_id)

            reserva.estado = EstadoReserva.LIBERADA.value
            reserva.motivo_liberacion = datos.motivo_liberacion.strip()
            reserva.autorizado_por_id = usuario.id
            reserva.autorizado_por = f"{usuario.nombre} ({usuario.rol.value})"
            reserva.fecha_liberacion = datetime.now(timezone.utc)
            session.add(reserva)

            self.notificaciones.emitir_sin_commit(
                session=session,
                tipo=TipoNotificacion.LIBERACION_RESERVA,
                asunto=f"AVISO RN-05: Liberación autorizada de {repuesto.nombre if repuesto else 'repuesto'} ({reserva.codigo})",
                destinatarios=[
                    "encargado.manana@planta.farmacia.com",
                    "encargado.tarde@planta.farmacia.com",
                    "encargado.noche@planta.farmacia.com",
                    "mantenimiento@planta.farmacia.com",
                ],
                cuerpo=(
                    f"{reserva.autorizado_por} autorizó la liberación de {reserva.cantidad} "
                    f"{repuesto.unidad if repuesto else 'unid.'} reservadas para {reserva.maquina}. "
                    f"Motivo: {reserva.motivo_liberacion}. "
                    f"Impacto: el mantenimiento preventivo planificado queda sujeto a reposición."
                ),
                repuesto_id=reserva.repuesto_id,
                reserva_id=reserva.id,
            )

            session.commit()
            session.refresh(reserva)
            return self.convertir_a_read(reserva, repuesto)
        except Exception:
            session.rollback()
            raise

    def ejecutar_sin_commit(
        self,
        session: Session,
        reserva_id: int,
        datos: ReservaEjecutarRequest,
        usuario: Usuario | None,
    ) -> tuple[ReservaRepuesto, Repuesto, MovimientoStock, int, int, bool]:
        reserva = self.repository.obtener_para_actualizar(session, reserva_id)
        if reserva is None:
            raise HTTPException(status_code=404, detail="Reserva no encontrada")

        if reserva.estado != EstadoReserva.ACTIVA.value:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"La reserva {reserva.codigo} ya fue procesada "
                    f"(estado actual: '{reserva.estado}'). Operación rechazada para evitar doble descuento."
                ),
            )

        repuesto = self.repository.obtener_repuesto_para_actualizar(
            session, reserva.repuesto_id
        )
        if repuesto is None:
            raise HTTPException(status_code=404, detail="Repuesto asociado no encontrado")

        if repuesto.disponible < reserva.cantidad:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Stock físico insuficiente para ejecutar la reserva {reserva.codigo}. "
                    f"Físico: {repuesto.disponible}, requerido: {reserva.cantidad}."
                ),
            )

        stock_anterior = repuesto.disponible
        repuesto.disponible -= reserva.cantidad
        session.add(repuesto)

        ejecutor = (
            f"{usuario.nombre} ({usuario.rol.value})"
            if usuario is not None
            else "Sistema"
        )
        reserva.estado = EstadoReserva.CONSUMIDA.value
        reserva.ejecutado_por_id = usuario.id if usuario is not None else None
        reserva.ejecutado_por = ejecutor
        reserva.fecha_ejecucion = datetime.now(timezone.utc)
        session.add(reserva)

        movimiento = MovimientoStock(
            repuesto_id=repuesto.id,
            tipo=TipoMovimientoStock.CONSUMO,
            cantidad=reserva.cantidad,
            motivo="Ejecución de mantenimiento preventivo RN-10",
            maquina=reserva.maquina,
            orden_trabajo=(datos.orden_trabajo.strip() or reserva.codigo),
            tecnico=ejecutor,
            observaciones=datos.observaciones.strip() or reserva.motivo,
        )
        session.add(movimiento)
        session.flush()

        reservado_restante = self.repository.sumar_reservado_activo(session, repuesto.id)
        disponible_libre_post = repuesto.disponible - reservado_restante

        self.notificaciones.emitir_sin_commit(
            session=session,
            tipo=TipoNotificacion.CAMBIO_PARTE,
            asunto=f"EJECUCIÓN RN-10: Consumo de reserva {reserva.codigo} en {reserva.maquina}",
            destinatarios=[
                "encargados@planta.farmacia.com",
                "supervisores@planta.farmacia.com",
            ],
            cuerpo=(
                f"{ejecutor} ejecutó el mantenimiento preventivo {reserva.codigo}, "
                f"descontando {reserva.cantidad} {repuesto.unidad} de {repuesto.nombre} "
                f"({repuesto.codigo}). Stock físico restante: {repuesto.disponible}, "
                f"disponible libre: {disponible_libre_post}."
            ),
            repuesto_id=repuesto.id,
            reserva_id=reserva.id,
        )

        alerta_umbral_emitida = False
        if disponible_libre_post <= repuesto.minimo:
            alerta_umbral_emitida = True
            self.notificaciones.emitir_sin_commit(
                session=session,
                tipo=TipoNotificacion.ALERTA_UMBRAL,
                asunto=f"ALERTA RN-02: Stock mínimo alcanzado para {repuesto.nombre}",
                destinatarios=[
                    "encargados@planta.farmacia.com",
                    "gerencia@planta.farmacia.com",
                    "compras@planta.farmacia.com",
                ],
                cuerpo=(
                    f"Tras ejecutar {reserva.codigo}, el repuesto {repuesto.codigo} quedó con "
                    f"{disponible_libre_post} {repuesto.unidad} disponibles libres "
                    f"(umbral mínimo: {repuesto.minimo})."
                ),
                repuesto_id=repuesto.id,
                reserva_id=reserva.id,
            )

        return (
            reserva,
            repuesto,
            movimiento,
            stock_anterior,
            disponible_libre_post,
            alerta_umbral_emitida,
        )

    def ejecutar_preventivo(
        self,
        session: Session,
        reserva_id: int,
        datos: ReservaEjecutarRequest,
        usuario: Usuario,
    ) -> ReservaEjecutarRead:
        try:
            (
                reserva,
                repuesto,
                movimiento,
                stock_anterior,
                disponible_libre_post,
                alerta_umbral_emitida,
            ) = self.ejecutar_sin_commit(session, reserva_id, datos, usuario)

            session.commit()
            session.refresh(reserva)
            session.refresh(repuesto)
            session.refresh(movimiento)

            return ReservaEjecutarRead(
                reserva=self.convertir_a_read(reserva, repuesto),
                movimiento_id=movimiento.id or 0,
                stock_anterior=stock_anterior,
                stock_actual=repuesto.disponible,
                stock_disponible_libre=disponible_libre_post,
                alerta_umbral_emitida=alerta_umbral_emitida,
            )
        except Exception:
            session.rollback()
            raise


RESERVAS_SEMILLA = [
    {
        "codigo": "RES-2026-001",
        "repuesto_codigo": "SKU-6204-2R",
        "tarea_codigo": None,
        "cantidad": 4,
        "maquina": "Envasadora Rotativa #03",
        "fecha_programada": "30/10/2026",
        "motivo": "Mantenimiento preventivo semestral de cabezal rotativo",
        "solicitante": "Marta Encargada (ENCARGADO)",
        "estado": EstadoReserva.ACTIVA.value,
    },
    {
        "codigo": "RES-2026-002",
        "repuesto_codigo": "SKU-VLV-420",
        "tarea_codigo": "TAR-2026-082",
        "cantidad": 2,
        "maquina": "Prensa Hidráulica H-12",
        "fecha_programada": "02/11/2026",
        "motivo": "Revisión programada de circuito neumático",
        "solicitante": "Marta Encargada (ENCARGADO)",
        "estado": EstadoReserva.ACTIVA.value,
    },
    {
        "codigo": "RES-2026-003",
        "repuesto_codigo": "SKU-FLT-880",
        "tarea_codigo": None,
        "cantidad": 3,
        "maquina": "Compresor Central C-01",
        "fecha_programada": "25/10/2026",
        "motivo": "Sustitución periódica de filtros de aspiración",
        "solicitante": "Carlos Mantenimiento (MANTENIMIENTO)",
        "estado": EstadoReserva.CONSUMIDA.value,
    },
]


def seed_reservas_si_no_existen(session: Session) -> None:
    existente = session.exec(select(ReservaRepuesto)).first()
    if existente is not None:
        return

    for item in RESERVAS_SEMILLA:
        repuesto = session.exec(
            select(Repuesto).where(Repuesto.codigo == item["repuesto_codigo"])
        ).first()
        if repuesto is None or repuesto.id is None:
            continue

        tarea_id = None
        if item.get("tarea_codigo"):
            tarea = session.exec(
                select(Tarea).where(Tarea.codigo == item["tarea_codigo"])
            ).first()
            if tarea is not None:
                tarea_id = tarea.id

        reserva = ReservaRepuesto(
            codigo=item["codigo"],
            repuesto_id=repuesto.id,
            tarea_id=tarea_id,
            cantidad=item["cantidad"],
            maquina=item["maquina"],
            fecha_programada=item["fecha_programada"],
            motivo=item["motivo"],
            solicitante=item["solicitante"],
            estado=item["estado"],
        )
        session.add(reserva)

    session.commit()
