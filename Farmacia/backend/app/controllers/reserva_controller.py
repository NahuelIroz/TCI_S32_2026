from fastapi import APIRouter, Depends, status
from sqlmodel import Session

from app.database import get_session
from app.dependencies import requerir_roles
from app.models.reserva import (
    EstadoReserva,
    ReservaCreate,
    ReservaEjecutarRead,
    ReservaEjecutarRequest,
    ReservaLiberarRequest,
    ReservaRead,
)
from app.models.usuario import RolUsuario, Usuario
from app.services.reserva_service import ReservaService


router = APIRouter(
    prefix="/api/v1/reservas",
    tags=["Reservas de Repuestos"],
)

service = ReservaService()


@router.get("", response_model=list[ReservaRead])
def listar_reservas(
    estado: EstadoReserva | None = None,
    repuesto_id: int | None = None,
    session: Session = Depends(get_session),
):
    return service.listar(session, estado=estado, repuesto_id=repuesto_id)


@router.post(
    "",
    response_model=ReservaRead,
    status_code=status.HTTP_201_CREATED,
)
def crear_reserva(
    datos: ReservaCreate,
    session: Session = Depends(get_session),
    usuario: Usuario = Depends(
        requerir_roles(RolUsuario.ENCARGADO, RolUsuario.MANTENIMIENTO)
    ),
):
    return service.crear(session, datos, usuario=usuario)


@router.patch("/{reserva_id}/liberar", response_model=ReservaRead)
def liberar_reserva(
    reserva_id: int,
    datos: ReservaLiberarRequest,
    session: Session = Depends(get_session),
    usuario: Usuario = Depends(requerir_roles(RolUsuario.ENCARGADO)),
):
    return service.liberar(session, reserva_id, datos, usuario=usuario)


@router.post("/{reserva_id}/ejecutar", response_model=ReservaEjecutarRead)
def ejecutar_reserva(
    reserva_id: int,
    datos: ReservaEjecutarRequest | None = None,
    session: Session = Depends(get_session),
    usuario: Usuario = Depends(
        requerir_roles(RolUsuario.MANTENIMIENTO, RolUsuario.ENCARGADO)
    ),
):
    return service.ejecutar_preventivo(
        session,
        reserva_id,
        datos or ReservaEjecutarRequest(),
        usuario=usuario,
    )
