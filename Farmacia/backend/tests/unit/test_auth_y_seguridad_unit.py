from datetime import datetime, timedelta, timezone
import os
from unittest.mock import MagicMock, patch

import jwt
import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from app.dependencies import get_current_user, requerir_roles
from app.models.usuario import RolUsuario, Usuario
from app.services import auth_service

SECRETO_A = "clave-unitaria-principal-con-mas-de-32-caracteres-2026"
SECRETO_B = "clave-unitaria-anterior-con-mas-de-32-caracteres-2026"


def _usuario(rol: RolUsuario = RolUsuario.ENCARGADO, uid: int = 1, activo: bool = True) -> Usuario:
    return Usuario(
        id=uid,
        username=f"user_{uid}",
        nombre=f"Usuario {uid}",
        rol=rol,
        password_hash="hash",
        activo=activo,
    )


def test_auth_secreto_vacio_lanza_runtime_error():
    with patch.dict(os.environ, {"JWT_SECRET": ""}, clear=False):
        with pytest.raises(RuntimeError):
            auth_service._obtener_secreto_jwt()


def test_auth_secreto_corto_lanza_runtime_error():
    with patch.dict(os.environ, {"JWT_SECRET": "corto-123"}, clear=False):
        with pytest.raises(RuntimeError):
            auth_service._obtener_secreto_jwt()


def test_auth_secreto_solo_espacios_lanza_runtime_error():
    with patch.dict(os.environ, {"JWT_SECRET": " " * 40}, clear=False):
        with pytest.raises(RuntimeError):
            auth_service._obtener_secreto_jwt()


def test_auth_secreto_valido_retorna_limpio():
    with patch.dict(os.environ, {"JWT_SECRET": f"  {SECRETO_A}  "}, clear=False):
        assert auth_service._obtener_secreto_jwt() == SECRETO_A


def test_auth_secretos_verificacion_sin_anterior():
    with patch.dict(os.environ, {"JWT_SECRET": SECRETO_A, "JWT_SECRET_PREVIOUS": ""}, clear=False):
        assert auth_service._obtener_secretos_verificacion() == [SECRETO_A]


def test_auth_secretos_verificacion_ignora_anterior_corto():
    with patch.dict(os.environ, {"JWT_SECRET": SECRETO_A, "JWT_SECRET_PREVIOUS": "corto"}, clear=False):
        assert auth_service._obtener_secretos_verificacion() == [SECRETO_A]


def test_auth_secretos_verificacion_ignora_anterior_duplicado():
    with patch.dict(os.environ, {"JWT_SECRET": SECRETO_A, "JWT_SECRET_PREVIOUS": SECRETO_A}, clear=False):
        assert auth_service._obtener_secretos_verificacion() == [SECRETO_A]


def test_auth_secretos_verificacion_con_rotacion():
    with patch.dict(os.environ, {"JWT_SECRET": SECRETO_A, "JWT_SECRET_PREVIOUS": SECRETO_B}, clear=False):
        assert auth_service._obtener_secretos_verificacion() == [SECRETO_A, SECRETO_B]


def test_auth_hash_y_verificacion_password_correcta():
    hashed = auth_service.hashear_password("MiClaveSegura123")
    assert hashed != "MiClaveSegura123"
    assert auth_service.verificar_password("MiClaveSegura123", hashed) is True


def test_auth_verificacion_password_incorrecta():
    hashed = auth_service.hashear_password("ClaveOriginal")
    assert auth_service.verificar_password("ClaveErronea", hashed) is False


def test_auth_hash_usa_salt_unico():
    h1 = auth_service.hashear_password("misma-clave")
    h2 = auth_service.hashear_password("misma-clave")
    assert h1 != h2


def test_auth_crear_y_decodificar_token_preserva_claims():
    with patch.dict(os.environ, {"JWT_SECRET": SECRETO_A, "JWT_SECRET_PREVIOUS": ""}, clear=False):
        token = auth_service.crear_token({"sub": "7", "username": "ana", "rol": "OPERARIO"})
        payload = auth_service.decodificar_token(token)
        assert payload["sub"] == "7"
        assert payload["username"] == "ana"
        assert payload["rol"] == "OPERARIO"
        assert "exp" in payload


