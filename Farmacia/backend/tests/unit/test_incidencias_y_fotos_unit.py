import asyncio
from datetime import datetime, timezone
from io import BytesIO
from unittest.mock import AsyncMock, MagicMock, patch

from PIL import Image
import pytest

from app.models.foto_incidencia import FotoIncidencia
from app.models.incidencia import (
    EstadoIncidencia,
    Incidencia,
    PrioridadIncidencia,
    Turno,
)
from app.models.maquina import Maquina
from app.models.notificacion import TipoNotificacion
from app.models.usuario import RolUsuario, Usuario
from app.services import foto_incidencia_service
from app.services.foto_incidencia_service import FotoIncidenciaService
from app.services.incidencia_service import IncidenciaService


def _usuario(rol: RolUsuario, uid: int = 1, activo: bool = True) -> Usuario:
    return Usuario(
        id=uid,
        username=f"u_{uid}",
        nombre=f"Persona {uid}",
        rol=rol,
        password_hash="x",
        activo=activo,
    )


def _maquina(mid: int = 1) -> Maquina:
    return Maquina(
        id=mid,
        codigo="MAQ-01",
        nombre="Blistera 01",
        tipo="Blistera",
        sector="Envasado",
        estado="Operativa",
    )


def _incidencia(estado: EstadoIncidencia = EstadoIncidencia.REPORTADA, iid: int = 10) -> Incidencia:
    return Incidencia(
        id=iid,
        codigo=f"INC-{iid:04d}",
        maquina_id=1,
        usuario_reportante_id=1,
        descripcion="Falla sensor",
        turno=Turno.MANANA,
        prioridad=PrioridadIncidencia.ALTA,
        estado=estado,
        fecha_reporte=datetime.now(timezone.utc),
    )


def _bytes_imagen(fmt: str = "PNG") -> bytes:
    buf = BytesIO()
    Image.new("RGB", (4, 4), color="red").save(buf, format=fmt)
    return buf.getvalue()


def _upload(data: bytes):
    archivo = MagicMock()
    archivo.read = AsyncMock(return_value=data)
    return archivo


def test_incidencia_listar_delega_filtros_al_repositorio():
    repo = MagicMock()
    repo.listar.return_value = [_incidencia()]
    svc = IncidenciaService(repo)
    res = svc.listar(estado=EstadoIncidencia.REPORTADA, maquina_id=1, turno=Turno.MANANA, usuario_id=2)
    assert len(res) == 1
    repo.listar.assert_called_once_with(
        estado=EstadoIncidencia.REPORTADA,
        maquina_id=1,
        turno=Turno.MANANA,
        usuario_id=2,
    )


def test_incidencia_listar_detalladas_completo():
    repo = MagicMock()
    repo.listar_con_detalle.return_value = [(_incidencia(), _maquina(), _usuario(RolUsuario.OPERARIO), 3)]
    svc = IncidenciaService(repo)
    res = svc.listar_detalladas()
    assert res[0].codigo_maquina == "MAQ-01"
    assert res[0].maquina == "Blistera 01"
    assert res[0].tecnico == "Persona 1"
    assert res[0].adjuntos == 3


def test_incidencia_listar_detalladas_sin_maquina_ni_usuario():
    repo = MagicMock()
    repo.listar_con_detalle.return_value = [(_incidencia(), None, None, 0)]
    svc = IncidenciaService(repo)
    res = svc.listar_detalladas()
    assert res[0].codigo_maquina == "N/A"
    assert res[0].maquina == "Máquina no encontrada"
    assert res[0].tecnico == "Sin asignar"


def test_incidencia_obtener_por_id_existente():
    repo = MagicMock()
    repo.obtener_por_id.return_value = _incidencia(iid=7)
    svc = IncidenciaService(repo)
    assert svc.obtener_por_id(7).id == 7


def test_incidencia_obtener_por_id_inexistente_lanza_value_error():
    repo = MagicMock()
    repo.obtener_por_id.return_value = None
    svc = IncidenciaService(repo)
    with pytest.raises(ValueError):
        svc.obtener_por_id(999)


def test_incidencia_reportar_maquina_inexistente():
    repo = MagicMock()
    repo.obtener_maquina.return_value = None
    svc = IncidenciaService(repo)
    with pytest.raises(ValueError, match="máquina"):
        svc.reportar("NO-EXISTE", 1, "Falla", Turno.MANANA)


def test_incidencia_reportar_usuario_inexistente():
    repo = MagicMock()
    repo.obtener_maquina.return_value = _maquina()
    repo.obtener_usuario.return_value = None
    svc = IncidenciaService(repo)
    with pytest.raises(ValueError, match="usuario"):
        svc.reportar("MAQ-01", 99, "Falla", Turno.MANANA)


