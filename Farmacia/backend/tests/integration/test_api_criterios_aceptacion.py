import os
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

os.environ.setdefault(
    "JWT_SECRET",
    "test-jwt-secret-key-at-least-32-chars-long-2026",
)
os.environ.setdefault("INCIDENCIAS_UPLOAD_DIR", "/tmp/farmacia_test_uploads")

from app.database import get_session
from app.main import app
from app.models.incidencia import (
    EstadoIncidencia,
    Incidencia,
    PrioridadIncidencia,
    Turno,
)
from app.models.maquina import Maquina
from app.models.movimiento_stock import MovimientoStock, TipoMovimientoStock
from app.models.notificacion import Notificacion, TipoNotificacion
from app.models.pedido_compra import EstadoPedido, PedidoCompra, PrioridadPedido
from app.models.repuesto import Repuesto
from app.models.reserva import EstadoReserva, ReservaRepuesto
from app.models.tarea import EstadoTarea, Tarea, TipoTarea
from app.models.usuario import RolUsuario, Usuario
from app.services import auth_service
from app.services.notificacion_service import NotificacionService


def _crear_engine_en_memoria():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    return engine


def _token_para(u: Usuario) -> str:
    return auth_service.crear_token(
        {"sub": str(u.id), "username": u.username, "rol": u.rol.value}
    )


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _seed_datos_base(session: Session) -> dict:
    usuarios = {
        "OPERARIO": Usuario(
            username="operario_a",
            nombre="Juan Operario A",
            rol=RolUsuario.OPERARIO,
            password_hash=auth_service.hashear_password("pass123"),
            activo=True,
        ),
        "OPERARIO_B": Usuario(
            username="operario_b",
            nombre="Lucia Operaria B",
            rol=RolUsuario.OPERARIO,
            password_hash=auth_service.hashear_password("pass123"),
            activo=True,
        ),
        "MANTENIMIENTO": Usuario(
            username="tecnico_test",
            nombre="Carlos Tecnico",
            rol=RolUsuario.MANTENIMIENTO,
            password_hash=auth_service.hashear_password("pass123"),
            activo=True,
        ),
        "ENCARGADO": Usuario(
            username="encargado_test",
            nombre="Marta Encargada",
            rol=RolUsuario.ENCARGADO,
            password_hash=auth_service.hashear_password("pass123"),
            activo=True,
        ),
        "GERENCIA": Usuario(
            username="gerente_test",
            nombre="Roberto Gerente",
            rol=RolUsuario.GERENCIA,
            password_hash=auth_service.hashear_password("pass123"),
            activo=True,
        ),
    }
    for u in usuarios.values():
        session.add(u)

    maquina = Maquina(
        codigo="MAQ-TEST-01",
        nombre="Blistera Test 01",
        tipo="Blistera",
        sector="Envasado A",
        estado="Operativa",
        activo=True,
    )
    session.add(maquina)

    repuesto = Repuesto(
        codigo="SKU-TEST-01",
        nombre="Rodamiento Test",
        disponible=10,
        minimo=3,
        unidad="unid.",
        ubicacion="Pasillo A",
        activo=True,
    )
    session.add(repuesto)
    session.commit()

    for u in usuarios.values():
        session.refresh(u)
    session.refresh(maquina)
    session.refresh(repuesto)

    incidencia = Incidencia(
        codigo="INC-TEST-001",
        maquina_id=maquina.id,
        usuario_reportante_id=usuarios["OPERARIO"].id,
        descripcion="Vibración anormal",
        turno=Turno.MANANA,
        prioridad=PrioridadIncidencia.ALTA,
        estado=EstadoIncidencia.EN_REPARACION,
    )
    session.add(incidencia)

    tarea = Tarea(
        codigo="TAR-TEST-01",
        titulo="Mantenimiento preventivo rodamientos",
        descripcion="Cambio preventivo programado",
        tipo=TipoTarea.PREVENTIVO,
        estado=EstadoTarea.PENDIENTE,
        maquina_id=maquina.id,
        tecnico_asignado_id=usuarios["MANTENIMIENTO"].id,
        progreso=0,
    )
    session.add(tarea)
    session.commit()
    session.refresh(incidencia)
    session.refresh(tarea)

    tokens = {clave: _token_para(u) for clave, u in usuarios.items()}

    return {
        "usuarios": usuarios,
        "tokens": tokens,
        "maquina": maquina,
        "repuesto": repuesto,
        "incidencia": incidencia,
        "tarea": tarea,
    }


