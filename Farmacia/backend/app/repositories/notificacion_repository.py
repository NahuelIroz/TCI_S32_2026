from sqlmodel import Session, select

from app.models.notificacion import Notificacion


class NotificacionRepository:

    def listar(
        self,
        session: Session,
        tipo: str | None = None,
        solo_no_leidas: bool = False,
    ) -> list[Notificacion]:
        statement = select(Notificacion)
        if tipo:
            statement = statement.where(Notificacion.tipo == tipo)
        if solo_no_leidas:
            statement = statement.where(Notificacion.leido == False)
        statement = statement.order_by(Notificacion.fecha.desc(), Notificacion.id.desc())
        return list(session.exec(statement).all())

    def obtener_por_id(
        self,
        session: Session,
        notificacion_id: int,
    ) -> Notificacion | None:
        return session.get(Notificacion, notificacion_id)

    def crear_sin_commit(
        self,
        session: Session,
        notificacion: Notificacion,
    ) -> Notificacion:
        session.add(notificacion)
        session.flush()
        notificacion.codigo = f"NOT-{notificacion.id:05d}"
        session.add(notificacion)
        session.flush()
        return notificacion
