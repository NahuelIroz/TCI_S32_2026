# Suites de pruebas del backend

Las pruebas están clasificadas por alcance y tipo de evidencia para distinguir claramente tests unitarios, integración HTTP/DB y concurrencia real en PostgreSQL.

## Estructura

| Directorio | Tipo | Cantidad | Qué valida |
|---|---|---|---|
| `tests/unit/` | **Unitarios puros** (sin HTTP ni DB; repositorios falsos/mocks y notificador espía) | **204 tests** | Cobertura completa por módulo: `test_auth_y_seguridad_unit.py`, `test_incidencias_y_fotos_unit.py`, `test_repuestos_unit.py`, `test_movimientos_stock_unit.py`, `test_pedidos_compra_unit.py`, `test_reservas_y_rn10_unit.py`, `test_maquinas_y_bom_unit.py`, `test_tareas_y_scanner_unit.py`, `test_estadisticas_y_notificaciones_unit.py` y `test_tablero_gerencia.py`. |
| `tests/integration/` | **Integración HTTP + DB** (`FastAPI TestClient` + SQLite en memoria) | **12 tests** | `test_api_criterios_aceptacion.py`: NI-01 a NI-06 completos por HTTP con verificación de persistencia y rollback. |
| `tests/postgres/` | **PostgreSQL real y concurrencia** (`SELECT ... FOR UPDATE` y transacciones reales) | **4 tests** | `test_concurrencia_postgres.py`: última unidad en consumo, doble ejecución concurrente RN-10, doble recepción concurrente de compra y rollback transaccional real en PostgreSQL. |

## Comandos de ejecución

Desde `Farmacia/backend`:

```bash
# Unitarios puros (204 tests)
uv run pytest tests/unit -v

# Integración HTTP + DB (12 tests)
uv run pytest tests/integration -v

# Concurrencia y transacciones reales contra PostgreSQL (4 tests, requiere DB activa)
TEST_POSTGRES_URL="postgresql+psycopg://farmacia:farmacia_dev@localhost:5433/farmacia_db" uv run pytest tests/postgres -v

# Toda la suite
uv run pytest -v
```
