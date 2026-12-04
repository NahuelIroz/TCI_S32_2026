from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.database import get_session
from app.dependencies import requerir_roles
from app.models.notificacion import NotificacionRead, TipoNotificacion
from app.models.usuario import RolUsuario, Usuario
from app.services.notificacion_service import NotificacionService


router = APIRouter(
    prefix="/api/v1/notificaciones",
    tags=["Notificaciones"],
)

service = NotificacionService()


@router.get("", response_model=list[NotificacionRead])
def listar_notificaciones(
    tipo: TipoNotificacion | None = None,
    solo_no_leidas: bool = False,
    session: Session = Depends(get_session),
):
    return service.listar(session, tipo=tipo, solo_no_leidas=solo_no_leidas)


@router.patch("/{notificacion_id}/leer", response_model=NotificacionRead)
def marcar_notificacion_leida(
    notificacion_id: int,
    session: Session = Depends(get_session),
    usuario: Usuario = Depends(
        requerir_roles(RolUsuario.OPERARIO, RolUsuario.MANTENIMIENTO, RolUsuario.ENCARGADO)
    ),
):
    return service.marcar_como_leida(session, notificacion_id)
