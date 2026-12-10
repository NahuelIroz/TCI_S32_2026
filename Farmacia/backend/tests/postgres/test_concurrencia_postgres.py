from concurrent.futures import ThreadPoolExecutor
import os
import threading
from unittest.mock import patch
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import text
from sqlmodel import Session, SQLModel, create_engine, select

os.environ.setdefault(
    "JWT_SECRET",
    "test-jwt-secret-key-at-least-32-chars-long-2026",
)
os.environ.setdefault("INCIDENCIAS_UPLOAD_DIR", "/tmp/farmacia_test_uploads")

from app.models.incidencia import (
    EstadoIncidencia,
    Incidencia,
    PrioridadIncidencia,
    Turno,
)
from app.models.maquina import Maquina, MaquinaAltaBOMCreate, RepuestoBOMCreate
from app.models.movimiento_stock import (
    ConsumoStockCreate,
    MovimientoStock,
    RecepcionCompraCreate,
    TipoMovimientoStock,
)
from app.models.notificacion import Notificacion
from app.models.pedido_compra import EstadoPedido, PedidoCompra, PrioridadPedido
from app.models.repuesto import Repuesto
from app.models.reserva import EstadoReserva, ReservaEjecutarRequest, ReservaRepuesto
from app.models.usuario import RolUsuario, Usuario
from app.repositories.maquina_repository import MaquinaRepository
from app.services import auth_service
from app.services.maquina_service import MaquinaService
from app.services.movimiento_stock_service import MovimientoStockService
from app.services.notificacion_service import NotificacionService
from app.services.reserva_service import ReservaService


def _obtener_engine_postgres():
    url = os.getenv("TEST_POSTGRES_URL") or os.getenv("DATABASE_URL")
    if not url or not url.startswith("postgresql"):
        pytest.skip("PostgreSQL no configurado en TEST_POSTGRES_URL/DATABASE_URL")
    engine = create_engine(url, pool_pre_ping=True, pool_size=8, max_overflow=8)
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as exc:
        engine.dispose()
        pytest.skip(f"PostgreSQL inaccesible para pruebas de concurrencia: {exc}")
    SQLModel.metadata.create_all(engine)
    return engine


@pytest.fixture(scope="module")
def pg_engine():
    engine = _obtener_engine_postgres()
    yield engine
    engine.dispose()


def _limpiar(engine, *, rep_ids=(), maq_ids=(), inc_ids=(), ped_ids=(), res_ids=(), usu_ids=()):
    with Session(engine) as s:
        if rep_ids:
            for n in s.exec(select(Notificacion).where(Notificacion.repuesto_id.in_(rep_ids))).all():
                s.delete(n)
            for m in s.exec(select(MovimientoStock).where(MovimientoStock.repuesto_id.in_(rep_ids))).all():
                s.delete(m)
        if res_ids:
            for r in s.exec(select(ReservaRepuesto).where(ReservaRepuesto.id.in_(res_ids))).all():
                s.delete(r)
        if ped_ids:
            for p in s.exec(select(PedidoCompra).where(PedidoCompra.id.in_(ped_ids))).all():
                s.delete(p)
        if inc_ids:
            for i in s.exec(select(Incidencia).where(Incidencia.id.in_(inc_ids))).all():
                s.delete(i)
        if rep_ids:
            for rep in s.exec(select(Repuesto).where(Repuesto.id.in_(rep_ids))).all():
                s.delete(rep)
        if maq_ids:
            for maq in s.exec(select(Maquina).where(Maquina.id.in_(maq_ids))).all():
                s.delete(maq)
        if usu_ids:
            for u in s.exec(select(Usuario).where(Usuario.id.in_(usu_ids))).all():
                s.delete(u)
        s.commit()


