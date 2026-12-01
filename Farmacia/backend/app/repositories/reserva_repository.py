from sqlalchemy import func
from sqlmodel import Session, select

from app.models.repuesto import Repuesto
from app.models.reserva import EstadoReserva, ReservaRepuesto


class ReservaRepository:

    def listar(
        self,
        session: Session,
        estado: EstadoReserva | None = None,
        repuesto_id: int | None = None,
    ) -> list[tuple[ReservaRepuesto, Repuesto | None]]:
        statement = (
            select(ReservaRepuesto, Repuesto)
            .join(Repuesto, ReservaRepuesto.repuesto_id == Repuesto.id, isouter=True)
        )
        if estado is not None:
            statement = statement.where(ReservaRepuesto.estado == estado.value)
        if repuesto_id is not None:
            statement = statement.where(ReservaRepuesto.repuesto_id == repuesto_id)
        statement = statement.order_by(ReservaRepuesto.id.desc())
        return list(session.exec(statement).all())

    def obtener_para_actualizar(
        self,
        session: Session,
        reserva_id: int,
    ) -> ReservaRepuesto | None:
        statement = (
            select(ReservaRepuesto)
            .where(ReservaRepuesto.id == reserva_id)
            .with_for_update()
        )
        return session.exec(statement).first()

    def obtener_repuesto_para_actualizar(
        self,
        session: Session,
        repuesto_id: int,
    ) -> Repuesto | None:
        statement = (
            select(Repuesto)
            .where(Repuesto.id == repuesto_id)
            .with_for_update()
        )
        return session.exec(statement).first()

    def sumar_reservado_activo(
        self,
        session: Session,
        repuesto_id: int,
    ) -> int:
        total = session.exec(
            select(func.coalesce(func.sum(ReservaRepuesto.cantidad), 0)).where(
                ReservaRepuesto.repuesto_id == repuesto_id,
                ReservaRepuesto.estado == EstadoReserva.ACTIVA.value,
            )
        ).one()
        return int(total)

    def mapa_reservado_activo(self, session: Session) -> dict[int, int]:
        filas = session.exec(
            select(
                ReservaRepuesto.repuesto_id,
                func.coalesce(func.sum(ReservaRepuesto.cantidad), 0),
            )
            .where(ReservaRepuesto.estado == EstadoReserva.ACTIVA.value)
            .group_by(ReservaRepuesto.repuesto_id)
        ).all()
        return {int(rep_id): int(total) for rep_id, total in filas}