def test_incidencia_reportar_usuario_inactivo():
    repo = MagicMock()
    repo.obtener_maquina.return_value = _maquina()
    repo.obtener_usuario.return_value = _usuario(RolUsuario.OPERARIO, activo=False)
    svc = IncidenciaService(repo)
    with pytest.raises(ValueError, match="desactivado"):
        svc.reportar("MAQ-01", 1, "Falla", Turno.MANANA)


def test_incidencia_reportar_rol_no_operario_lanza_permission_error():
    repo = MagicMock()
    repo.obtener_maquina.return_value = _maquina()
    repo.obtener_usuario.return_value = _usuario(RolUsuario.GERENCIA)
    svc = IncidenciaService(repo)
    with pytest.raises(PermissionError):
        svc.reportar("MAQ-01", 1, "Falla", Turno.MANANA)


def test_incidencia_reportar_descripcion_vacia():
    repo = MagicMock()
    repo.obtener_maquina.return_value = _maquina()
    repo.obtener_usuario.return_value = _usuario(RolUsuario.OPERARIO)
    svc = IncidenciaService(repo)
    with pytest.raises(ValueError, match="descripción"):
        svc.reportar("MAQ-01", 1, "   ", Turno.MANANA)


def test_incidencia_reportar_exitoso_emite_notificacion_y_hace_commit():
    repo = MagicMock()
    repo.obtener_maquina.return_value = _maquina()
    repo.obtener_usuario.return_value = _usuario(RolUsuario.OPERARIO)
    session = MagicMock()

    def _add(obj):
        if isinstance(obj, Incidencia) and obj.id is None:
            obj.id = 12

    session.add.side_effect = _add
    repo.session = session
    svc = IncidenciaService(repo)
    svc.notificaciones = MagicMock()

    inc = svc.reportar("MAQ-01", 1, "  Ruido en motor  ", Turno.TARDE, PrioridadIncidencia.CRITICA)
    assert inc.codigo == "INC-0012"
    assert inc.descripcion == "Ruido en motor"
    assert inc.estado == EstadoIncidencia.REPORTADA
    svc.notificaciones.emitir_sin_commit.assert_called_once()
    assert svc.notificaciones.emitir_sin_commit.call_args.kwargs["tipo"] == TipoNotificacion.INCIDENTE
    session.commit.assert_called_once()


def test_incidencia_reportar_error_en_notificacion_hace_rollback():
    repo = MagicMock()
    repo.obtener_maquina.return_value = _maquina()
    repo.obtener_usuario.return_value = _usuario(RolUsuario.OPERARIO)
    session = MagicMock()
    session.add.side_effect = lambda obj: setattr(obj, "id", 1) if getattr(obj, "id", None) is None else None
    repo.session = session
    svc = IncidenciaService(repo)
    svc.notificaciones = MagicMock()
    svc.notificaciones.emitir_sin_commit.side_effect = RuntimeError("error")

    with pytest.raises(RuntimeError):
        svc.reportar("MAQ-01", 1, "Falla", Turno.NOCHE)
    session.rollback.assert_called_once()


def test_incidencia_cambiar_estado_inexistente():
    repo = MagicMock()
    repo.obtener_por_id.return_value = None
    svc = IncidenciaService(repo)
    with pytest.raises(ValueError):
        svc.cambiar_estado(999, EstadoIncidencia.EN_TRIAGE, RolUsuario.ENCARGADO)


@pytest.mark.parametrize(
    "origen,destino",
    [
        (EstadoIncidencia.REPORTADA, EstadoIncidencia.RESUELTA),
        (EstadoIncidencia.REPORTADA, EstadoIncidencia.CERRADA),
        (EstadoIncidencia.CERRADA, EstadoIncidencia.REPORTADA),
        (EstadoIncidencia.RECHAZADA, EstadoIncidencia.EN_TRIAGE),
    ],
)
def test_incidencia_transicion_invalida_lanza_value_error(origen, destino):
    repo = MagicMock()
    repo.obtener_por_id.return_value = _incidencia(estado=origen)
    svc = IncidenciaService(repo)
    with pytest.raises(ValueError):
        svc.cambiar_estado(10, destino, RolUsuario.ENCARGADO)


def test_incidencia_transicion_con_rol_indebido_lanza_permission_error():
    repo = MagicMock()
    repo.obtener_por_id.return_value = _incidencia(estado=EstadoIncidencia.REPORTADA)
    svc = IncidenciaService(repo)
    with pytest.raises(PermissionError):
        svc.cambiar_estado(10, EstadoIncidencia.EN_TRIAGE, RolUsuario.MANTENIMIENTO)


