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


def _seed_datos_base(session: Session) -> dict:
    usuarios = {
        "OPERARIO": Usuario(
            username="operario_test",
            nombre="Juan Operario",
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
        minimo=4,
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
        titulo="Inspección preventiva",
        descripcion="Chequeo general",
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

    tokens = {
        rol: _token_para(u)
        for rol, u in usuarios.items()
    }

    return {
        "usuarios": usuarios,
        "tokens": tokens,
        "maquina": maquina,
        "repuesto": repuesto,
        "incidencia": incidencia,
        "tarea": tarea,
    }


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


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
            )

        resp_401 = client.request(method, url, json=payload)
        assert resp_401.status_code == 401, f"{method} {url} sin token debe dar 401"

        resp_403 = client.request(
            method, url, json=payload, headers=_headers(tokens[rol_prohibido])
        )
        assert resp_403.status_code == 403, f"{method} {url} rol {rol_prohibido} debe dar 403"

        with Session(engine) as s:
            snapshot_despues_rechazo = (
                len(s.exec(select(Incidencia)).all()),
                len(s.exec(select(Maquina)).all()),
                len(s.exec(select(Repuesto)).all()),
                len(s.exec(select(MovimientoStock)).all()),
                len(s.exec(select(PedidoCompra)).all()),
                len(s.exec(select(ReservaRepuesto)).all()),
                s.get(Repuesto, repuesto.id).disponible,
                s.get(Notificacion, noti_id).leido,
            )

        assert snapshot_despues_rechazo == snapshot_antes, (
            f"Rechazo 401/403 en {method} {url} modificó la DB"
        )

        resp_ok = client.request(
            method, url, json=payload, headers=_headers(tokens[rol_permitido])
        )
        assert resp_ok.status_code == expected_ok, (
            f"{method} {url} con {rol_permitido} falló: {resp_ok.status_code} {resp_ok.text}"
        )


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

    r_mant_triage = client.patch(
        f"/api/v1/incidencias/{inc_id}/estado",
        json={"estado": "EN_TRIAGE"},
        headers=_headers(tokens["MANTENIMIENTO"]),
    )
    assert r_mant_triage.status_code == 403

    r_enc_triage = client.patch(
        f"/api/v1/incidencias/{inc_id}/estado",
        json={"estado": "EN_TRIAGE"},
        headers=_headers(tokens["ENCARGADO"]),
    )
    assert r_enc_triage.status_code == 200

    r_enc_reparacion = client.patch(
        f"/api/v1/incidencias/{inc_id}/estado",
        json={"estado": "EN_REPARACION"},
        headers=_headers(tokens["ENCARGADO"]),
    )
    assert r_enc_reparacion.status_code == 403

    r_mant_rep = client.patch(
        f"/api/v1/incidencias/{inc_id}/estado",
        json={"estado": "EN_REPARACION"},
        headers=_headers(tokens["MANTENIMIENTO"]),
    )
    assert r_mant_rep.status_code == 200

    r_mant_res = client.patch(
        f"/api/v1/incidencias/{inc_id}/estado",
        json={"estado": "RESUELTA"},
        headers=_headers(tokens["MANTENIMIENTO"]),
    )
    assert r_mant_res.status_code == 200

    with Session(engine) as s:
        avisos = s.exec(
            select(Notificacion).where(
                Notificacion.tipo == TipoNotificacion.INFORME_RESOLUCION
            )
        ).all()
        assert len(avisos) >= 1


def test_ni02_gerencia_solo_consulta_y_transiciones_compra_unificadas(entorno):
    client, engine, datos = entorno
    tokens = datos["tokens"]
    repuesto = datos["repuesto"]

    creado = client.post(
        "/api/v1/pedidos-compra",
        json={
            "repuesto_id": repuesto.id,
            "cantidad": 8,
            "prioridad": "urgente",
            "justificacion": "Necesidad urgente en línea A",
        },
        headers=_headers(tokens["MANTENIMIENTO"]),
    )
    assert creado.status_code == 201
    pedido_id = creado.json()["id"]

    r_bypass_gerencia = client.patch(
        f"/api/v1/pedidos-compra/{pedido_id}/decision-gerencia",
        json={"estado": "Aprobado"},
        headers=_headers(tokens["GERENCIA"]),
    )
    assert r_bypass_gerencia.status_code in (404, 405)

    r_bypass_lote = client.patch(
        "/api/v1/pedidos-compra/aprobar-pendientes",
        headers=_headers(tokens["GERENCIA"]),
    )
    assert r_bypass_lote.status_code in (404, 405)

    r_gerencia_estado = client.patch(
        f"/api/v1/pedidos-compra/{pedido_id}/estado",
        json={"estado": "Aprobado"},
        headers=_headers(tokens["GERENCIA"]),
    )
    assert r_gerencia_estado.status_code == 403

    r_gerencia_get = client.get(
        "/api/v1/pedidos-compra",
        headers=_headers(tokens["GERENCIA"]),
    )
    assert r_gerencia_get.status_code == 200

    r_salto_invalido = client.patch(
        f"/api/v1/pedidos-compra/{pedido_id}/estado",
        json={"estado": "Aprobado"},
        headers=_headers(tokens["ENCARGADO"]),
    )
    assert r_salto_invalido.status_code == 409

    r_a_cotizacion = client.patch(
        f"/api/v1/pedidos-compra/{pedido_id}/estado",
        json={"estado": "En cotización"},
        headers=_headers(tokens["ENCARGADO"]),
    )
    assert r_a_cotizacion.status_code == 200

    r_aprobar_sin_cotizacion = client.patch(
        f"/api/v1/pedidos-compra/{pedido_id}/estado",
        json={"estado": "Aprobado"},
        headers=_headers(tokens["ENCARGADO"]),
    )
    assert r_aprobar_sin_cotizacion.status_code == 409

    r_cotizar_encargado = client.patch(
        f"/api/v1/pedidos-compra/{pedido_id}/cotizacion",
        json={"proveedor": "SKF Argentina", "monto_estimado": 125000},
        headers=_headers(tokens["ENCARGADO"]),
    )
    assert r_cotizar_encargado.status_code == 403

    r_cotizar = client.patch(
        f"/api/v1/pedidos-compra/{pedido_id}/cotizacion",
        json={"proveedor": "SKF Argentina", "monto_estimado": 125000},
        headers=_headers(tokens["MANTENIMIENTO"]),
    )
    assert r_cotizar.status_code == 200

    r_aprobar_ok = client.patch(
        f"/api/v1/pedidos-compra/{pedido_id}/estado",
        json={"estado": "Aprobado"},
        headers=_headers(tokens["ENCARGADO"]),
    )
    assert r_aprobar_ok.status_code == 200
    assert r_aprobar_ok.json()["estado"] == EstadoPedido.APROBADO.value


def test_ni03_reservas_persistidas_liberacion_rn05_y_ejecucion_rn10(entorno):
    client, engine, datos = entorno
    tokens = datos["tokens"]
    repuesto = datos["repuesto"]
    incidencia = datos["incidencia"]
    maquina = datos["maquina"]

    r_res = client.post(
        "/api/v1/reservas",
        json={
            "repuesto_id": repuesto.id,
            "cantidad": 6,
            "maquina": maquina.nombre,
            "fecha_programada": "2026-12-22",
            "motivo": "Mantenimiento preventivo anual",
        },
        headers=_headers(tokens["MANTENIMIENTO"]),
    )
    assert r_res.status_code == 201
    reserva_id = r_res.json()["id"]

    r_rep = client.get(f"/api/v1/repuestos/{repuesto.id}")
    assert r_rep.status_code == 200
    assert r_rep.json()["disponible"] == 10
    assert r_rep.json()["reservado"] == 6
    assert r_rep.json()["disponible_libre"] == 4

    r_consumo_bloqueado = client.post(
        f"/api/v1/repuestos/{repuesto.id}/consumos",
        json={
            "incidencia_id": incidencia.id,
            "cantidad": 5,
            "maquina": maquina.nombre,
            "orden_trabajo": "OT-BLOQ",
            "motivo": "Intento usar stock reservado",
        },
        headers=_headers(tokens["MANTENIMIENTO"]),
    )
    assert r_consumo_bloqueado.status_code == 409

    r_liberar_mant = client.patch(
        f"/api/v1/reservas/{reserva_id}/liberar",
        json={"motivo_liberacion": "Intento no autorizado"},
        headers=_headers(tokens["MANTENIMIENTO"]),
    )
    assert r_liberar_mant.status_code == 403

    r_liberar_enc = client.patch(
        f"/api/v1/reservas/{reserva_id}/liberar",
        json={"motivo_liberacion": "Emergencia línea crítica"},
        headers=_headers(tokens["ENCARGADO"]),
    )
    assert r_liberar_enc.status_code == 200
    assert r_liberar_enc.json()["estado"] == EstadoReserva.LIBERADA.value
    assert r_liberar_enc.json()["autorizado_por"] == "Marta Encargada (ENCARGADO)"

    with Session(engine) as s:
        avisos_lib = s.exec(
            select(Notificacion).where(
                Notificacion.tipo == TipoNotificacion.LIBERACION_RESERVA
            )
        ).all()
        assert len(avisos_lib) == 1

    r_liberar_rep = client.patch(
        f"/api/v1/reservas/{reserva_id}/liberar",
        json={"motivo_liberacion": "Repetición"},
        headers=_headers(tokens["ENCARGADO"]),
    )
    assert r_liberar_rep.status_code == 409

    with Session(engine) as s:
        avisos_lib_post = s.exec(
            select(Notificacion).where(
                Notificacion.tipo == TipoNotificacion.LIBERACION_RESERVA
            )
        ).all()
        assert len(avisos_lib_post) == 1

    r_res2 = client.post(
        "/api/v1/reservas",
        json={
            "repuesto_id": repuesto.id,
            "cantidad": 4,
            "maquina": maquina.nombre,
            "fecha_programada": "2026-12-23",
            "motivo": "Preventivo rodamientos",
        },
        headers=_headers(tokens["ENCARGADO"]),
    )
    assert r_res2.status_code == 201
    reserva2_id = r_res2.json()["id"]

    r_exec = client.post(
        f"/api/v1/reservas/{reserva2_id}/ejecutar",
        json={"orden_trabajo": "OT-PREV-01", "observaciones": "Ejecutado OK"},
        headers=_headers(tokens["MANTENIMIENTO"]),
    )
    assert r_exec.status_code == 200
    body_exec = r_exec.json()
    assert body_exec["reserva"]["estado"] == EstadoReserva.CONSUMIDA.value
    assert body_exec["stock_anterior"] == 10
    assert body_exec["stock_actual"] == 6
    assert body_exec["stock_disponible_libre"] == 6
    assert body_exec["movimiento_id"] > 0

    r_exec_repetida = client.post(
        f"/api/v1/reservas/{reserva2_id}/ejecutar",
        json={"orden_trabajo": "OT-PREV-01", "observaciones": "Reintento"},
        headers=_headers(tokens["MANTENIMIENTO"]),
    )
    assert r_exec_repetida.status_code == 409

    with Session(engine) as s:
        rep_db = s.get(Repuesto, repuesto.id)
        assert rep_db.disponible == 6
        movs = s.exec(
            select(MovimientoStock).where(
                MovimientoStock.repuesto_id == repuesto.id,
                MovimientoStock.tipo == TipoMovimientoStock.CONSUMO,
            )
        ).all()
        assert len(movs) == 1


def test_ni04_alta_bom_sin_stock_ficticio_entrada_con_movimiento_y_rollback(entorno):
    client, engine, datos = entorno
    tokens = datos["tokens"]

    r_bom = client.post(
        "/api/v1/maquinas/alta-bom",
        json={
            "codigo": "MAQ-BOM-01",
            "nombre": "Estuchadora Automática",
            "tipo": "Estuchadora",
            "sector": "Envasado B",
            "estado": "Operativa",
            "criticidad": "Crítica",
            "responsable": "Carlos Tecnico",
        },
        headers=_headers(tokens["ENCARGADO"]),
    )
    assert r_bom.status_code == 201
    data_bom = r_bom.json()
    assert len(data_bom["repuestos_generados"]) == 3
    for rep_bom in data_bom["repuestos_generados"]:
        assert rep_bom["disponible"] == 0

    rep_bom_id = data_bom["repuestos_generados"][0]["id"]
    with Session(engine) as s:
        assert s.get(Repuesto, rep_bom_id).disponible == 0

    r_ingreso = client.post(
        f"/api/v1/repuestos/{rep_bom_id}/ingresos",
        json={
            "cantidad": 5,
            "remito": "REM-BOM-01",
            "ubicacion": "Estante BOM",
            "proveedor": "Festo",
            "tecnico_delegado": "Carlos Tecnico",
        },
        headers=_headers(tokens["MANTENIMIENTO"]),
    )
    assert r_ingreso.status_code == 201
    assert r_ingreso.json()["stock_actual"] == 5

    with Session(engine) as s:
        movs = s.exec(
            select(MovimientoStock).where(
                MovimientoStock.repuesto_id == rep_bom_id,
                MovimientoStock.tipo == TipoMovimientoStock.INGRESO,
            )
        ).all()
        assert len(movs) == 1
        assert movs[0].cantidad == 5

    r_bom_fallo = client.post(
        "/api/v1/maquinas/alta-bom",
        json={
            "codigo": "MAQ-BOM-FAIL",
            "nombre": "Máquina Que Falla BOM",
            "tipo": "Prensa",
            "sector": "Prensas",
            "estado": "Operativa",
            "repuestos_bom": [
                {
                    "codigo": "SKU-OK-TEMP",
                    "nombre": "Repuesto Temporal",
                    "minimo": 2,
                    "unidad": "unid.",
                    "ubicacion": "Estante X",
                },
                {
                    "codigo": "SKU-OK-TEMP",
                    "nombre": "Duplicado En Mismo BOM Que Fuerza Rollback",
                    "minimo": 2,
                    "unidad": "unid.",
                    "ubicacion": "Estante Y",
                },
            ],
        },
        headers=_headers(tokens["ENCARGADO"]),
    )
    assert r_bom_fallo.status_code == 409

    with Session(engine) as s:
        assert (
            s.exec(select(Maquina).where(Maquina.codigo == "MAQ-BOM-FAIL")).first()
            is None
        )
        assert (
            s.exec(select(Repuesto).where(Repuesto.codigo == "SKU-OK-TEMP")).first()
            is None
        )


def test_ni05_umbral_avisos_y_necesidades_unificados_en_backend(entorno):
    client, engine, datos = entorno
    tokens = datos["tokens"]
    repuesto = datos["repuesto"]
    incidencia = datos["incidencia"]
    maquina = datos["maquina"]

    r_nec_antes = client.get("/api/v1/repuestos/necesidades")
    assert r_nec_antes.status_code == 200
    assert all(
        item["id"] != repuesto.id for item in r_nec_antes.json()["criticos"]
    )

    r_consumo = client.post(
        f"/api/v1/repuestos/{repuesto.id}/consumos",
        json={
            "incidencia_id": incidencia.id,
            "cantidad": 6,
            "maquina": maquina.nombre,
            "orden_trabajo": "OT-UMBRAL",
            "motivo": "Consumo hasta umbral mínimo",
        },
        headers=_headers(tokens["MANTENIMIENTO"]),
    )
    assert r_consumo.status_code == 201
    body = r_consumo.json()
    assert body["stock_actual"] == 4
    assert body["alerta_umbral_emitida"] is True
    assert body["notificacion_umbral_id"] is not None

    r_notis = client.get("/api/v1/notificaciones?tipo=alerta_umbral")
    assert r_notis.status_code == 200
    notis = r_notis.json()
    assert any(n["id"] == body["notificacion_umbral_id"] for n in notis)

    r_nec_despues = client.get("/api/v1/repuestos/necesidades")
    assert r_nec_despues.status_code == 200
    criticos = r_nec_despues.json()["criticos"]
    encontrado = next((c for c in criticos if c["id"] == repuesto.id), None)
    assert encontrado is not None
    assert encontrado["disponible_libre"] == 4
    assert encontrado["minimo"] == 4


def test_ni06_secreto_rotacion_autoria_desde_token_y_urgencia_canonica(entorno):
    client, engine, datos = entorno
    tokens = datos["tokens"]
    usuarios = datos["usuarios"]
    maquina = datos["maquina"]
    repuesto = datos["repuesto"]
    incidencia = datos["incidencia"]

    with patch.dict(os.environ, {"JWT_SECRET": "corto"}, clear=False):
        with pytest.raises(RuntimeError):
            auth_service._obtener_secreto_jwt()

    secreto_viejo = "old-secret-key-for-rotation-validation-32chars"
    secreto_nuevo = "new-secret-key-for-rotation-validation-32chars"
    with patch.dict(
        os.environ,
        {"JWT_SECRET": secreto_viejo, "JWT_SECRET_PREVIOUS": ""},
        clear=False,
    ):
        token_viejo = _token_para(usuarios["ENCARGADO"])

    with patch.dict(
        os.environ,
        {"JWT_SECRET": secreto_nuevo, "JWT_SECRET_PREVIOUS": secreto_viejo},
        clear=False,
    ):
        payload = auth_service.decodificar_token(token_viejo)
        assert payload is not None
        assert payload["sub"] == str(usuarios["ENCARGADO"].id)

    r_inc = client.post(
        "/api/v1/incidencias",
        json={
            "maquina_codigo": maquina.codigo,
            "usuario_id": 9999,
            "descripcion": "Prueba autoría JWT",
            "turno": "Mañana",
            "prioridad": "MEDIA",
        },
        headers=_headers(tokens["OPERARIO"]),
    )
    assert r_inc.status_code == 201
    assert r_inc.json()["usuario_reportante_id"] == usuarios["OPERARIO"].id

    r_ped = client.post(
        "/api/v1/pedidos-compra",
        json={
            "repuesto_id": repuesto.id,
            "cantidad": 3,
            "prioridad": "urgente",
            "justificacion": "Urgencia canónica",
            "solicitante": "Usuario Falso",
        },
        headers=_headers(tokens["MANTENIMIENTO"]),
    )
    assert r_ped.status_code == 201
    assert r_ped.json()["solicitante"] == "Carlos Tecnico (MANTENIMIENTO)"
    assert r_ped.json()["prioridad"] == PrioridadPedido.URGENTE.value

    r_urg_invalida = client.post(
        "/api/v1/pedidos-compra",
        json={
            "repuesto_id": repuesto.id,
            "cantidad": 3,
            "prioridad": "super_mega_urgente",
            "justificacion": "Debe rechazarse",
        },
        headers=_headers(tokens["MANTENIMIENTO"]),
    )
    assert r_urg_invalida.status_code == 422

    r_cons = client.post(
        f"/api/v1/repuestos/{repuesto.id}/consumos",
        json={
            "incidencia_id": incidencia.id,
            "cantidad": 1,
            "maquina": maquina.nombre,
            "orden_trabajo": "OT-AUT",
            "motivo": "Prueba autoría consumo",
            "tecnico": "Impostor",
        },
        headers=_headers(tokens["MANTENIMIENTO"]),
    )
    assert r_cons.status_code == 201
    assert r_cons.json()["movimiento"]["tecnico"] == "Carlos Tecnico (MANTENIMIENTO)"
