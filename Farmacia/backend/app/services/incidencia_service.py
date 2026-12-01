from uuid import uuid4

from app.models.incidencia import (
    EstadoIncidencia,
    Incidencia,
    IncidenciaDetalleRead,
    PrioridadIncidencia,
    Turno,
)
from app.models.notificacion import TipoNotificacion
from app.models.usuario import RolUsuario
from app.repositories.incidencia_repository import IncidenciaRepository
from app.services.notificacion_service import NotificacionService


TRANSICIONES_PERMITIDAS = {
    EstadoIncidencia.REPORTADA: {
        EstadoIncidencia.EN_TRIAGE,
    },
    EstadoIncidencia.EN_TRIAGE: {
        EstadoIncidencia.EN_REPARACION,
        EstadoIncidencia.RECHAZADA,
    },
    EstadoIncidencia.EN_REPARACION: {
        EstadoIncidencia.RESUELTA,
    },
    EstadoIncidencia.RESUELTA: {
        EstadoIncidencia.CERRADA,
    },
    EstadoIncidencia.CERRADA: set(),
    EstadoIncidencia.RECHAZADA: set(),
}

ROLES_POR_TRANSICION = {
    (EstadoIncidencia.REPORTADA, EstadoIncidencia.EN_TRIAGE): {RolUsuario.ENCARGADO},
    (EstadoIncidencia.EN_TRIAGE, EstadoIncidencia.EN_REPARACION): {RolUsuario.MANTENIMIENTO},
    (EstadoIncidencia.EN_TRIAGE, EstadoIncidencia.RECHAZADA): {RolUsuario.ENCARGADO},
    (EstadoIncidencia.EN_REPARACION, EstadoIncidencia.RESUELTA): {RolUsuario.MANTENIMIENTO},
    (EstadoIncidencia.RESUELTA, EstadoIncidencia.CERRADA): {RolUsuario.ENCARGADO},
}