def test_pg_concurrencia_ultima_unidad_consumo(pg_engine):
    sufijo = uuid4().hex[:8]
    rep_id = maq_id = inc_id = usu_id = None
    try:
        with Session(pg_engine) as s:
            usu = Usuario(
                username=f"pg_tec_{sufijo}",
                nombre="Tecnico Concurrencia",
                rol=RolUsuario.MANTENIMIENTO,
                password_hash=auth_service.hashear_password("x"),
                activo=True,
            )
            maq = Maquina(
                codigo=f"PG-MAQ-{sufijo}",
                nombre=f"Maquina PG {sufijo}",
                tipo="Prensa",
                sector="Test",
                estado="Operativa",
                activo=True,
            )
            rep = Repuesto(
                codigo=f"PG-SKU-{sufijo}",
                nombre=f"Repuesto PG {sufijo}",
                disponible=1,
                minimo=1,
                unidad="unid.",
                ubicacion="Test",
                activo=True,
            )
            s.add(usu)
            s.add(maq)
            s.add(rep)
            s.commit()
            s.refresh(usu)
            s.refresh(maq)
            s.refresh(rep)
            usu_id, maq_id, rep_id = usu.id, maq.id, rep.id

            inc = Incidencia(
                codigo=f"PG-INC-{sufijo}",
                maquina_id=maq.id,
                usuario_reportante_id=usu.id,
                descripcion="Carrera última unidad",
                turno=Turno.MANANA,
                prioridad=PrioridadIncidencia.ALTA,
                estado=EstadoIncidencia.EN_REPARACION,
            )
            s.add(inc)
            s.commit()
            s.refresh(inc)
            inc_id = inc.id
            maq_nombre = maq.nombre

        barrera = threading.Barrier(2)
        service = MovimientoStockService()

        def worker(idx: int):
            with Session(pg_engine) as s:
                u = s.get(Usuario, usu_id)
                barrera.wait()
                try:
                    service.registrar_consumo(
                        s,
                        rep_id,
                        ConsumoStockCreate(
                            cantidad=1,
                            maquina=maq_nombre,
                            incidencia_id=inc_id,
                            orden_trabajo=f"OT-PG-{idx}",
                            motivo="Prueba competencia última unidad",
                        ),
                        usuario=u,
                    )
                    return 201
                except HTTPException as exc:
                    return exc.status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            resultados = sorted(pool.map(worker, [1, 2]))

        assert resultados == [201, 409]
        with Session(pg_engine) as s:
            assert s.get(Repuesto, rep_id).disponible == 0
            movs = s.exec(
                select(MovimientoStock).where(
                    MovimientoStock.repuesto_id == rep_id,
                    MovimientoStock.tipo == TipoMovimientoStock.CONSUMO,
                )
            ).all()
            assert len(movs) == 1
    finally:
        _limpiar(
            pg_engine,
            rep_ids=[rep_id] if rep_id else (),
            maq_ids=[maq_id] if maq_id else (),
            inc_ids=[inc_id] if inc_id else (),
            usu_ids=[usu_id] if usu_id else (),
        )