@pytest.fixture()
def entorno():
    engine = _crear_engine_en_memoria()

    def override_get_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override_get_session

    with Session(engine, expire_on_commit=False) as session:
        datos = _seed_datos_base(session)

    client = TestClient(app)
    yield client, engine, datos

    app.dependency_overrides.clear()


def test_ni01_escrituras_protegidas_401_403_y_db_intacta(entorno):
    client, engine, datos = entorno
    tokens = datos["tokens"]
    maquina = datos["maquina"]
    repuesto = datos["repuesto"]
    incidencia = datos["incidencia"]
    tarea = datos["tarea"]

    with Session(engine) as s:
        noti = Notificacion(
            codigo="NOT-TEST-01",
            tipo=TipoNotificacion.INCIDENTE.value,
            asunto="Aviso test",
            destinatarios_json='["encargado@planta.com"]',
            cuerpo="Mensaje inicial",
        )
        s.add(noti)
        s.commit()
        s.refresh(noti)
        noti_id = noti.id

    casos = [
        (
            "POST",
            "/api/v1/incidencias",
            {
                "maquina_codigo": maquina.codigo,
                "descripcion": "Falla en sensor",
                "turno": "Mañana",
                "prioridad": "MEDIA",
            },
            "GERENCIA",
            "OPERARIO",
            201,
        ),
        (
            "POST",
            "/api/v1/maquinas",
            {
                "codigo": "MAQ-NEW-01",
                "nombre": "Compresor Nuevo",
                "tipo": "Compresor",
                "sector": "Servicios",
                "estado": "Operativa",
            },
            "OPERARIO",
            "ENCARGADO",
            201,
        ),
        (
            "PATCH",
            f"/api/v1/maquinas/{maquina.id}",
            {
                "codigo": maquina.codigo,
                "nombre": maquina.nombre,
                "tipo": "Blistera",
                "sector": "Envasado A - Editado",
                "estado": "Operativa",
            },
            "MANTENIMIENTO",
            "ENCARGADO",
            200,
        ),
        (
            "POST",
            "/api/v1/repuestos",
            {
                "codigo": "SKU-NEW-01",
                "nombre": "Sello Mecánico",
                "minimo": 3,
                "unidad": "unid.",
                "ubicacion": "Estante B",
            },
            "MANTENIMIENTO",
            "ENCARGADO",
            201,
        ),
        (
            "POST",
            f"/api/v1/repuestos/{repuesto.id}/ingresos",
            {
                "cantidad": 2,
                "remito": "REM-001",
                "ubicacion": "Pasillo A",
                "proveedor": "SKF",
                "tecnico_delegado": "Carlos",
            },
            "OPERARIO",
            "MANTENIMIENTO",
            201,
        ),
        (
            "POST",
            f"/api/v1/repuestos/{repuesto.id}/consumos",
            {
                "incidencia_id": incidencia.id,
                "cantidad": 1,
                "maquina": maquina.nombre,
                "orden_trabajo": "OT-10",
                "motivo": "Cambio correctivo",
            },
            "GERENCIA",
            "MANTENIMIENTO",
            201,
        ),
        (
            "POST",
            "/api/v1/pedidos-compra",
            {
                "repuesto_id": repuesto.id,
                "cantidad": 5,
                "prioridad": "normal",
                "justificacion": "Reposición estándar",
            },
            "GERENCIA",
            "MANTENIMIENTO",
            201,
        ),
        (
            "POST",
            "/api/v1/reservas",
            {
                "repuesto_id": repuesto.id,
                "cantidad": 2,
                "maquina": maquina.nombre,
                "fecha_programada": "2026-12-20",
                "motivo": "Preventivo programado",
            },
            "OPERARIO",
            "MANTENIMIENTO",
            201,
        ),
        (
            "PATCH",
            f"/api/v1/tareas/{tarea.id}/progreso",
            {"progreso": 25, "observaciones": "Avance inicial"},
            "GERENCIA",
            "MANTENIMIENTO",
            200,
        ),
        (
            "PATCH",
            f"/api/v1/notificaciones/{noti_id}/leer",
            {},
            "GERENCIA",
            "ENCARGADO",
            200,
        ),
    ]

    for method, url, payload, rol_prohibido, rol_permitido, expected_ok in casos:
        with Session(engine) as s:
            snapshot_antes = (
                len(s.exec(select(Incidencia)).all()),
                len(s.exec(select(Maquina)).all()),
                len(s.exec(select(Repuesto)).all()),
                len(s.exec(select(MovimientoStock)).all()),
                len(s.exec(select(PedidoCompra)).all()),
                len(s.exec(select(ReservaRepuesto)).all()),
                s.get(Repuesto, repuesto.id).disponible,
                s.get(Notificacion, noti_id).leido,
                s.get(Tarea, tarea.id).progreso,
            )

        assert client.request(method, url, json=payload).status_code == 401
        assert (
            client.request(
                method, url, json=payload, headers=_headers(tokens[rol_prohibido])
            ).status_code
            == 403
        )

        with Session(engine) as s:
            snapshot_despues = (
                len(s.exec(select(Incidencia)).all()),
                len(s.exec(select(Maquina)).all()),
                len(s.exec(select(Repuesto)).all()),
                len(s.exec(select(MovimientoStock)).all()),
                len(s.exec(select(PedidoCompra)).all()),
                len(s.exec(select(ReservaRepuesto)).all()),
                s.get(Repuesto, repuesto.id).disponible,
                s.get(Notificacion, noti_id).leido,
                s.get(Tarea, tarea.id).progreso,
            )

        assert snapshot_despues == snapshot_antes

        resp_ok = client.request(
            method, url, json=payload, headers=_headers(tokens[rol_permitido])
        )
        assert resp_ok.status_code == expected_ok, resp_ok.text


