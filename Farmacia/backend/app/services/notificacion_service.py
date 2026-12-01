import json
from uuid import uuid4

from fastapi import HTTPException
from sqlmodel import Session

from app.models.notificacion import Notificacion, NotificacionRead, TipoNotificacion
from app.repositories.notificacion_repository import NotificacionRepository


class NotificacionService:

    def __init__(self):
        self.repository = NotificacionRepository()

    def convertir_a_read(self, notificacion: Notificacion) -> NotificacionRead:
        return NotificacionRead(
            id=notificacion.id or 0,
            codigo=notificacion.codigo,
            tipo=TipoNotificacion(notificacion.tipo),
            asunto=notificacion.asunto,
            destinatarios=notificacion.destinatarios,
            cuerpo=notificacion.cuerpo,
            leido=notificacion.leido,
            repuesto_id=notificacion.repuesto_id,
            incidencia_id=notificacion.incidencia_id,
            pedido_compra_id=notificacion.pedido_compra_id,
            reserva_id=notificacion.reserva_id,
            fecha=notificacion.fecha,
        )

    def emitir_sin_commit(
        self,
        session: Session,
        tipo: TipoNotificacion,
        asunto: str,
        destinatarios: list[str],
        cuerpo: str,
        repuesto_id: int | None = None,
        incidencia_id: int | None = None,
        pedido_compra_id: int | None = None,
        reserva_id: int | None = None,
    ) -> Notificacion:
        notificacion = Notificacion(
            codigo=f"TMP-{uuid4().hex[:12]}",
            tipo=tipo.value,
            asunto=asunto.strip(),
            destinatarios_json=json.dumps(destinatarios, ensure_ascii=False),
            cuerpo=cuerpo.strip(),
            leido=False,
            repuesto_id=repuesto_id,
            incidencia_id=incidencia_id,
            pedido_compra_id=pedido_compra_id,
            reserva_id=reserva_id,
        )
        return self.repository.crear_sin_commit(session, notificacion)

    def listar(
        self,
        session: Session,
        tipo: TipoNotificacion | None = None,
        solo_no_leidas: bool = False,
    ) -> list[NotificacionRead]:
        filas = self.repository.listar(
            session,
            tipo=tipo.value if tipo else None,
            solo_no_leidas=solo_no_leidas,
        )
        return [self.convertir_a_read(n) for n in filas]

    def marcar_como_leida(
        self,
        session: Session,
        notificacion_id: int,
    ) -> NotificacionRead:
        notificacion = self.repository.obtener_por_id(session, notificacion_id)
        if notificacion is None:
            raise HTTPException(status_code=404, detail="Notificación no encontrada")

        notificacion.leido = True
        try:
            session.add(notificacion)
            session.commit()
            session.refresh(notificacion)
        except Exception:
            session.rollback()
            raise

        return self.convertir_a_read(notificacion)
