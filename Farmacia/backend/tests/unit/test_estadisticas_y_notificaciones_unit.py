from datetime import datetime, timezone
from unittest.mock import MagicMock

from fastapi import HTTPException
import pytest

from app.models.incidencia import EstadoIncidencia, Incidencia, PrioridadIncidencia, Turno
from app.models.maquina import Maquina
from app.models.movimiento_stock import MovimientoStock, TipoMovimientoStock
from app.models.notificacion import Notificacion, TipoNotificacion
from app.models.pedido_compra import EstadoPedido, PedidoCompra
from app.models.repuesto import Repuesto
from app.services.estadistica_service import EstadisticaService
from app.services.notificacion_service import NotificacionService


def _repo_estadisticas(maquinas=(), incidencias=(), repuestos=(), consumos=(), pedidos=()):
    repo = MagicMock()
    repo.obtener_maquinas.return_value = list(maquinas)
    repo.obtener_incidencias.return_value = list(incidencias)
    repo.obtener_repuestos.return_value = list(repuestos)
    repo.obtener_consumos_stock.return_value = list(consumos)
    repo.obtener_pedidos_compra.return_value = list(pedidos)
    return repo


def _notificacion(nid: int = 1, dest_json: str = '["a@planta.com"]', leido: bool = False) -> Notificacion:
    return Notificacion(
        id=nid,
        codigo=f"NOT-{nid:04d}",
        tipo=TipoNotificacion.ALERTA_UMBRAL.value,
        asunto="Alerta",
        destinatarios_json=dest_json,
        cuerpo="Detalle",
        leido=leido,
        fecha=datetime.now(timezone.utc),
    )


def test_estadisticas_sin_maquinas_usa_valores_base():
    svc = EstadisticaService(_repo_estadisticas())
    res = svc.obtener_historicos()
    assert res.metricas.disponibilidad_planta == 85.0
    assert res.metricas.mtbf_horas > 0
    assert len(res.tendencia_semestral) == 6
    assert res.ranking_repuestos == []


def test_estadisticas_calcula_oee_y_mtbf_con_maquinas_reales():
    maqs = [
        Maquina(id=1, codigo="M1", nombre="M1", tipo="T", sector="S", estado="Operativa", oee=80.0, horas_operacion=1000),
        Maquina(id=2, codigo="M2", nombre="M2", tipo="T", sector="S", estado="Operativa", oee=90.0, horas_operacion=2000),
    ]
    svc = EstadisticaService(_repo_estadisticas(maquinas=maqs))
    res = svc.obtener_historicos()
    assert res.metricas.disponibilidad_planta == 85.0
    assert res.metricas.mtbf_horas == round(3000 / 54, 1)


def test_estadisticas_suma_incidencias_en_ultimo_mes_tendencia():
    incs = [
        Incidencia(
            id=1,
            codigo="INC-1",
            maquina_id=1,
            usuario_reportante_id=1,
            descripcion="F1",
            turno=Turno.MANANA,
            prioridad=PrioridadIncidencia.ALTA,
            estado=EstadoIncidencia.REPORTADA,
        ),
        Incidencia(
            id=2,
            codigo="INC-2",
            maquina_id=1,
            usuario_reportante_id=1,
            descripcion="F2",
            turno=Turno.TARDE,
            prioridad=PrioridadIncidencia.MEDIA,
            estado=EstadoIncidencia.REPORTADA,
        ),
    ]
    svc = EstadisticaService(_repo_estadisticas(incidencias=incs))
    res = svc.obtener_historicos()
    assert res.tendencia_semestral[-1].mes == "Octubre"
    assert res.tendencia_semestral[-1].fallas == 6
    assert res.tendencia_semestral[-1].horas_parada == 8.0