def test_ni01_transiciones_incidencia_validan_rol(entorno):
    client, engine, datos = entorno
    tokens = datos["tokens"]
    maquina = datos["maquina"]

    creada = client.post(
        "/api/v1/incidencias",
        json={
            "maquina_codigo": maquina.codigo,
            "descripcion": "Ruido en motor",
            "turno": "Tarde",
            "prioridad": "ALTA",
        },
        headers=_headers(tokens["OPERARIO"]),
    )
    assert creada.status_code == 201
    inc_id = creada.json()["id"]

    assert (
        client.patch(
            f"/api/v1/incidencias/{inc_id}/estado",
            json={"estado": "EN_TRIAGE"},
            headers=_headers(tokens["MANTENIMIENTO"]),
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/incidencias/{inc_id}/estado",
            json={"estado": "EN_TRIAGE"},
            headers=_headers(tokens["ENCARGADO"]),
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/incidencias/{inc_id}/estado",
            json={"estado": "EN_REPARACION"},
            headers=_headers(tokens["ENCARGADO"]),
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/incidencias/{inc_id}/estado",
            json={"estado": "EN_REPARACION"},
            headers=_headers(tokens["MANTENIMIENTO"]),
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/incidencias/{inc_id}/estado",
            json={"estado": "RESUELTA"},
            headers=_headers(tokens["MANTENIMIENTO"]),
        ).status_code
        == 200
    )

    with Session(engine) as s:
        avisos = s.exec(
            select(Notificacion).where(
                Notificacion.tipo == TipoNotificacion.INFORME_RESOLUCION.value
            )
        ).all()
        assert len(avisos) >= 1