def test_pg_concurrencia_doble_ejecucion_rn10(pg_engine):
    sufijo = uuid4().hex[:8]
    rep_id = res_id = usu_id = None
    try:
        with Session(pg_engine) as s:
            usu = Usuario(
                username=f"pg_rn10_{sufijo}",
                nombre="Tecnico RN10",
                rol=RolUsuario.MANTENIMIENTO,
                password_hash=auth_service.hashear_password("x"),
                activo=True,
            )
            rep = Repuesto(
                codigo=f"PG-RN10-{sufijo}",
                nombre="Repuesto RN10",
                disponible=10,
                minimo=2,
                unidad="unid.",
                ubicacion="Test",
                activo=True,
            )
            s.add(usu)
            s.add(rep)
            s.commit()
            s.refresh(usu)
            s.refresh(rep)
            usu_id, rep_id = usu.id, rep.id

            res = ReservaRepuesto(
                codigo=f"PG-RES-{sufijo}",
                repuesto_id=rep.id,
                cantidad=3,
                maquina="Prensa PG",
                motivo="Preventivo concurrente",
                solicitante="Tecnico RN10",
                estado=EstadoReserva.ACTIVA.value,
            )
            s.add(res)
            s.commit()
            s.refresh(res)
            res_id = res.id

        barrera = threading.Barrier(2)
        service = ReservaService()

        def worker(idx: int):
            with Session(pg_engine) as s:
                u = s.get(Usuario, usu_id)
                barrera.wait()
                try:
                    service.ejecutar_preventivo(
                        s,
                        res_id,
                        ReservaEjecutarRequest(orden_trabajo=f"OT-RN10-{idx}"),
                        u,
                    )
                    return 200
                except HTTPException as exc:
                    return exc.status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            resultados = sorted(pool.map(worker, [1, 2]))

        assert resultados == [200, 409]
        with Session(pg_engine) as s:
            assert s.get(Repuesto, rep_id).disponible == 7
            assert s.get(ReservaRepuesto, res_id).estado == EstadoReserva.CONSUMIDA.value
            movs = s.exec(
                select(MovimientoStock).where(MovimientoStock.repuesto_id == rep_id)
            ).all()
            assert len(movs) == 1
    finally:
        _limpiar(
            pg_engine,
            rep_ids=[rep_id] if rep_id else (),
            res_ids=[res_id] if res_id else (),
            usu_ids=[usu_id] if usu_id else (),
        )


def test_pg_concurrencia_doble_recepcion_compra(pg_engine):
    sufijo = uuid4().hex[:8]
    rep_id = ped_id = usu_id = None
    try:
        with Session(pg_engine) as s:
            usu = Usuario(
                username=f"pg_rec_{sufijo}",
                nombre="Tecnico Recepcion",
                rol=RolUsuario.MANTENIMIENTO,
                password_hash=auth_service.hashear_password("x"),
                activo=True,
            )
            rep = Repuesto(
                codigo=f"PG-REC-{sufijo}",
                nombre="Repuesto Recepcion",
                disponible=0,
                minimo=5,
                unidad="unid.",
                ubicacion="Test",
                activo=True,
            )
            s.add(usu)
            s.add(rep)
            s.commit()
            s.refresh(usu)
            s.refresh(rep)
            usu_id, rep_id = usu.id, rep.id

            ped = PedidoCompra(
                repuesto_id=rep.id,
                cantidad=5,
                prioridad=PrioridadPedido.NORMAL.value,
                estado=EstadoPedido.APROBADO,
                justificacion="Compra concurrente",
                solicitante="Tecnico Recepcion",
                proveedor="Festo",
                monto_estimado=25000,
            )
            s.add(ped)
            s.commit()
            s.refresh(ped)
            ped_id = ped.id

        barrera = threading.Barrier(2)
        service = MovimientoStockService()

        def worker(idx: int):
            with Session(pg_engine) as s:
                u = s.get(Usuario, usu_id)
                barrera.wait()
                try:
                    service.registrar_recepcion_compra(
                        s,
                        ped_id,
                        RecepcionCompraCreate(
                            cantidad=5,
                            remito=f"REM-PG-{idx}",
                            ubicacion="Depósito PG",
                            proveedor="Festo",
                            tecnico_delegado="Tecnico Recepcion",
                        ),
                        usuario=u,
                    )
                    return 201
                except HTTPException as exc:
                    return exc.status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            resultados = sorted(pool.map(worker, [1, 2]))

        assert resultados == [201, 409]
        with Session(pg_engine) as s:
            assert s.get(Repuesto, rep_id).disponible == 5
            assert s.get(PedidoCompra, ped_id).estado == EstadoPedido.RECIBIDO
            movs = s.exec(
                select(MovimientoStock).where(MovimientoStock.pedido_compra_id == ped_id)
            ).all()
            assert len(movs) == 1
    finally:
        _limpiar(
            pg_engine,
            rep_ids=[rep_id] if rep_id else (),
            ped_ids=[ped_id] if ped_id else (),
            usu_ids=[usu_id] if usu_id else (),
        )