def test_auth_decodificar_token_expirado_retorna_401():
    expirado = datetime.now(timezone.utc) - timedelta(minutes=5)
    token = jwt.encode({"sub": "1", "exp": expirado}, SECRETO_A, algorithm=auth_service.ALGORITHM)
    with patch.dict(os.environ, {"JWT_SECRET": SECRETO_A, "JWT_SECRET_PREVIOUS": ""}, clear=False):
        with pytest.raises(HTTPException) as ctx:
            auth_service.decodificar_token(token)
        assert ctx.value.status_code == 401


def test_auth_decodificar_token_firma_invalida_retorna_401():
    token = jwt.encode({"sub": "1"}, "otra-clave-totalmente-diferente-32chars", algorithm="HS256")
    with patch.dict(os.environ, {"JWT_SECRET": SECRETO_A, "JWT_SECRET_PREVIOUS": ""}, clear=False):
        with pytest.raises(HTTPException) as ctx:
            auth_service.decodificar_token(token)
        assert ctx.value.status_code == 401


def test_auth_decodificar_token_malformado_retorna_401():
    with patch.dict(os.environ, {"JWT_SECRET": SECRETO_A, "JWT_SECRET_PREVIOUS": ""}, clear=False):
        with pytest.raises(HTTPException) as ctx:
            auth_service.decodificar_token("no.es.un.jwt")
        assert ctx.value.status_code == 401


def test_auth_rotacion_decodifica_token_firmado_con_clave_anterior():
    with patch.dict(os.environ, {"JWT_SECRET": SECRETO_B, "JWT_SECRET_PREVIOUS": ""}, clear=False):
        token_viejo = auth_service.crear_token({"sub": "15", "rol": "ENCARGADO"})
    with patch.dict(os.environ, {"JWT_SECRET": SECRETO_A, "JWT_SECRET_PREVIOUS": SECRETO_B}, clear=False):
        payload = auth_service.decodificar_token(token_viejo)
        assert payload["sub"] == "15"


def test_dependencies_get_current_user_sin_credenciales_401():
    with pytest.raises(HTTPException) as ctx:
        get_current_user(credenciales=None, session=MagicMock())
    assert ctx.value.status_code == 401


def test_dependencies_get_current_user_sin_sub_401():
    cred = HTTPAuthorizationCredentials(scheme="Bearer", credentials="tok")
    with patch("app.dependencies.decodificar_token", return_value={"rol": "OPERARIO"}):
        with pytest.raises(HTTPException) as ctx:
            get_current_user(credenciales=cred, session=MagicMock())
        assert ctx.value.status_code == 401


def test_dependencies_get_current_user_inexistente_401():
    cred = HTTPAuthorizationCredentials(scheme="Bearer", credentials="tok")
    session = MagicMock()
    session.get.return_value = None
    with patch("app.dependencies.decodificar_token", return_value={"sub": "99"}):
        with pytest.raises(HTTPException) as ctx:
            get_current_user(credenciales=cred, session=session)
        assert ctx.value.status_code == 401


def test_dependencies_get_current_user_inactivo_401():
    cred = HTTPAuthorizationCredentials(scheme="Bearer", credentials="tok")
    session = MagicMock()
    session.get.return_value = _usuario(activo=False)
    with patch("app.dependencies.decodificar_token", return_value={"sub": "1"}):
        with pytest.raises(HTTPException) as ctx:
            get_current_user(credenciales=cred, session=session)
        assert ctx.value.status_code == 401


def test_dependencies_get_current_user_valido():
    cred = HTTPAuthorizationCredentials(scheme="Bearer", credentials="tok")
    usuario_esperado = _usuario(rol=RolUsuario.MANTENIMIENTO, uid=3, activo=True)
    session = MagicMock()
    session.get.return_value = usuario_esperado
    with patch("app.dependencies.decodificar_token", return_value={"sub": "3"}):
        resultado = get_current_user(credenciales=cred, session=session)
        assert resultado.id == 3
        assert resultado.rol == RolUsuario.MANTENIMIENTO


def test_dependencies_requerir_roles_multiples_y_rechazo_gerencia():
    guard = requerir_roles(RolUsuario.MANTENIMIENTO, RolUsuario.ENCARGADO)
    assert guard(usuario=_usuario(RolUsuario.MANTENIMIENTO)).rol == RolUsuario.MANTENIMIENTO
    assert guard(usuario=_usuario(RolUsuario.ENCARGADO)).rol == RolUsuario.ENCARGADO
    with pytest.raises(HTTPException) as ctx:
        guard(usuario=_usuario(RolUsuario.GERENCIA))
    assert ctx.value.status_code == 403