@pytest.mark.parametrize(
    "proveedor,monto",
    [
        ("", 1000),
        ("   ", 5000),
        ("SKF Argentina", 0),
        ("SKF Argentina", -250),
    ],
)
def test_ni02_cotizacion_invalida_rechazada_parametrizada(entorno, proveedor, monto):
    client, _, datos = entorno
    tokens = datos["tokens"]
    repuesto = datos["repuesto"]

    creado = client.post(
        "/api/v1/pedidos-compra",
        json={
            "repuesto_id": repuesto.id,
            "cantidad": 4,
            "prioridad": "normal",
            "justificacion": "Reposición preventiva",
        },
        headers=_headers(tokens["MANTENIMIENTO"]),
    )
    assert creado.status_code == 201
    pedido_id = creado.json()["id"]

    assert (
        client.patch(
            f"/api/v1/pedidos-compra/{pedido_id}/estado",
            json={"estado": "En cotización"},
            headers=_headers(tokens["ENCARGADO"]),
        ).status_code
        == 200
    )

    resp_cot = client.patch(
        f"/api/v1/pedidos-compra/{pedido_id}/cotizacion",
        json={"proveedor": proveedor, "monto_estimado": monto},
        headers=_headers(tokens["MANTENIMIENTO"]),
    )
    assert resp_cot.status_code == 422

    resp_aprobar = client.patch(
        f"/api/v1/pedidos-compra/{pedido_id}/estado",
        json={"estado": "Aprobado"},
        headers=_headers(tokens["ENCARGADO"]),
    )
    assert resp_aprobar.status_code == 409


def test_ni02_gerencia_solo_consulta_y_rutas_bypass_eliminadas(entorno):
    client, engine, datos = entorno
    tokens = datos["tokens"]
    repuesto = datos["repuesto"]

    creado = client.post(
        "/api/v1/pedidos-compra",
        json={
            "repuesto_id": repuesto.id,
            "cantidad": 8,
            "prioridad": "urgente",
            "justificacion": "Urgencia línea A",
        },
        headers=_headers(tokens["MANTENIMIENTO"]),
    )
    assert creado.status_code == 201
    pedido_id = creado.json()["id"]

    assert (
        client.patch(
            f"/api/v1/pedidos-compra/{pedido_id}/decision-gerencia",
            json={"estado": "Aprobado"},
            headers=_headers(tokens["GERENCIA"]),
        ).status_code
        in (404, 405)
    )
    assert (
        client.patch(
            "/api/v1/pedidos-compra/aprobar-pendientes",
            headers=_headers(tokens["GERENCIA"]),
        ).status_code
        in (404, 405)
    )
    assert (
        client.patch(
            f"/api/v1/pedidos-compra/{pedido_id}/estado",
            json={"estado": "Aprobado"},
            headers=_headers(tokens["GERENCIA"]),
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/api/v1/pedidos-compra",
            headers=_headers(tokens["GERENCIA"]),
        ).status_code
        == 200
    )

    with Session(engine) as s:
        assert s.get(PedidoCompra, pedido_id).estado == EstadoPedido.PENDIENTE

    assert (
        client.patch(
            f"/api/v1/pedidos-compra/{pedido_id}/estado",
            json={"estado": "Aprobado"},
            headers=_headers(tokens["ENCARGADO"]),
        ).status_code
        == 409
    )


def test_ni03_consumo_protege_reservado_fisico_5_reservado_4_uso_2(entorno):
    client, engine, datos = entorno
    tokens = datos["tokens"]
    repuesto = datos["repuesto"]
    incidencia = datos["incidencia"]
    maquina = datos["maquina"]

    with Session(engine) as s:
        rep_db = s.get(Repuesto, repuesto.id)
        rep_db.disponible = 5
        s.add(rep_db)
        s.commit()

    r_res = client.post(
        "/api/v1/reservas",
        json={
            "repuesto_id": repuesto.id,
            "cantidad": 4,
            "maquina": maquina.nombre,
            "fecha_programada": "2026-12-22",
            "motivo": "Preventivo crítico",
        },
        headers=_headers(tokens["MANTENIMIENTO"]),
    )
    assert r_res.status_code == 201

    r_consumo = client.post(
        f"/api/v1/repuestos/{repuesto.id}/consumos",
        json={
            "incidencia_id": incidencia.id,
            "cantidad": 2,
            "maquina": maquina.nombre,
            "orden_trabajo": "OT-BLOQ",
            "motivo": "Intento exceder disponible libre",
        },
        headers=_headers(tokens["MANTENIMIENTO"]),
    )
    assert r_consumo.status_code == 409

    with Session(engine) as s:
        assert s.get(Repuesto, repuesto.id).disponible == 5
        assert len(s.exec(select(MovimientoStock)).all()) == 0