def test_pg_rollback_real_en_fallo_bom_y_rn10(pg_engine):
    sufijo = uuid4().hex[:8]
    cod_maq = f"PG-RB-MAQ-{sufijo}"
    cod_rep = f"PG-RB-SKU-{sufijo}"

    with Session(pg_engine) as s:
        maq_service = MaquinaService(MaquinaRepository(s))
        with pytest.raises(HTTPException) as ctx:
            maq_service.crear_con_bom(
                MaquinaAltaBOMCreate(
                    codigo=cod_maq,
                    nombre="Maquina Rollback PG",
                    tipo="Prensa",
                    sector="Test",
                    estado="Operativa",
                    repuestos_bom=[
                        RepuestoBOMCreate(
                            codigo=cod_rep,
                            nombre="Repuesto 1",
                            minimo=5,
                            unidad="unid.",
                            ubicacion="A1",
                        ),
                        RepuestoBOMCreate(
                            codigo=cod_rep,
                            nombre="Duplicado",
                            minimo=5,
                            unidad="unid.",
                            ubicacion="A2",
                        ),
                    ],
                )
            )
        assert ctx.value.status_code == 409

    with Session(pg_engine) as s:
        assert s.exec(select(Maquina).where(Maquina.codigo == cod_maq)).first() is None
        assert s.exec(select(Repuesto).where(Repuesto.codigo == cod_rep)).first() is None

    rep_id = res_id = usu_id = None
    try:
        with Session(pg_engine) as s:
            usu = Usuario(
                username=f"pg_rb_{sufijo}",
                nombre="Tecnico RB",
                rol=RolUsuario.MANTENIMIENTO,
                password_hash=auth_service.hashear_password("x"),
                activo=True,
            )
            rep = Repuesto(
                codigo=f"PG-RBRN10-{sufijo}",
                nombre="Repuesto RB RN10",
                disponible=10,
                minimo=2,
                unidad="unid.",
                ubicacion="Test",
                activo=True,
            )
            s.add(usu)
            s.add(rep)
            s.commit()
            s.refresh(usu)
            s.refresh(rep)
            usu_id, rep_id = usu.id, rep.id

            res = ReservaRepuesto(
                codigo=f"PG-RBRES-{sufijo}",
                repuesto_id=rep.id,
                cantidad=3,
                maquina="Prensa PG",
                motivo="Rollback RN10",
                solicitante="Tecnico RB",
                estado=EstadoReserva.ACTIVA.value,
            )
            s.add(res)
            s.commit()
            s.refresh(res)
            res_id = res.id

        with Session(pg_engine) as s:
            u = s.get(Usuario, usu_id)
            res_service = ReservaService()
            with patch.object(
                NotificacionService,
                "emitir_sin_commit",
                side_effect=RuntimeError("Error inducido en PG"),
            ):
                with pytest.raises(RuntimeError):
                    res_service.ejecutar_preventivo(
                        s,
                        res_id,
                        ReservaEjecutarRequest(orden_trabajo="OT-RB"),
                        u,
                    )

        with Session(pg_engine) as s:
            assert s.get(Repuesto, rep_id).disponible == 10
            assert s.get(ReservaRepuesto, res_id).estado == EstadoReserva.ACTIVA.value
            assert (
                len(
                    s.exec(
                        select(MovimientoStock).where(
                            MovimientoStock.repuesto_id == rep_id
                        )
                    ).all()
                )
                == 0
            )
    finally:
        _limpiar(
            pg_engine,
            rep_ids=[rep_id] if rep_id else (),
            res_ids=[res_id] if res_id else (),
            usu_ids=[usu_id] if usu_id else (),
        )
