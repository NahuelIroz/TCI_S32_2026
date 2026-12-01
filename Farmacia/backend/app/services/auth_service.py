import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from dotenv import load_dotenv
from fastapi import HTTPException, status

load_dotenv()

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 8


def _obtener_secreto_jwt() -> str:
    secreto = os.getenv("JWT_SECRET", "").strip()
    if len(secreto) < 32:
        raise RuntimeError(
            "Configuración insegura: JWT_SECRET debe definirse en variables de entorno con al menos 32 caracteres."
        )
    return secreto


def _obtener_secretos_verificacion() -> list[str]:
    secretos = [_obtener_secreto_jwt()]
    anterior = os.getenv("JWT_SECRET_PREVIOUS", "").strip()
    if len(anterior) >= 32 and anterior not in secretos:
        secretos.append(anterior)
    return secretos


def hashear_password(password: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verificar_password(password_plana: str, password_hasheada: str) -> bool:
    return bcrypt.checkpw(
        password_plana.encode("utf-8"),
        password_hasheada.encode("utf-8"),
    )


def crear_token(data: dict) -> str:
    payload = data.copy()
    expira = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload.update({"exp": expira})
    return jwt.encode(payload, _obtener_secreto_jwt(), algorithm=ALGORITHM)


def decodificar_token(token: str) -> dict:
    ultimo_error: Exception | None = None
    for secreto in _obtener_secretos_verificacion():
        try:
            return jwt.decode(token, secreto, algorithms=[ALGORITHM])
        except jwt.ExpiredSignatureError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="El token de sesión ha expirado",
            ) from exc
        except jwt.InvalidTokenError as exc:
            ultimo_error = exc
            continue

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token de sesión inválido",
    ) from ultimo_error