class IncidenciaService:

    def __init__(self, repository: IncidenciaRepository):
        self.repository = repository
        self.notificaciones = NotificacionService()

    def listar(
        self,
        estado: EstadoIncidencia | None = None,
        maquina_id: int | None = None,
        turno: Turno | None = None,
        usuario_id: int | None = None,
    ) -> list[Incidencia]:
        return self.repository.listar(
            estado=estado,
            maquina_id=maquina_id,
            turno=turno,
            usuario_id=usuario_id,
        )

    def listar_detalladas(
        self,
        estado: EstadoIncidencia | None = None,
        maquina_id: int | None = None,
    ) -> list[IncidenciaDetalleRead]:
        filas = self.repository.listar_con_detalle(
            estado=estado,
            maquina_id=maquina_id,
        )
        resultado: list[IncidenciaDetalleRead] = []
        for inc, maq, usu, fotos_count in filas:
            resultado.append(
                IncidenciaDetalleRead(
                    id=inc.id or 0,
                    codigo=inc.codigo,
                    maquina_id=inc.maquina_id,
                    codigo_maquina=maq.codigo if maq else "N/A",
                    maquina=maq.nombre if maq else "Máquina no encontrada",
                    usuario_reportante_id=inc.usuario_reportante_id,
                    tecnico=usu.nombre if usu else "Sin asignar",
                    descripcion=inc.descripcion,
                    turno=inc.turno,
                    prioridad=inc.prioridad,
                    estado=inc.estado,
                    fecha_reporte=inc.fecha_reporte,
                    adjuntos=fotos_count,
                )
            )
        return resultado

    def obtener_por_id(self, incidencia_id: int) -> Incidencia:
        incidencia = self.repository.obtener_por_id(incidencia_id)
        if incidencia is None:
            raise ValueError("La incidencia no existe")
        return incidencia

    def reportar(
        self,
        maquina_codigo: str,
        usuario_id: int,
        descripcion: str,
        turno: Turno,
        prioridad: PrioridadIncidencia = PrioridadIncidencia.MEDIA,
    ) -> Incidencia:
        maquina = self.repository.obtener_maquina(maquina_codigo)
        if maquina is None:
            raise ValueError(f"No existe una máquina con código {maquina_codigo}")

        usuario = self.repository.obtener_usuario(usuario_id)
        if usuario is None:
            raise ValueError("El usuario no existe")

        if not usuario.activo:
            raise ValueError("El usuario está desactivado")

        if usuario.rol != RolUsuario.OPERARIO:
            raise PermissionError("Solo los operarios pueden reportar incidencias")

        descripcion = descripcion.strip()
        if not descripcion:
            raise ValueError("La descripción de la incidencia es obligatoria")

        incidencia = Incidencia(
            codigo=f"TMP-{uuid4().hex}",
            maquina_id=maquina.id,
            usuario_reportante_id=usuario.id,
            descripcion=descripcion,
            turno=turno,
            prioridad=prioridad,
            estado=EstadoIncidencia.REPORTADA,
        )

        session = self.repository.session
        try:
            session.add(incidencia)
            session.flush()
            incidencia.codigo = f"INC-{incidencia.id:04d}"
            session.add(incidencia)

            self.notificaciones.emitir_sin_commit(
                session=session,
                tipo=TipoNotificacion.INCIDENTE,
                asunto=f"INCIDENTE RN-09: {incidencia.codigo} en {maquina.nombre}",
                destinatarios=[
                    "mantenimiento@planta.farmacia.com",
                    "encargados@planta.farmacia.com",
                ],
                cuerpo=(
                    f"Incidencia {incidencia.codigo} reportada por {usuario.nombre} "
                    f"(Turno {turno.value}, Prioridad {prioridad.value}): {descripcion}"
                ),
                incidencia_id=incidencia.id,
            )

            session.commit()
            session.refresh(incidencia)
            return incidencia
        except Exception:
            session.rollback()
            raise

    def cambiar_estado(
        self,
        incidencia_id: int,
        nuevo_estado: EstadoIncidencia,
        rol_usuario: RolUsuario | None = None,
    ) -> Incidencia:
        incidencia = self.repository.obtener_por_id(incidencia_id)
        if incidencia is None:
            raise ValueError("La incidencia no existe")

        estado_actual = incidencia.estado
        estados_permitidos = TRANSICIONES_PERMITIDAS.get(estado_actual, set())

        if nuevo_estado not in estados_permitidos:
            raise ValueError(
                f"No se permite cambiar de {estado_actual.value} a {nuevo_estado.value}"
            )

        if rol_usuario is not None:
            roles_habilitados = ROLES_POR_TRANSICION.get(
                (estado_actual, nuevo_estado),
                set(),
            )
            if rol_usuario not in roles_habilitados:
                raise PermissionError(
                    f"El rol {rol_usuario.value} no tiene permiso para pasar de "
                    f"{estado_actual.value} a {nuevo_estado.value}"
                )

        session = self.repository.session
        try:
            incidencia.estado = nuevo_estado
            session.add(incidencia)

            if nuevo_estado in (EstadoIncidencia.RESUELTA, EstadoIncidencia.CERRADA):
                self.notificaciones.emitir_sin_commit(
                    session=session,
                    tipo=TipoNotificacion.INFORME_RESOLUCION,
                    asunto=f"RESOLUCIÓN RN-09: Incidencia {incidencia.codigo} marcada como {nuevo_estado.value}",
                    destinatarios=[
                        "encargados@planta.farmacia.com",
                        "gerencia@planta.farmacia.com",
                    ],
                    cuerpo=(
                        f"La incidencia {incidencia.codigo} pasó a estado {nuevo_estado.value}. "
                        f"Detalle: {incidencia.descripcion}"
                    ),
                    incidencia_id=incidencia.id,
                )

            session.commit()
            session.refresh(incidencia)
            return incidencia
        except Exception:
            session.rollback()
            raise