def test_ni03_rn10_por_reserva_y_por_completar_tarea_con_rollback_y_sin_doble_descuento(
    entorno,
):
    client, engine, datos = entorno
    tokens = datos["tokens"]
    repuesto = datos["repuesto"]
    maquina = datos["maquina"]
    tarea = datos["tarea"]

    r_res = client.post(
        "/api/v1/reservas",
        json={
            "repuesto_id": repuesto.id,
            "tarea_id": tarea.id,
            "cantidad": 3,
            "maquina": maquina.nombre,
            "fecha_programada": "2026-12-24",
            "motivo": "Preventivo vinculado a tarea",
        },
        headers=_headers(tokens["MANTENIMIENTO"]),
    )
    assert r_res.status_code == 201
    reserva_id = r_res.json()["id"]

    with patch.object(
        NotificacionService,
        "emitir_sin_commit",
        side_effect=RuntimeError("Fallo intermedio controlado"),
    ):
        with pytest.raises(RuntimeError):
            client.patch(
                f"/api/v1/tareas/{tarea.id}/progreso",
                json={"progreso": 100, "observaciones": "Intento con error"},
                headers=_headers(tokens["MANTENIMIENTO"]),
            )

    with Session(engine) as s:
        assert s.get(Repuesto, repuesto.id).disponible == 10
        assert s.get(ReservaRepuesto, reserva_id).estado == EstadoReserva.ACTIVA.value
        assert s.get(Tarea, tarea.id).estado == EstadoTarea.PENDIENTE
        assert len(s.exec(select(MovimientoStock)).all()) == 0

    r_completar = client.patch(
        f"/api/v1/tareas/{tarea.id}/progreso",
        json={"progreso": 100, "observaciones": "Preventivo ejecutado"},
        headers=_headers(tokens["MANTENIMIENTO"]),
    )
    assert r_completar.status_code == 200
    assert r_completar.json()["estado"] == EstadoTarea.COMPLETADA.value

    r_rep_post = client.get(f"/api/v1/repuestos/{repuesto.id}")
    assert r_rep_post.json()["disponible"] == 7
    assert r_rep_post.json()["reservado"] == 0
    assert r_rep_post.json()["disponible_libre"] == 7

    with Session(engine) as s:
        assert s.get(ReservaRepuesto, reserva_id).estado == EstadoReserva.CONSUMIDA.value
        movs = s.exec(
            select(MovimientoStock).where(
                MovimientoStock.repuesto_id == repuesto.id,
                MovimientoStock.tipo == TipoMovimientoStock.CONSUMO,
            )
        ).all()
        assert len(movs) == 1
        assert movs[0].cantidad == 3

    r_reintento_reserva = client.post(
        f"/api/v1/reservas/{reserva_id}/ejecutar",
        json={"orden_trabajo": "OT-DUP"},
        headers=_headers(tokens["MANTENIMIENTO"]),
    )
    assert r_reintento_reserva.status_code == 409

    r_reintento_tarea = client.patch(
        f"/api/v1/tareas/{tarea.id}/progreso",
        json={"progreso": 100, "observaciones": "Reintento encargado"},
        headers=_headers(tokens["ENCARGADO"]),
    )
    assert r_reintento_tarea.status_code == 200

    with Session(engine) as s:
        assert s.get(Repuesto, repuesto.id).disponible == 7
        assert len(s.exec(select(MovimientoStock)).all()) == 1