def test_estadisticas_ranking_acumula_consumos_pedidos_y_ordena_desc():
    reps = [
        Repuesto(id=1, codigo="SKU-A", nombre="A", disponible=5, minimo=2, unidad="u", ubicacion="A"),
        Repuesto(id=2, codigo="SKU-B", nombre="B", disponible=5, minimo=2, unidad="u", ubicacion="B"),
        Repuesto(id=3, codigo="SKU-CERO", nombre="SinUso", disponible=5, minimo=2, unidad="u", ubicacion="C"),
    ]
    cons = [
        MovimientoStock(id=1, repuesto_id=1, tipo=TipoMovimientoStock.CONSUMO, cantidad=3, motivo="M"),
        MovimientoStock(id=2, repuesto_id=2, tipo=TipoMovimientoStock.CONSUMO, cantidad=12, motivo="M"),
    ]
    peds = [
        PedidoCompra(
            id=1, repuesto_id=1, cantidad=5, prioridad="normal", estado=EstadoPedido.APROBADO,
            justificacion="J", solicitante="S", monto_estimado=50000.0,
        )
    ]
    svc = EstadisticaService(_repo_estadisticas(repuestos=reps, consumos=cons, pedidos=peds))
    res = svc.obtener_historicos()
    assert [r.sku for r in res.ranking_repuestos] == ["SKU-B", "SKU-A"]
    assert res.ranking_repuestos[1].costo_acumulado == 50000.0


def test_estadisticas_costos_por_sector_porcentajes():
    svc = EstadisticaService(_repo_estadisticas())
    res = svc.obtener_historicos()
    assert len(res.costos_por_sector) == 4
    assert sum(c.porcentaje for c in res.costos_por_sector) == 100


def test_estadisticas_ranking_incluye_base_historica_conocida():
    reps = [Repuesto(id=1, codigo="SKU-6204-2R", nombre="Rodamiento", disponible=10, minimo=4, unidad="u", ubicacion="A")]
    svc = EstadisticaService(_repo_estadisticas(repuestos=reps))
    res = svc.obtener_historicos()
    assert res.ranking_repuestos[0].usos == 34
    assert res.ranking_repuestos[0].costo_acumulado == 204000.0


def test_notificacion_destinatarios_json_valido():
    n = _notificacion(dest_json='["uno@planta.com", "dos@planta.com"]')
    assert n.destinatarios == ["uno@planta.com", "dos@planta.com"]


def test_notificacion_destinatarios_json_corrupto_retorna_vacio():
    n = _notificacion(dest_json="{no-es-json")
    assert n.destinatarios == []


def test_notificacion_destinatarios_json_no_lista_retorna_vacio():
    n = _notificacion(dest_json='{"correo": "a@b.com"}')
    assert n.destinatarios == []


def test_notificacion_convertir_a_read():
    svc = NotificacionService()
    dto = svc.convertir_a_read(_notificacion(nid=9, leido=True))
    assert dto.id == 9
    assert dto.tipo == TipoNotificacion.ALERTA_UMBRAL
    assert dto.leido is True


def test_notificacion_emitir_sin_commit_limpia_textos_y_serializa():
    svc = NotificacionService()
    svc.repository = MagicMock()
    svc.repository.crear_sin_commit.side_effect = lambda s, n: n
    creada = svc.emitir_sin_commit(
        session=MagicMock(),
        tipo=TipoNotificacion.SOLICITUD_COMPRA,
        asunto="  Pedido urgente  ",
        destinatarios=["encargado@planta.com"],
        cuerpo="  Detalle completo  ",
        pedido_compra_id=12,
    )
    assert creada.asunto == "Pedido urgente"
    assert creada.cuerpo == "Detalle completo"
    assert creada.destinatarios == ["encargado@planta.com"]
    assert creada.pedido_compra_id == 12


def test_notificacion_listar_con_filtros():
    svc = NotificacionService()
    svc.repository = MagicMock()
    svc.repository.listar.return_value = [_notificacion()]
    res = svc.listar(MagicMock(), tipo=TipoNotificacion.ALERTA_UMBRAL, solo_no_leidas=True)
    assert len(res) == 1
    svc.repository.listar.assert_called_once()


def test_notificacion_marcar_como_leida_404():
    svc = NotificacionService()
    svc.repository = MagicMock()
    svc.repository.obtener_por_id.return_value = None
    with pytest.raises(HTTPException) as ctx:
        svc.marcar_como_leida(MagicMock(), 404)
    assert ctx.value.status_code == 404


def test_notificacion_marcar_como_leida_ok_y_rollback():
    svc = NotificacionService()
    svc.repository = MagicMock()
    n = _notificacion(nid=3, leido=False)
    svc.repository.obtener_por_id.return_value = n
    session = MagicMock()
    dto = svc.marcar_como_leida(session, 3)
    assert dto.leido is True
    session.commit.assert_called_once()

    session_err = MagicMock()
    session_err.commit.side_effect = RuntimeError("fail")
    with pytest.raises(RuntimeError):
        svc.marcar_como_leida(session_err, 3)
    session_err.rollback.assert_called_once()