def test_incidencia_transicion_a_resuelta_emite_informe_resolucion():
    repo = MagicMock()
    repo.obtener_por_id.return_value = _incidencia(estado=EstadoIncidencia.EN_REPARACION)
    repo.session = MagicMock()
    svc = IncidenciaService(repo)
    svc.notificaciones = MagicMock()

    inc = svc.cambiar_estado(10, EstadoIncidencia.RESUELTA, RolUsuario.MANTENIMIENTO)
    assert inc.estado == EstadoIncidencia.RESUELTA
    svc.notificaciones.emitir_sin_commit.assert_called_once()
    assert svc.notificaciones.emitir_sin_commit.call_args.kwargs["tipo"] == TipoNotificacion.INFORME_RESOLUCION


def test_incidencia_transicion_a_triage_no_emite_informe_resolucion():
    repo = MagicMock()
    repo.obtener_por_id.return_value = _incidencia(estado=EstadoIncidencia.REPORTADA)
    repo.session = MagicMock()
    svc = IncidenciaService(repo)
    svc.notificaciones = MagicMock()

    inc = svc.cambiar_estado(10, EstadoIncidencia.EN_TRIAGE, RolUsuario.ENCARGADO)
    assert inc.estado == EstadoIncidencia.EN_TRIAGE
    svc.notificaciones.emitir_sin_commit.assert_not_called()


def test_fotos_listar_incidencia_inexistente_lanza_value_error():
    session = MagicMock()
    session.get.return_value = None
    svc = FotoIncidenciaService(session)
    with pytest.raises(ValueError):
        svc.listar(55)


def test_fotos_subir_sin_archivos_lanza_value_error():
    session = MagicMock()
    session.get.return_value = _incidencia()
    session.exec.return_value.all.return_value = []
    svc = FotoIncidenciaService(session)
    with pytest.raises(ValueError):
        asyncio.run(svc.subir(10, []))


def test_fotos_subir_excede_maximo_cinco_lanza_value_error():
    session = MagicMock()
    session.get.return_value = _incidencia()
    session.exec.return_value.all.return_value = [MagicMock() for _ in range(4)]
    svc = FotoIncidenciaService(session)
    with pytest.raises(ValueError):
        asyncio.run(svc.subir(10, [_upload(_bytes_imagen()), _upload(_bytes_imagen())]))


def test_fotos_subir_archivo_vacio_o_muy_grande_lanza_value_error():
    session = MagicMock()
    session.get.return_value = _incidencia()
    session.exec.return_value.all.return_value = []
    svc = FotoIncidenciaService(session)
    with pytest.raises(ValueError):
        asyncio.run(svc.subir(10, [_upload(b"")]))
    with pytest.raises(ValueError):
        asyncio.run(svc.subir(10, [_upload(b"a" * (foto_incidencia_service.MAX_BYTES + 1))]))


def test_fotos_subir_archivo_no_imagen_lanza_value_error():
    session = MagicMock()
    session.get.return_value = _incidencia()
    session.exec.return_value.all.return_value = []
    svc = FotoIncidenciaService(session)
    with pytest.raises(ValueError, match="imagen válida"):
        asyncio.run(svc.subir(10, [_upload(b"texto plano no es imagen")]))


def test_fotos_subir_formato_bmp_no_admitido_lanza_value_error():
    session = MagicMock()
    session.get.return_value = _incidencia()
    session.exec.return_value.all.return_value = []
    svc = FotoIncidenciaService(session)
    with pytest.raises(ValueError, match="JPG, PNG y WebP"):
        asyncio.run(svc.subir(10, [_upload(_bytes_imagen("BMP"))]))


def test_fotos_subir_png_valido_y_rollback_limpia_archivo(tmp_path):
    session = MagicMock()
    session.get.return_value = _incidencia()
    session.exec.return_value.all.return_value = []
    svc = FotoIncidenciaService(session)

    with patch.object(foto_incidencia_service, "CARPETA", tmp_path):
        asyncio.run(svc.subir(10, [_upload(_bytes_imagen("PNG"))]))
        assert len(list(tmp_path.iterdir())) == 1
        session.commit.assert_called_once()

    tmp_err = tmp_path / "err"
    session_err = MagicMock()
    session_err.get.return_value = _incidencia()
    session_err.exec.return_value.all.return_value = []
    session_err.commit.side_effect = RuntimeError("fallo db")
    svc_err = FotoIncidenciaService(session_err)

    with patch.object(foto_incidencia_service, "CARPETA", tmp_err):
        with pytest.raises(RuntimeError):
            asyncio.run(svc_err.subir(10, [_upload(_bytes_imagen("PNG"))]))
        assert list(tmp_err.iterdir()) == []
        session_err.rollback.assert_called_once()