def test_ni04_alta_bom_minimo_5_sin_stock_ficticio_recepcion_repetida_y_rollback(
    entorno,
):
    client, engine, datos = entorno
    tokens = datos["tokens"]

    r_bom = client.post(
        "/api/v1/maquinas/alta-bom",
        json={
            "codigo": "MAQ-BOM-05",
            "nombre": "Estuchadora Automática",
            "tipo": "Estuchadora",
            "sector": "Envasado B",
            "estado": "Operativa",
            "repuestos_bom": [
                {
                    "codigo": "SKU-BOM-MIN5",
                    "nombre": "Sensor Óptico",
                    "minimo": 5,
                    "unidad": "unid.",
                    "ubicacion": "Estante BOM",
                }
            ],
        },
        headers=_headers(tokens["ENCARGADO"]),
    )
    assert r_bom.status_code == 201
    rep_bom = r_bom.json()["repuestos_generados"][0]
    assert rep_bom["minimo_sugerido"] == 5
    assert rep_bom["disponible"] == 0

    r_ped = client.post(
        "/api/v1/pedidos-compra",
        json={
            "repuesto_id": rep_bom["id"],
            "cantidad": 5,
            "prioridad": "normal",
            "justificacion": "Stock inicial tras alta BOM",
        },
        headers=_headers(tokens["MANTENIMIENTO"]),
    )
    assert r_ped.status_code == 201
    ped_id = r_ped.json()["id"]

    assert (
        client.patch(
            f"/api/v1/pedidos-compra/{ped_id}/estado",
            json={"estado": "En cotización"},
            headers=_headers(tokens["ENCARGADO"]),
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/pedidos-compra/{ped_id}/cotizacion",
            json={"proveedor": "Festo", "monto_estimado": 50000},
            headers=_headers(tokens["MANTENIMIENTO"]),
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/pedidos-compra/{ped_id}/estado",
            json={"estado": "Aprobado"},
            headers=_headers(tokens["ENCARGADO"]),
        ).status_code
        == 200
    )

    r_rec1 = client.post(
        f"/api/v1/repuestos/pedidos-compra/{ped_id}/recepciones",
        json={
            "cantidad": 2,
            "remito": "REM-P1",
            "ubicacion": "Estante BOM",
            "proveedor": "Festo",
            "tecnico_delegado": "Carlos Tecnico",
        },
        headers=_headers(tokens["MANTENIMIENTO"]),
    )
    assert r_rec1.status_code == 201
    assert r_rec1.json()["stock_actual"] == 2
    assert r_rec1.json()["cantidad_pendiente"] == 3

    r_rec2 = client.post(
        f"/api/v1/repuestos/pedidos-compra/{ped_id}/recepciones",
        json={
            "cantidad": 3,
            "remito": "REM-P2",
            "ubicacion": "Estante BOM",
            "proveedor": "Festo",
            "tecnico_delegado": "Carlos Tecnico",
        },
        headers=_headers(tokens["MANTENIMIENTO"]),
    )
    assert r_rec2.status_code == 201
    assert r_rec2.json()["stock_actual"] == 5
    assert r_rec2.json()["estado_pedido"] == EstadoPedido.RECIBIDO.value

    r_rec_dup = client.post(
        f"/api/v1/repuestos/pedidos-compra/{ped_id}/recepciones",
        json={
            "cantidad": 1,
            "remito": "REM-DUP",
            "ubicacion": "Estante BOM",
            "proveedor": "Festo",
            "tecnico_delegado": "Carlos Tecnico",
        },
        headers=_headers(tokens["MANTENIMIENTO"]),
    )
    assert r_rec_dup.status_code == 409

    with Session(engine) as s:
        assert s.get(Repuesto, rep_bom["id"]).disponible == 5

    r_fail = client.post(
        "/api/v1/maquinas/alta-bom",
        json={
            "codigo": "MAQ-ROLLBACK",
            "nombre": "Máquina Rollback",
            "tipo": "Prensa",
            "sector": "Prensas",
            "estado": "Operativa",
            "repuestos_bom": [
                {
                    "codigo": "SKU-PARCIAL-RB",
                    "nombre": "Primero",
                    "minimo": 3,
                    "unidad": "unid.",
                    "ubicacion": "X",
                },
                {
                    "codigo": "SKU-PARCIAL-RB",
                    "nombre": "Duplicado",
                    "minimo": 3,
                    "unidad": "unid.",
                    "ubicacion": "Y",
                },
            ],
        },
        headers=_headers(tokens["ENCARGADO"]),
    )
    assert r_fail.status_code == 409

    with Session(engine) as s:
        assert (
            s.exec(select(Maquina).where(Maquina.codigo == "MAQ-ROLLBACK")).first()
            is None
        )
        assert (
            s.exec(select(Repuesto).where(Repuesto.codigo == "SKU-PARCIAL-RB")).first()
            is None
        )


