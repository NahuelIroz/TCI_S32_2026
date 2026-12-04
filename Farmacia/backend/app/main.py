import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlmodel import Session

from app.controllers import incidencia_controller
from app.controllers import maquina_controller
from app.controllers.auth_controller import (
    router as auth_router,
    seed_usuarios_si_no_existen,
)
from app.controllers.estadistica_controller import router as estadistica_router
from app.controllers.foto_incidencia_controller import router as foto_incidencia_router
from app.controllers.movimiento_stock_controller import router as movimiento_stock_router
from app.controllers.notificacion_controller import router as notificacion_router
from app.controllers.pedido_compra_controller import router as pedido_compra_router
from app.controllers.repuesto_controller import router as repuesto_router
from app.controllers.reserva_controller import router as reserva_router
from app.controllers.scanner_controller import router as scanner_router
from app.controllers.tablero_controller import router as tablero_router
from app.controllers.tarea_controller import router as tarea_router
from app.database import create_db_and_tables, engine
from app.services.foto_incidencia_service import CARPETA
from app.services.maquina_service import seed_maquinas_si_no_existen
from app.services.pedido_compra_service import seed_pedidos_compra_si_no_existen
from app.services.repuesto_service import seed_repuestos_si_no_existen
from app.services.reserva_service import seed_reservas_si_no_existen
from app.services.tarea_service import seed_tareas_si_no_existen

import app.models

load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()
    with Session(engine) as session:
        seed_usuarios_si_no_existen(session)
        seed_repuestos_si_no_existen(session)
        seed_maquinas_si_no_existen(session)
        seed_tareas_si_no_existen(session)
        seed_pedidos_compra_si_no_existen(session)
        seed_reservas_si_no_existen(session)
    yield


app = FastAPI(
    title="Farmacia API",
    description="Sistema de gestión de stock y mantenimiento",
    version="0.1.0",
    lifespan=lifespan,
)

CARPETA.mkdir(parents=True, exist_ok=True)

app.mount(
    "/uploads/incidencias",
    StaticFiles(directory=str(CARPETA)),
    name="incidencia_fotos",
)

_cors_origins_env = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,https://localhost:5173",
)
CORS_ORIGINS = [
    origin.strip()
    for origin in _cors_origins_env.split(",")
    if origin.strip()
]
CORS_ORIGIN_REGEX = os.getenv(
    "CORS_ORIGIN_REGEX",
    r"^https?://(localhost|127\.0\.0\.1|10\.\d+\.\d+\.\d+|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+|192\.168\.\d+\.\d+)(:\d+)?$",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_origin_regex=CORS_ORIGIN_REGEX,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", tags=["Sistema"])
def health():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {
        "status": "ok",
        "service": "Farmacia API",
        "database": "conectada",
    }


app.include_router(incidencia_controller.router)
app.include_router(maquina_controller.router)
app.include_router(repuesto_router)
app.include_router(movimiento_stock_router)
app.include_router(pedido_compra_router)
app.include_router(reserva_router)
app.include_router(notificacion_router)
app.include_router(auth_router)
app.include_router(scanner_router)
app.include_router(tablero_router)
app.include_router(tarea_router)
app.include_router(estadistica_router)
app.include_router(foto_incidencia_router)