def test_ni05_umbral_min3_fisico10_reservado7_por_api_directa(entorno):
    client, _, datos = entorno
    tokens = datos["tokens"]
    repuesto = datos["repuesto"]
    maquina = datos["maquina"]

    r_nec_antes = client.get("/api/v1/repuestos/necesidades")
    assert all(c["id"] != repuesto.id for c in r_nec_antes.json()["criticos"])

    r_res = client.post(
        "/api/v1/reservas",
        json={
            "repuesto_id": repuesto.id,
            "cantidad": 7,
            "maquina": maquina.nombre,
            "fecha_programada": "2026-12-28",
            "motivo": "Reserva que alcanza mínimo",
        },
        headers=_headers(tokens["MANTENIMIENTO"]),
    )
    assert r_res.status_code == 201

    r_notis = client.get("/api/v1/notificaciones?tipo=alerta_umbral")
    assert r_notis.status_code == 200
    assert any(n["repuesto_id"] == repuesto.id for n in r_notis.json())

    r_nec_despues = client.get("/api/v1/repuestos/necesidades")
    item = next(
        (c for c in r_nec_despues.json()["criticos"] if c["id"] == repuesto.id),
        None,
    )
    assert item is not None
    assert item["disponible"] == 10
    assert item["reservado"] == 7
    assert item["disponible_libre"] == 3
    assert item["minimo"] == 3


def test_ni06_autoria_dos_usuarios_urgencia_canonica_y_cors_movil(entorno):
    client, _, datos = entorno
    tokens = datos["tokens"]
    usuarios = datos["usuarios"]
    maquina = datos["maquina"]
    repuesto = datos["repuesto"]

    r_inc_a = client.post(
        "/api/v1/incidencias",
        json={
            "maquina_codigo": maquina.codigo,
            "usuario_id": 9999,
            "descripcion": "Reporte de usuario A",
            "turno": "Mañana",
            "prioridad": "MEDIA",
        },
        headers=_headers(tokens["OPERARIO"]),
    )
    r_inc_b = client.post(
        "/api/v1/incidencias",
        json={
            "maquina_codigo": maquina.codigo,
            "usuario_id": 1,
            "descripcion": "Reporte de usuario B",
            "turno": "Tarde",
            "prioridad": "ALTA",
        },
        headers=_headers(tokens["OPERARIO_B"]),
    )
    assert r_inc_a.status_code == 201
    assert r_inc_b.status_code == 201
    assert r_inc_a.json()["usuario_reportante_id"] == usuarios["OPERARIO"].id
    assert r_inc_b.json()["usuario_reportante_id"] == usuarios["OPERARIO_B"].id
    assert (
        r_inc_a.json()["usuario_reportante_id"]
        != r_inc_b.json()["usuario_reportante_id"]
    )

    for urg in ("normal", "urgente"):
        r_ped = client.post(
            "/api/v1/pedidos-compra",
            json={
                "repuesto_id": repuesto.id,
                "cantidad": 2,
                "prioridad": urg,
                "justificacion": f"Prueba {urg}",
                "solicitante": "Impostor",
            },
            headers=_headers(tokens["MANTENIMIENTO"]),
        )
        assert r_ped.status_code == 201
        assert r_ped.json()["prioridad"] == urg
        assert r_ped.json()["solicitante"] == "Carlos Tecnico (MANTENIMIENTO)"

    r_bad = client.post(
        "/api/v1/pedidos-compra",
        json={
            "repuesto_id": repuesto.id,
            "cantidad": 2,
            "prioridad": "prioridad_no_canonica",
            "justificacion": "Debe fallar",
        },
        headers=_headers(tokens["MANTENIMIENTO"]),
    )
    assert r_bad.status_code == 422

    for origen in ("http://192.168.1.50:5173", "https://192.168.1.50:5173"):
        preflight = client.options(
            "/api/v1/repuestos",
            headers={
                "Origin": origen,
                "Access-Control-Request-Method": "GET",
            },
        )
        assert preflight.status_code == 200
        assert preflight.headers.get("access-control-allow-origin") == origen
