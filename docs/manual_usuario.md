# Manual de Usuario Completo — Sistema de Gestión de Mantenimiento y Stock (Pharma)

**Versión del sistema:** `2.0.0`  
**Stack tecnológico:** React + TypeScript + Vite · FastAPI + SQLModel · PostgreSQL 16 · Docker Compose  
**Ámbito:** Planta industrial farmacéutica — Operaciones, Mantenimiento, Depósito de Repuestos, Compras y Control Ejecutivo

---

## Tabla de Contenidos

1. [Propósito, Alcance y Arquitectura del Sistema](#1-propósito-alcance-y-arquitectura-del-sistema)
2. [Glosario y Conceptos Fundamentales del Dominio](#2-glosario-y-conceptos-fundamentales-del-dominio)
3. [Puesta en Marcha Reproducible (`docker compose up --build`)](#3-puesta-en-marcha-reproducible-docker-compose-up---build)
4. [Acceso al Sistema, Credenciales Demo y Navegación](#4-acceso-al-sistema-credenciales-demo-y-navegación)
5. [Roles y Matriz Completa de Permisos](#5-roles-y-matriz-completa-de-permisos)
6. [Guía Detallada — Rol: Operario de Planta (`OPERARIO`)](#6-guía-detallada--rol-operario-de-planta-operario)
7. [Guía Detallada — Rol: Empleado de Mantenimiento (`MANTENIMIENTO`)](#7-guía-detallada--rol-empleado-de-mantenimiento-mantenimiento)
8. [Guía Detallada — Rol: Encargado de Mantenimiento (`ENCARGADO`)](#8-guía-detallada--rol-encargado-de-mantenimiento-encargado)
9. [Guía Detallada — Rol: Gerencia / Administración (`GERENCIA`)](#9-guía-detallada--rol-gerencia--administración-gerencia)
10. [Flujos Integrados de Punta a Punta (Guía Operativa y de Demo)](#10-flujos-integrados-de-punta-a-punta-guía-operativa-y-de-demo)
11. [Reglas de Negocio (RN-01 a RN-10), Máquinas de Estado y Casos Borde](#11-reglas-de-negocio-rn-01-a-rn-10-máquinas-de-estado-y-casos-borde)
12. [Acceso desde Celulares y Tablets en Planta (Red Wi-Fi, HTTPS y Lector QR)](#12-acceso-desde-celulares-y-tablets-en-planta-red-wi-fi-https-y-lector-qr)
13. [Referencia Rápida de Endpoints API y Suites de Verificación](#13-referencia-rápida-de-endpoints-api-y-suites-de-verificación)
14. [Limitaciones Conocidas y Consideraciones para Producción](#14-limitaciones-conocidas-y-consideraciones-para-producción)
15. [Resolución de Problemas Frecuentes (Troubleshooting)](#15-resolución-de-problemas-frecuentes-troubleshooting)
16. [Changelog](#16-changelog)

---

## 1. Propósito, Alcance y Arquitectura del Sistema

### 1.1. Propósito
El **Sistema de Gestión de Mantenimiento y Stock (Pharma)** tiene como objetivo digitalizar, controlar y auditar integralmente el ciclo operativo de mantenimiento industrial y almacén de repuestos en una planta farmacéutica.

El sistema elimina la gestión informal por planillas o avisos aislados y garantiza que:
* Toda falla en línea de producción quede registrada con autoría auténtica, trazabilidad de estados y evidencia fotográfica.
* El stock del depósito refleje existencias reales respaldadas por movimientos inmutables (`INGRESO` / `CONSUMO`), sin unidades ficticias.
* Los repuestos reservados para mantenimiento preventivo queden protegidos frente a consumos correctivos imprevistos, y su consumo preventivo ocurra de manera atómica.
* Las alertas de umbral mínimo y las necesidades de compra se calculen desde una **fuente única de verdad en PostgreSQL**, compartida entre la interfaz web (PC y Mobile) y cualquier consulta directa a la API.
* La segregación de funciones se haga cumplir en el servidor (backend), impidiendo que usuarios no autenticados o con roles sin permiso alteren inventario, incidencias o compras.

### 1.2. Alcance funcional
El sistema cubre los siguientes módulos operativos:
1. **Autenticación y Control de Acceso (RBAC + JWT):** Inicio de sesión con contraseñas hasheadas (`bcrypt`), emisión de JWT con vencimiento de 8 horas, rotación de secretos sin interrupción (`JWT_SECRET_PREVIOUS`) y verificación de rol en todas las escrituras.
2. **Incidencias de Planta y Evidencias Fotográficas:** Reporte por operarios, adjunto de hasta 5 fotos (`JPG`/`PNG`/`WebP`), triage y cierre por Encargado, reparación por Mantenimiento.
3. **Almacén, Stock y Trazabilidad:** Catálogo maestro de repuestos, cálculo en tiempo real de stock disponible libre, ingresos por remito, consumos asociados a incidencias en reparación e historial cronológico por repuesto.
4. **Reservas Preventivas (RN-05) y Ejecución Atómica (RN-10):** Persistencia de reservas en PostgreSQL, vinculación con tareas preventivas, liberación exclusiva del Encargado con aviso inmediato y ejecución atómica con bloqueo de fila (`SELECT ... FOR UPDATE`).
5. **Necesidades de Reposición y Circuito de Compras (RN-02, RN-03, RN-04, RN-08):** Vista derivada de faltantes en tiempo real, solicitudes con urgencia canónica (`normal` / `urgente`), cotización obligatoria por Mantenimiento, aprobación exclusiva del Encargado y recepciones parciales o totales.
6. **Parque de Máquinas y Alta con BOM (RN-07):** Catálogo de equipos con telemetría y alta atómica de nueva maquinaria generando su lista de repuestos críticos con existencia inicial `0`.
7. **Tareas y Mantenimientos Planificados:** Delegación de trabajos preventivos, correctivos y predictivos, seguimiento de avance `0%–100%` y disparo automático de RN-10 al completar al 100%.
8. **Buzón de Notificaciones Persistido (RN-09):** Registro transaccional en base de datos de todos los eventos relevantes del dominio.
9. **Lector QR / Códigos de Barras:** Identificación instantánea de repuestos y máquinas desde cámara en vivo (PC/HTTPS), fotografía en móvil HTTP o simulador de pruebas.
10. **Control Ejecutivo de Gerencia (Solo Consulta):** Tablero de disponibilidad y OEE, auditoría de incidencias y preventivos, telemetría de máquinas, estadísticas históricas (`MTBF`, `MTTR`, tasa de averías, costos por sector) y seguimiento presupuestario de compras en modo solo lectura.

### 1.3. Arquitectura general

```mermaid
flowchart LR
    subgraph Clientes["Clientes Web (PC 1366x850 y Mobile 390x844)"]
        UI["SPA React + TypeScript"]
    end

    subgraph Frontend["Contenedor farmacia_frontend (:5173)"]
        VITE["Vite Server + Proxy (/api y /uploads)"]
    end

    subgraph Backend["Contenedor farmacia_backend (:8000)"]
        AUTH["Guards JWT + RBAC"]
        CTRL["Controllers REST (/api/v1/...)"]
        SVC["Services (Transacciones y Reglas RN-01..RN-10)"]
        REPO["Repositories (SQLModel + SELECT FOR UPDATE)"]
    end

    subgraph Persistencia["Contenedor farmacia_db (:5433 -> 5432)"]
        PG[("PostgreSQL 16 (farmacia_db)")]
        VOL[("Volumen incidencias_fotos")]
    end

    UI --> VITE
    VITE --> AUTH
    AUTH --> CTRL
    CTRL --> SVC
    SVC --> REPO
    REPO --> PG
    SVC --> VOL
```

---

## 2. Glosario y Conceptos Fundamentales del Dominio

Antes de operar el sistema, es fundamental comprender los conceptos que rigen el comportamiento de todas las pantallas:

* **Stock Físico (`disponible`):** Cantidad total de unidades físicamente alojadas en las estanterías del depósito. Solo cambia mediante un `MovimientoStock` confirmado (`INGRESO` o `CONSUMO`).
* **Stock Reservado (`reservado`):** Suma de unidades comprometidas en reservas cuyo estado actual es **`Activa`**. Estas piezas siguen estando físicamente en el estante, pero están apartadas para un mantenimiento preventivo planificado.
* **Stock Disponible Libre (`disponible_libre`):** Unidades efectivamente utilizables para reparaciones correctivas o nuevas reservas:

$$\text{Stock disponible libre} = \max\bigl(0,\; \text{Stock físico} - \text{Stock reservado activo}\bigr)$$

* **Umbral Mínimo (`minimo`):** Nivel mínimo de seguridad configurado para cada repuesto. Cuando `disponible_libre <= minimo`, el repuesto entra en condición de reposición y el servidor dispara una alerta **RN-02**.
* **Semáforo de Stock:** Se calcula siempre sobre el **Stock Disponible Libre** (no sobre el stock físico bruto):
  * **Disponible (verde):** `disponible_libre > minimo`.
  * **Stock Bajo (amarillo):** `0 < disponible_libre <= minimo`.
  * **Agotado (rojo):** `disponible_libre == 0` (incluso si quedan unidades físicas totalmente reservadas).
* **BOM (Bill of Materials / Lista de Repuestos Críticos):** Conjunto de piezas clave asociadas a una máquina nueva al darla de alta (RN-07). Define la **necesidad y umbral mínimo** a custodiar, iniciando siempre con **`disponible = 0`** hasta que exista una compra/ingreso físico real.
* **Vista Derivada de Necesidades (`/api/v1/repuestos/necesidades`):** Lista calculada dinámicamente desde los datos actuales de PostgreSQL (repuestos, reservas activas y pedidos en trámite). No se duplica en tablas paralelas ni depende de datos simulados en el navegador.
* **Urgencia Canónica:** En pedidos de compra existen únicamente dos valores canónicos oficiales: **`normal`** (reposición estándar o preventiva) y **`urgente`** (parada de máquina o riesgo inminente de detención).
* **Autoría Verificada por JWT:** Cada acción de escritura extrae al autor (`usuario_reportante_id`, `solicitante`, `tecnico`, `autorizado_por`, `ejecutado_por`) directamente del token JWT validado en servidor. Ningún cliente puede suplantar a otro usuario enviando campos alterados.
* **Baja Lógica (`activo = false`):** Máquinas y repuestos nunca se borran físicamente para preservar la trazabilidad histórica de incidencias, movimientos y compras.
* **Indicadores de Confiabilidad Industrial:**
  * **OEE (Overall Equipment Effectiveness):** Eficiencia global de los equipos en porcentaje (`0%–100%`).
  * **MTBF (Mean Time Between Failures):** Tiempo medio operativo transcurrido entre fallas (en horas).
  * **MTTR (Mean Time To Repair):** Tiempo medio invertido en reparar una falla (en horas).

---

## 3. Puesta en Marcha Reproducible (`docker compose up --build`)

### 3.1. Requisitos previos
* **Docker Engine** y **Docker Compose v2** instalados y en ejecución.
* Puertos libres en la máquina anfitriona:
  * `5173` — Frontend React + Vite.
  * `8000` — API FastAPI.
  * `5433` — PostgreSQL 16 (mapeado a `5432` interno para evitar colisiones con instalaciones locales de PostgreSQL).

### 3.2. Configuración de variables de entorno (obligatoria en instalación limpia)
Por seguridad (NI-06), ningún archivo `.env` con secretos está versionado en Git. El repositorio provee plantillas `.env.example` que debés copiar antes del primer arranque:

```bash
cd Farmacia
cp backend/.env.example backend/.env
cp mi-primera-spa/.env.example mi-primera-spa/.env
```

#### Variables de `Farmacia/backend/.env`

| Variable | Obligatoria | Ejemplo / Valor | Función |
|---|:---:|---|---|
| `DATABASE_URL` | Sí | `postgresql+psycopg://farmacia:farmacia_dev@db:5432/farmacia_db` | Cadena de conexión a PostgreSQL (en Docker Compose apunta al servicio `db`). |
| `JWT_SECRET` | **Sí (≥ 32 chars)** | `<clave-aleatoria-hex-de-64-caracteres>` | Clave simétrica HS256 para firmar y verificar tokens. **Si falta o tiene menos de 32 caracteres, el backend rechaza iniciar.** |
| `JWT_SECRET_PREVIOUS` | No | *(vacío en operación normal)* | Clave anterior aceptada temporalmente solo para verificación durante una rotación sin caída de sesiones. |
| `CORS_ORIGINS` | No | `http://localhost:5173,http://127.0.0.1:5173,https://localhost:5173` | Lista de orígenes explícitos autorizados por CORS. |
| `CORS_ORIGIN_REGEX` | No | `^https?://(localhost\|127\.0\.0\.1\|10\.\d+\.\d+\.\d+\|172\.(1[6-9]\|2\d\|3[0-1])\.\d+\.\d+\|192\.168\.\d+\.\d+)(:\d+)?$` | Expresión regular que habilita acceso desde celulares/tablets en redes LAN HTTP o HTTPS. |

Podés generar un `JWT_SECRET` criptográficamente seguro con:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

#### Variables de `Farmacia/mi-primera-spa/.env`

| Variable | Valor recomendado | Función |
|---|---|---|
| `VITE_API_URL` | *(vacío)* | Al quedar vacío, el frontend realiza llamadas relativas (`/api/...` y `/uploads/...`) resueltas por el proxy de Vite, funcionando tanto en `localhost` como desde cualquier celular en LAN. |
| `VITE_PROXY_TARGET` | `http://backend:8000` (en Docker) o `http://localhost:8000` (local) | Destino interno del proxy de Vite. |
| `VITE_HTTPS` | `false` (o `true` con certificados) | Activa HTTPS en Vite para habilitar cámara en vivo en dispositivos móviles por red local. |
| `VITE_SSL_KEY` / `VITE_SSL_CERT` | Rutas a `.key` y `.crt` | Certificados TLS utilizados cuando `VITE_HTTPS=true`. |

### 3.3. Construcción y arranque del stack

Desde el directorio `Farmacia`:

```bash
docker compose up --build
```

Para ejecutarlo en segundo plano:

```bash
docker compose up -d --build
```

#### Qué ocurre automáticamente al arrancar con una base de datos vacía
1. Se levanta **PostgreSQL 16** (`farmacia_db`) y se espera su `healthcheck` (`pg_isready`).
2. Al iniciar **FastAPI** (`farmacia_backend`), el evento `lifespan`:
   * Crea todas las tablas del modelo (`usuarios`, `maquinas`, `repuestos`, `incidencias`, `fotos_incidencia`, `movimientos_stock`, `pedidos_compra`, `tareas`, `reservas_repuesto`, `notificaciones`).
   * Ejecuta migraciones defensivas idempotentes (`ALTER TABLE ... ADD COLUMN IF NOT EXISTS` y normalización de `pedidos_compra.prioridad` a `normal`/`urgente`).
   * Carga datos semilla iniciales únicamente si las tablas están vacías (5 usuarios, 6 máquinas, 4 repuestos base con sus `MovimientoStock(INGRESO)` iniciales trazados, 4 tareas, pedidos de compra y 3 reservas).
3. Se levanta **Vite** (`farmacia_frontend`) escuchando en `0.0.0.0:5173`, accesible desde la PC y desde la red local.

### 3.4. Verificación de salud y comandos útiles

```bash
# Verificar estado de contenedores
docker compose ps

# Verificar backend directo
curl http://localhost:8000/api/health
# Esperado: {"status":"ok","service":"Farmacia API","database":"conectada"}

# Verificar proxy de mismo origen a través del frontend
curl http://localhost:5173/api/health

# Verificar rechazo anónimo (NI-01)
curl -i -X POST http://localhost:8000/api/v1/repuestos -H "Content-Type: application/json" -d '{}'
# Esperado: HTTP/1.1 401 Unauthorized

# Reiniciar limpio con base de datos completamente vacía (borra volúmenes)
docker compose down -v && docker compose up --build

# Ver logs en tiempo real
docker compose logs -f backend frontend
```

### 3.5. Procedimiento de rotación de `JWT_SECRET` sin corte de sesiones
1. Copiá el valor actual de `JWT_SECRET` en `JWT_SECRET_PREVIOUS` dentro de `backend/.env`.
2. Generá una nueva clave de 64 caracteres hex y asignala a `JWT_SECRET`.
3. Recreá el backend (`docker compose up -d --force-recreate backend`).
4. Durante las siguientes 8 horas, los nuevos logins se firmarán con la clave nueva mientras los tokens previos siguen siendo aceptados vía `JWT_SECRET_PREVIOUS`. Luego podés vaciar `JWT_SECRET_PREVIOUS`.

---

## 4. Acceso al Sistema, Credenciales Demo y Navegación

### 4.1. Inicio de sesión
1. Abrí el navegador en **`http://localhost:5173`**.
2. Ingresá tu **Usuario** (sin distinguir mayúsculas/minúsculas) y **Contraseña**.
3. Presioná **Iniciar Sesión**.

| Vista PC (`1366×850`) | Vista Mobile (`390×844`) |
| :---: | :---: |
| ![Login PC](capturas/01_login_pc.png) | ![Login Mobile](capturas/01_login_mobile.png) |

### 4.2. Credenciales Demo (Datos Semilla)

| Rol | Usuario | Contraseña | Nombre mostrado | Perfil operativo |
|---|---|---|---|---|
| **Operario de Planta** | `operario` | `1234` | Juan Operario | Reporte de fallas en planta con fotos, seguimiento de incidencias propias y escaneo QR. |
| **Empleado de Mantenimiento** | `mantenimiento` | `1234` | Carlos Mantenimiento | Ejecución de tareas (RN-10), consumo de repuestos (RN-01), recepciones (RN-08), pedidos de compra, cotizaciones, incidencias y QR. |
| **Encargado de Mantenimiento** | `encargado` | `1234` | Marta Encargada | Gestión integral de compras, recepciones, catálogos de máquinas y repuestos, alta BOM (RN-07), tareas, triage/cierre de incidencias y liberación de reservas (RN-05). |
| **Gerencia / Administración** | `gerencia` | `1234` | Roberto Gerente | **Solo consulta:** tablero ejecutivo, incidencias y preventivos, telemetría de máquinas, estadísticas históricas y seguimiento de compras. |
| **Gerencia (cuenta adicional)** | `pepe` | `1234` | Pepe Gerente | Mismo alcance **solo consulta** que `gerencia`. |

### 4.3. Navegación y barra superior (Navbar)
Una vez autenticado, el sistema presenta:
* **Logo `+ Pharma` (izquierda):** Regresa en cualquier momento al panel principal (**Inicio**).
* **Menús desplegables por módulo:** Agrupados automáticamente según los permisos del rol (`Incidencias`, `Stock`, `Compras`, `Equipos`, `Tareas`, `Seguimiento`). En dispositivos móviles se colapsan en un menú hamburguesa (`☰`).
* **Menú de Perfil (derecha):** Muestra tus iniciales, nombre, rol y turno, junto al botón **Cerrar sesión** (con diálogo de confirmación). Al cerrar sesión se elimina el token JWT del navegador.

---

## 5. Roles y Matriz Completa de Permisos

La seguridad del sistema se aplica en **doble capa**: el frontend adapta el menú y oculta controles no habilitados, pero **el backend aplica la autorización real** en cada endpoint mediante `requerir_roles(...)`. Un usuario que llame directamente a la API fuera de su rol siempre recibe `403 Forbidden` sin alterar la base de datos.

| Módulo / Acción | Endpoint Backend | `OPERARIO` | `MANTENIMIENTO` | `ENCARGADO` | `GERENCIA` |
|---|---|:---:|:---:|:---:|:---:|
| Reportar incidencia | `POST /api/v1/incidencias` | **Sí (201)** | 403 | 403 | 403 |
| Adjuntar fotos a incidencia | `POST /api/v1/incidencias/{id}/fotos` | **Sí (201)** | **Sí (201)** | **Sí (201)** | 403 |
| Pasar incidencia a `EN_TRIAGE` / `RECHAZADA` / `CERRADA` | `PATCH /api/v1/incidencias/{id}/estado` | 403 | 403 | **Sí (200)** | 403 |
| Pasar incidencia a `EN_REPARACION` / `RESUELTA` | `PATCH /api/v1/incidencias/{id}/estado` | 403 | **Sí (200)** | 403 | 403 |
| Consultar incidencias y fotos | `GET /api/v1/incidencias`, `GET .../fotos` | Sí | Sí | Sí | Sí |
| Resolver código QR (repuesto / máquina) | `GET /api/v1/scanner/{codigo}` | Sí | Sí | Sí | Sí |
| Consultar stock, movimientos y necesidades | `GET /api/v1/repuestos`, `.../necesidades` | Sí | Sí | Sí | Sí |
| Alta / edición / baja lógica de repuestos | `POST`/`PATCH /api/v1/repuestos...` | 403 | 403 | **Sí** | 403 |
| Ingresar stock o recibir compra aprobada | `POST .../ingresos`, `POST .../recepciones` | 403 | **Sí (201)** | **Sí (201)** | 403 |
| Consumir repuestos en reparación (RN-01) | `POST /api/v1/repuestos/{id}/consumos` | 403 | **Sí (201)** | **Sí (201)** | 403 |
| Crear pedido de compra (RN-04) | `POST /api/v1/pedidos-compra` | 403 | **Sí (201)** | **Sí (201)** | 403 |
| Cargar cotización (proveedor + monto) | `PATCH /api/v1/pedidos-compra/{id}/cotizacion` | 403 | **Sí (200)** | 403 | 403 |
| Cambiar estado de compra (`Cotización`/`Aprobado`/`Rechazado`) | `PATCH /api/v1/pedidos-compra/{id}/estado` | 403 | 403 | **Sí (200)** | **403** |
| Consultar pedidos de compra | `GET /api/v1/pedidos-compra` | Sí | Sí | Sí | **Sí (solo lectura)** |
| Crear reserva / Ejecutar preventivo (RN-10) | `POST /api/v1/reservas`, `POST .../ejecutar` | 403 | **Sí** | **Sí** | 403 |
| Liberar reserva activa (RN-05) | `PATCH /api/v1/reservas/{id}/liberar` | 403 | 403 | **Sí (exclusivo)** | 403 |
| Crear y delegar tareas | `POST /api/v1/tareas` | 403 | 403 | **Sí (201)** | 403 |
| Actualizar progreso de tareas (dispara RN-10 al 100%) | `PATCH /api/v1/tareas/{id}/progreso` | 403 | Propias | Todas | 403 |
| Alta / edición / baja de máquinas y Alta BOM (RN-07) | `POST`/`PATCH /api/v1/maquinas...` | 403 | 403 | **Sí** | 403 |
| Consultar tablero ejecutivo y estadísticas | `GET /api/v1/tablero/resumen`, `GET /api/v1/estadisticas/historicos` | 403 | 403 | 403 | **Sí (200)** |
| Consultar buzón de notificaciones | `GET /api/v1/notificaciones` | Sí | Sí | Sí | Sí |
| Marcar notificación como leída | `PATCH /api/v1/notificaciones/{id}/leer` | **Sí (200)** | **Sí (200)** | **Sí (200)** | **403** |

---

## 6. Guía Detallada — Rol: Operario de Planta (`OPERARIO`)

El operario es el punto de entrada de detección temprana en las líneas de producción y envasado. Al iniciar sesión (`operario` / `1234`), accede a su panel principal con sus 3 acciones habilitadas:

| Vista PC (`1366×850`) | Vista Mobile (`390×844`) |
| :---: | :---: |
| ![Operario Home PC](capturas/02_operario_home_pc.png) | ![Operario Home Mobile](capturas/02_operario_home_mobile.png) |

---

### CU-01 — Reportar incidencia con evidencia fotográfica
* **Ruta en interfaz:** Inicio → **Reportar incidencia** (o Navbar → **Incidencias → Reportar incidencia**).
* **Objetivo:** Documentar una anomalía, rotura o parada en cualquier equipo activo de la planta.

| Vista PC (`1366×850`) | Vista Mobile (`390×844`) |
| :---: | :---: |
| ![Reportar Incidencia PC](capturas/03_operario_reportar_incidencia_pc.png) | ![Reportar Incidencia Mobile](capturas/03_operario_reportar_incidencia_mobile.png) |

#### Campos del formulario y validaciones

| Campo | Obligatorio | Valores / Restricciones |
|---|:---:|---|
| **Máquina / Equipo** | Sí | Selector cargado en tiempo real desde `GET /api/v1/maquinas` (solo máquinas activas). |
| **Turno** | Sí | `Mañana`, `Tarde` o `Noche`. |
| **Prioridad** | Sí | `BAJA`, `MEDIA`, `ALTA` o `CRITICA`. |
| **Descripción** | Sí | Texto libre no vacío detallando el síntoma observado. |
| **Fotos** | No | Hasta **5 archivos** por incidencia; máximo **5 MB** cada archivo; formatos verificados con Pillow: **JPG, PNG o WebP**. |

#### Paso a paso
1. Seleccioná la **Máquina / Equipo** afectada.
2. Elegí el **Turno** y la **Prioridad** correspondiente.
3. Redactá una **Descripción** clara del problema (ruidos, fugas, temperatura, atascos, etc.).
4. *(Opcional)* Hacé clic en el recuadro **+** para seleccionar una o varias fotos desde tu PC o cámara del celular. Podés previsualizar cada miniatura y quitar cualquiera con el botón **×**.
5. Presioná **Enviar incidencia**.

#### Resultado esperado
* El servidor crea la incidencia en PostgreSQL con código único correlativo (`INC-XXXX`) y estado inicial **`REPORTADA`**.
* El campo `usuario_reportante_id` se asigna automáticamente desde tu token JWT (sin permitir suplantación).
* Si adjuntaste fotografías, se suben a `POST /api/v1/incidencias/{id}/fotos`, se validan en binario y se almacenan en `/uploads/incidencias/`. Si fallara la subida de fotos tras crear la incidencia, la pantalla te lo advierte claramente conservando el código creado para que puedas verificar los adjuntos.
* Se persiste automáticamente una notificación **`incidente` (RN-09)** dirigida a Mantenimiento y Encargados.

---

### CU-02 — Consultar Mis Incidencias y Detalle de Incidencia
* **Ruta en interfaz:** Inicio → **Mis incidencias**.
* **Paso a paso:**
  1. Visualizá la lista completa de reportes con su código, máquina, prioridad, turno, fecha y estado.
  2. Aplicá los filtros superiores (`Todas`, `Reportadas`, `En triage`, `En reparación`, `Resueltas`, `Cerradas`, `Rechazadas`).
  3. Hacé clic en cualquier tarjeta para ingresar a **Detalle de Incidencia**, donde podés consultar la descripción completa, el estado actualizado por el equipo técnico y la galería de fotografías adjuntas.
  4. Usá el botón **+ Reportar nueva** para cargar otro reporte directamente.
* **Resultado esperado:** Los cambios de estado hechos por Encargado o Mantenimiento se reflejan inmediatamente al consultar o recargar desde cualquier dispositivo.

---

### CU-03 — Escanear códigos QR o de barras
* **Ruta en interfaz:** Inicio → **Escanear códigos QR o de barras** (disponible también para `MANTENIMIENTO`).

| Vista PC (`1366×850`) | Vista Mobile (`390×844`) |
| :---: | :---: |
| ![Lector QR PC](capturas/04_operario_lector_qr_pc.png) | ![Lector QR Mobile](capturas/04_operario_lector_qr_mobile.png) |

#### Modos de lectura disponibles
1. **Activar cámara:** Abre la cámara en vivo (`facingMode: "environment"`) en `localhost` o sitios servidos por HTTPS.
2. **Escanear desde foto:** Permite tomar una fotografía con la cámara nativa del celular o elegir una imagen desde el dispositivo (decodificada con `Html5Qrcode.scanFile`). Funciona incluso accediendo por HTTP en Wi-Fi local.
3. **Simulador de códigos de ejemplo:** Chips rápidos (`SKU-6204-2R`, `SKU-VLV-420`, `MAQ-001`, `SKU-INEXISTENTE`) para pruebas en equipos sin cámara.

#### Resultado esperado
Al detectar un código, el frontend consulta `GET /api/v1/scanner/{codigo}` en PostgreSQL y muestra:
* **Si es un Repuesto (`tipo = REPUESTO`):** Semáforo de estado (`Disponible` / `Stock Bajo` / `Agotado`), código SKU, nombre, **Stock físico**, **Disponible libre** (aclarando cuántas unidades están reservadas si `reservado > 0`), **Stock mínimo** y **Ubicación en almacén**.
* **Si es una Máquina (`tipo = MAQUINA`):** Estado operativo, código, nombre, tipo y sector.
* **Si no existe (`tipo = DESCONOCIDO`):** Muestra el texto decodificado e informa que no se encontró ningún repuesto ni máquina registrada con ese código.

---

## 7. Guía Detallada — Rol: Empleado de Mantenimiento (`MANTENIMIENTO`)

El técnico de mantenimiento (`mantenimiento` / `1234`) ejecuta tareas en planta, atiende reparaciones, registra consumos e ingresos de repuestos, solicita faltantes y carga presupuestos de proveedores.

---

### CU-04 — Mis tareas asignadas y ejecución automática RN-10
* **Ruta en interfaz:** Inicio → **Mis tareas asignadas**.
* **Paso a paso:**
  1. Revisá las órdenes asignadas exclusivamente a tu usuario (el backend filtra por `tecnico_asignado_id = usuario.id`).
  2. Filtrá por estado (`Pendiente`, `En Curso`, `Completada`, `Demorada`).
  3. Actualizá el **porcentaje de progreso (`0%` a `100%`)** y redactá **observaciones técnicas** del trabajo realizado.
  4. Presioná guardar.
* **Reglas de integridad aplicadas:**
  * No podés reducir un porcentaje de progreso ya registrado (`HTTP 400`).
  * No podés modificar una tarea que ya está en estado **`Completada`** ni tareas asignadas a otro técnico (`HTTP 403`).
* **Resultado esperado:**
  * Progreso `1%–99%` → la tarea pasa automáticamente a **`En Curso`**.
  * Progreso `100%` → la tarea pasa a **`Completada`**. **Si existen reservas de repuestos activas vinculadas a esa tarea (`tarea_id`), el servidor ejecuta RN-10 dentro de la misma transacción:** descuenta el stock físico del repuesto, cambia cada reserva a **`Consumida`**, registra un `MovimientoStock(CONSUMO)`, emite los avisos `cambio_parte` y `alerta_umbral` (si corresponde). Si cualquier paso falla, se ejecuta `rollback()` dejando tarea, stock y reserva intactos.

---

### CU-05 — Atención técnica de incidencias
* **Ruta en interfaz:** Inicio → **Gestionar incidencias** → **Detalle de Incidencia**.
* **Transiciones habilitadas para `MANTENIMIENTO`:**
  1. **`EN_TRIAGE` → `EN_REPARACION`:** Tomar la incidencia ya evaluada por el Encargado para comenzar la reparación en máquina (requisito previo para poder imputar consumos de repuestos).
  2. **`EN_REPARACION` → `RESUELTA`:** Confirmar que el equipo fue reparado y dejado en condiciones.
* **Resultado esperado:** Al marcar como `RESUELTA`, el servidor persiste automáticamente una notificación **`informe_resolucion` (RN-09)** para Encargados y Gerencia, quedando lista para validación y cierre por el Encargado.

---

### CU-06 — Registrar repuestos en reparación (Consumo RN-01 / RN-02 / RN-05)
* **Ruta en interfaz:** Inicio → **Registrar repuestos en reparación**.

| Vista PC (`1366×850`) | Vista Mobile (`390×844`) |
| :---: | :---: |
| ![Registrar Uso PC](capturas/05_mantenimiento_registrar_uso_pc.png) | ![Registrar Uso Mobile](capturas/05_mantenimiento_registrar_uso_mobile.png) |

#### Campos y validaciones

| Campo | Comportamiento y Validación |
|---|---|
| **Incidencia asociada** | Selector filtrado únicamente a incidencias en estado **`EN_REPARACION`**. |
| **Máquina o equipo reparado** | Se autocompleta en modo solo lectura desde la incidencia seleccionada; el servidor valida que coincida exactamente. |
| **Repuesto utilizado** | Muestra stock físico real; el bloque de resumen informa **Ubicación**, **Stock Físico**, **Reservado (RN-05)**, **Disponible Libre** y **Umbral Mínimo**. |
| **Cantidad consumida** | Entero `≥ 1` y estrictamente `≤ disponible_libre`. Si todo el stock está reservado (`disponible_libre == 0`), el botón de envío se deshabilita y el backend rechaza con `409 Conflict`. |
| **N° Orden de Trabajo** | Obligatorio (ej. `OT-2026-089`). |
| **Motivo / detalle** | Obligatorio (máximo 300 caracteres). |

#### Paso a paso
1. Elegí la **Incidencia asociada** en reparación.
2. Elegí el **Repuesto utilizado** y verificá que el **Disponible Libre** cubra la cantidad requerida.
3. Indicá la **Cantidad consumida**, el **N° de Orden de Trabajo** y el **Motivo**.
4. Presioná **Descontar repuestos del stock físico**.

#### Resultado esperado
* El servidor bloquea la fila del repuesto (`SELECT ... FOR UPDATE`), descuenta el stock físico y registra un `MovimientoStock(CONSUMO)` guardando automáticamente tu nombre y rol desde el token JWT.
* Se emite la notificación **`cambio_parte`** en PostgreSQL.
* Si el `disponible_libre` posterior queda `≤ minimo`, el servidor emite automáticamente la alerta **`alerta_umbral` (RN-02)**, la confirma en el banner de éxito y refleja el ítem en `/api/v1/repuestos/necesidades`.
* Si el stock libre es insuficiente, se muestra un mensaje explicativo con acceso directo al botón **Reportar Faltante y Generar Pedido de Compra →**.
* En la sección **Usos registrados recientemente** se refresca el historial real desde PostgreSQL.

---

### CU-07 — Consultar existencias, ubicaciones y Trazabilidad de Repuesto
* **Ruta en interfaz:** Inicio → **Consultar existencias y ubicaciones**.
* **Paso a paso:**
  1. Usá el buscador por código SKU o nombre del repuesto.
  2. Consultá en cada tarjeta el semáforo de estado, el stock disponible, el umbral mínimo y la ubicación física (pasillo, estante y nivel).
  3. Desde una tarjeta podés:
     * Presionar **Solicitar compra** para ir a **Pedidos de Compra** con ese repuesto preseleccionado.
     * Presionar **Ver trazabilidad** para abrir **Trazabilidad de Repuesto** y auditar la secuencia completa de todos sus movimientos `INGRESO` y `CONSUMO` con fecha, cantidad, remito/orden de trabajo, proveedor y responsable.

---

### CU-08 — Ingresar repuestos al almacén / Recepción de compras (RN-08)
* **Ruta en interfaz:** Inicio → **Ingresar repuestos al almacén**.
* **Paso a paso:**
  1. Seleccioná el **Pedido de compra aprobado** pendiente de entrega (el panel muestra cantidad solicitada, ya recibida, pendiente y proveedor).
  2. Ingresá la **Cantidad recibida** (puede ser parcial o el total pendiente; nunca mayor al pendiente).
  3. Completá **N° de Remito / Orden de Compra**, **Ubicación física en depósito**, **Técnico delegado**, **Proveedor** y **Observaciones** opcionales.
  4. Confirmá el registro.
* **Resultado esperado:**
  * Se incrementa `repuesto.disponible`, se actualiza su ubicación física, se persiste `MovimientoStock(INGRESO)` vinculado al `pedido_compra_id` y se emite aviso `cambio_parte`.
  * Si la entrega es parcial, el pedido continúa en **`Aprobado`** mostrando el nuevo saldo pendiente.
  * Al alcanzar `pendiente = 0`, el pedido cambia automáticamente a **`Recibido`** y rechaza cualquier intento posterior de recepción (`409 Conflict`).

---

### CU-09 — Reportar faltantes y generar pedidos de compra (RN-03 / RN-04)
* **Ruta en interfaz:** Inicio → **Reportar faltantes y pedidos de compra**.
* **Paso a paso:**
  1. Revisá el bloque superior **Repuestos con stock bajo o agotado**; al presionar **+ Pedir compra** sobre cualquiera, se precompletan repuesto, cantidad sugerida, urgencia sugerida y justificación técnica.
  2. Ajustá la **Cantidad requerida** (entero `≥ 1`).
  3. Seleccioná el **Grado de urgencia canónico**:
     * **`urgente`** (`Urgente`): máquina detenida o riesgo inminente de parada.
     * **`normal`** (`Normal`): stock bajo o reposición programada estándar.
  4. Completá la **Justificación técnica** y presioná **Enviar Pedido de Compra**.
* **Resultado esperado:** Se registra `PED-2026-XXXXX` en estado **`Pendiente de aprobación`** con tu identidad extraída del token JWT como solicitante, y el backend persiste una notificación **`solicitud_compra`** en el buzón.

---

### CU-10 — Registrar cotizaciones de proveedores
* **Ruta en interfaz:** Inicio → **Registrar cotizaciones**.
* **Paso a paso:**
  1. Filtrá por la pestaña **En cotización** (solo pedidos previamente enviados a cotización por el Encargado).
  2. En la tarjeta del pedido, hacé clic en **Registrar Cotización** (o **Editar Cotización**).
  3. Completá **Proveedor** (texto obligatorio no vacío) y **Monto estimado ($)** (número estrictamente mayor a `0`).
  4. Presioná **✓ Guardar Cotización**.
* **Resultado esperado:** La cotización se persiste en PostgreSQL y habilita al Encargado a aprobar o rechazar el pedido. El servidor rechaza (`422`) proveedores vacíos o montos `≤ 0`, y rechaza (`409`) cotizar pedidos que no estén en estado `En cotización`.

---

## 8. Guía Detallada — Rol: Encargado de Mantenimiento (`ENCARGADO`)

El encargado (`encargado` / `1234`) concentra la administración operativa de compras, almacén, catálogos maestros, delegación de tareas, cierre de incidencias y liberación de reservas.

---

### CU-11 — Gestionar la lista de compras (RN-04)
* **Ruta en interfaz:** Inicio → **Gestionar la lista de compras**.

| Vista PC (`1366×850`) | Vista Mobile (`390×844`) |
| :---: | :---: |
| ![Gestión Compras PC](capturas/06_encargado_gestion_compras_pc.png) | ![Gestión Compras Mobile](capturas/06_encargado_gestion_compras_mobile.png) |

#### Elementos de la pantalla
* **KPIs en cabecera:** `Pendientes Aprobación`, `Urgencias Activas` (pedidos `urgente` no finalizados) y `Monto en Curso` (suma de pedidos en cotización y aprobados).
* **Pestañas de filtro:** `Todos`, `Pendientes`, `En cotización`, `Aprobados`, `Rechazados`, `Recibidos`.
* **Acciones por estado:**
  1. **`Pendiente de aprobación`:**
     * **Enviar a Cotización:** pasa el pedido a `En cotización` para que Mantenimiento cargue proveedor y monto.
     * **✕ Rechazar:** desestima la solicitud (con confirmación).
  2. **`En cotización`:**
     * **✓ Aprobar Cotización:** disponible **únicamente** cuando el pedido ya cuenta con proveedor y monto estimado `> 0`. Si se intentara aprobar por API sin cotización, el servidor devuelve `409 Conflict`.
     * **✕ Rechazar Pedido:** desestima la solicitud.
  3. **`Aprobado` / `Recibido`:**
     * **Ver historial de recepciones:** despliega cada entrega registrada (remito, fecha, cantidad ingresada, proveedor) y el resumen `Solicitado / Recibido / Pendiente`.

#### Resultado esperado
Ningún pedido puede saltar de `Pendiente de aprobación` directamente a `Aprobado`, ni aprobarse sin presupuesto válido. Todas las transiciones quedan auditadas en PostgreSQL.

---

### CU-12 — Cargar el stock recibido y sus ubicaciones (RN-08)
* **Ruta en interfaz:** Inicio → **Cargar el stock recibido y sus ubicaciones**.
* Misma operatoria transaccional de recepciones parciales/totales detallada en [CU-08](#cu-08--ingresar-repuestos-al-almacén--recepción-de-compras-rn-08).

---

### CU-13 — Delegar tareas y supervisar su cumplimiento
* **Ruta en interfaz:** Inicio → **Delegar tareas y supervisar su cumplimiento**.
* **Paso a paso:**
  1. Completá **Código único**, **Título**, **Descripción**, **Máquina** (solo máquinas activas), **Técnico asignado** (lista filtrada a usuarios activos con rol `MANTENIMIENTO`), **Prioridad** (`Alta`, `Media`, `Baja`), **Tipo** (`Preventivo`, `Correctivo`, `Predictivo`) y **Fecha límite**.
  2. Guardá la tarea.
  3. En la grilla inferior auditá el progreso reportado por todos los técnicos de planta.
* **Resultado esperado:** La nueva tarea se persiste y aparece de inmediato en **Mis tareas asignadas** del técnico designado. Si el código ya existe, el backend devuelve `409 Conflict`.

---

### CU-14 — Triage, rechazo y cierre definitivo de incidencias
* **Ruta en interfaz:** Inicio → **Gestionar incidencias** → **Detalle de Incidencia**.
* **Transiciones exclusivas de `ENCARGADO`:**
  1. **`REPORTADA` → `EN_TRIAGE`:** Valida la falla reportada por el operario y la habilita para que Mantenimiento la tome.
  2. **`EN_TRIAGE` → `RECHAZADA`:** Desestima un reporte duplicado o no procedente.
  3. **`RESUELTA` → `CERRADA`:** Cierra definitivamente una reparación verificada en planta, emitiendo notificación `informe_resolucion` (RN-09).

---

### CU-15 — Gestión de Catálogo de Repuestos
* **Ruta en interfaz:** Inicio → **Gestionar repuestos**.
* **Acciones:**
  * **Agregar repuesto:** Definí código SKU único, nombre, umbral mínimo, unidad y ubicación. **Regla NI-04:** el nuevo repuesto siempre se crea con **`disponible = 0`**; el stock físico jamás se inventa desde el ABM.
  * **Editar repuesto:** Modificá código (validando unicidad), nombre, mínimo de seguridad, unidad o ubicación.
  * **Desactivar / Reactivar:** Cambia `activo` entre `false` y `true` (baja lógica) preservando todo el historial.

---

### CU-16 — Gestión de Máquinas y Alta de Nueva Maquinaria con BOM (RN-07)
* **Rutas en interfaz:**
  * **Gestionar máquinas** (Inicio): ABM completo de máquinas, edición de telemetría/estado y baja/reactivación lógica.
  * **Nueva máquina — Alta BOM RN-07** (Navbar → **Equipos → Nueva máquina**).

| Vista PC (`1366×850`) | Vista Mobile (`390×844`) |
| :---: | :---: |
| ![Alta Maquinaria BOM PC](capturas/07_encargado_alta_maquinaria_bom_pc.png) | ![Alta Maquinaria BOM Mobile](capturas/07_encargado_alta_maquinaria_bom_mobile.png) |

#### Paso a paso del Alta con BOM (RN-07)
1. Abrí **Equipos → Nueva máquina**.
2. Completá **Código de identificación**, **Nivel de Criticidad**, **Nombre / Descripción**, **Tipo de equipo**, **Sector / Línea de planta** y **Técnico responsable**.
3. Presioná **Registrar Máquina y Generar Repuestos (RN-07)**.

#### Resultado esperado
* En una **única transacción atómica**, el servidor crea la máquina y registra sus 3 repuestos críticos en el almacén (Rodamiento, Correa sincrónica y Válvula reguladora) con **`Stock inicial: 0`** y sus umbrales mínimos y ubicaciones sugeridas.
* Se emite la notificación RN-07 en el buzón y se muestran en pantalla los repuestos generados listos para solicitar su compra.
* Si ocurre cualquier error al persistir alguno de los repuestos del BOM (por ejemplo, código duplicado o falla de base de datos), el servidor hace **`rollback()`** completo y no deja ni la máquina ni repuestos parciales en PostgreSQL.

---

### CU-17 — Reservas de Repuestos (RN-05 / RN-10), Necesidades y Buzón de Notificaciones
* **Trazabilidad:** Accesible desde Navbar → **Stock → Trazabilidad**.
* **Reservas (`GET/POST /api/v1/reservas`, `PATCH .../liberar`, `POST .../ejecutar`):**
  * **Creación:** `MANTENIMIENTO` o `ENCARGADO` pueden reservar `cantidad <= disponible_libre` para una máquina y opcionalmente vincular la reserva a una tarea preventiva (`tarea_id`). Si tras reservar `disponible_libre <= minimo`, se emite alerta **RN-02**.
  * **Liberación autorizada (RN-05 — exclusivo `ENCARGADO`):** Exige un motivo obligatorio; cambia la reserva a **`Liberada`**, registra tu usuario desde el JWT y emite aviso inmediato **`liberacion_reserva`** en PostgreSQL. Intentar liberar una reserva ya procesada devuelve `409 Conflict` sin duplicar avisos.
  * **Ejecución preventiva (RN-10):** Descuenta el stock físico, cambia la reserva a **`Consumida`**, crea `MovimientoStock(CONSUMO)` y emite avisos en una sola transacción (rechaza doble ejecución con `409 Conflict`).
* **Necesidades de Reposición (`GET /api/v1/repuestos/necesidades`):** Vista derivada en vivo con total de repuestos, críticos (`disponible_libre <= minimo`), cobertura (%), déficit, reposición sugerida y pedido activo en curso.
* **Buzón de Notificaciones (`GET /api/v1/notificaciones`, `PATCH .../{id}/leer`):** Historial persistido filtrable por tipo de evento (`alerta_umbral`, `liberacion_reserva`, `solicitud_compra`, `cambio_parte`, `incidente`, `informe_resolucion`) y estado de lectura.

---

## 9. Guía Detallada — Rol: Gerencia / Administración (`GERENCIA`)

> **Principio de solo consulta (NI-02):** El perfil de Gerencia (`gerencia` / `1234` o `pepe` / `1234`) está diseñado estrictamente para **monitoreo, control de gestión y auditoría ejecutiva**. No posee permisos de escritura sobre incidencias, repuestos, máquinas, reservas, tareas ni compras. Cualquier intento directo de modificación contra la API devuelve **`HTTP 403 Forbidden`** sin alterar la base de datos.

---

### CU-18 — Tablero de Seguimiento Ejecutivo
* **Ruta en interfaz:** Inicio → **Consultar tableros de seguimiento**.

| Vista PC (`1366×850`) | Vista Mobile (`390×844`) |
| :---: | :---: |
| ![Tablero Gerencia PC](capturas/08_gerencia_tablero_pc.png) | ![Tablero Gerencia Mobile](capturas/08_gerencia_tablero_mobile.png) |

* **Qué visualiza:**
  * **Disponibilidad de Maquinaria:** Contadores por estado (`Operativas`, `En Alerta`, `En Mantenimiento`, `Detenidas`), flota total y **OEE promedio** calculado en tiempo real, con botón directo al parque de máquinas.
  * **Incidencias Activas:** Conteo de incidencias abiertas (excluyendo `RESUELTA`, `CERRADA` y `RECHAZADA`) y tarjetas con código, máquina, estado, prioridad, turno, técnico y fecha.

---

### CU-19 — Visualizar Incidencias y Reparaciones Planificadas
* **Ruta en interfaz:** Inicio → **Visualizar incidencias y reparaciones planificadas**.
* **Pestañas:**
  1. **Incidencias de Planta:** Filtros (`Todas`, `En Reparación`, `Resueltas`), responsable, turno, fecha y cantidad de fotografías adjuntas.
  2. **Reparaciones Planificadas:** Cronograma de mantenimientos preventivos con máquina, prioridad, técnico asignado, fecha límite y barra de avance `%`.

---

### CU-20 — Consultar el Estado de las Máquinas
* **Ruta en interfaz:** Inicio → **Consultar el estado de las máquinas**.
* **Funciones:**
  * Filtros combinados por **estado operativo** y **sector de planta**.
  * Telemetría por equipo: **OEE (%)** con código de color ($\ge 85\%$ verde, $\ge 65\%$ ámbar, $< 65\%$ rojo), **temperatura**, **presión**, **horas de operación**, **responsable** y **próximo mantenimiento**.
  * Sin botón de alta de maquinaria (reservado exclusivamente a `ENCARGADO`).

---

### CU-21 — Estadísticas e Históricos
* **Ruta en interfaz:** Inicio → **Ver estadísticas e históricos**.

| Vista PC (`1366×850`) | Vista Mobile (`390×844`) |
| :---: | :---: |
| ![Estadísticas PC](capturas/09_gerencia_estadisticas_pc.png) | ![Estadísticas Mobile](capturas/09_gerencia_estadisticas_mobile.png) |

* **Indicadores mostrados:**
  * **4 KPIs de Confiabilidad:** **MTBF** (horas entre fallas), **MTTR** (horas promedio de reparación), **Tasa de Averías (%)** y **OEE Promedio de Planta (%)**.
  * **Tendencia Semestral:** Evolución mensual de cantidad de fallas y horas de parada acumuladas (incorporando las incidencias reales registradas).
  * **Ranking de Repuestos más Utilizados:** Ordenado por usos acumulados, mostrando **inversión acumulada ($)** y **consumo promedio mensual (unid./mes)**.
  * **Distribución de Costos por Sector:** Monto invertido y porcentaje de participación por área productiva.

---

### CU-22 — Seguimiento de Compras y Pedidos de Repuestos (Solo Consulta)
* **Ruta en interfaz:** Inicio → **Consultar compras y pedidos de repuestos**.

| Vista PC (`1366×850`) | Vista Mobile (`390×844`) |
| :---: | :---: |
| ![Compras Gerencia PC](capturas/10_gerencia_compras_consulta_pc.png) | ![Compras Gerencia Mobile](capturas/10_gerencia_compras_consulta_mobile.png) |

* **Qué visualiza:**
  * **KPIs presupuestarios:** Pedidos pendientes de aprobación, **Monto comprometido ($)**, **Urgencias activas (`urgente`)** y **Compras aprobadas / recibidas**.
  * **Filtros por estado** y ficha completa de cada solicitud (código, SKU, cantidad, solicitante, proveedor, monto estimado, urgencia canónica y justificación) en modo estrictamente de **solo consulta**.

---

## 10. Flujos Integrados de Punta a Punta (Guía Operativa y de Demo)

### Flujo 1 — Falla en línea → Reparación con consumo → Alerta umbral RN-02 → Cierre
1. **`operario`** reporta una falla en `SEC-ENV-03` adjuntando una foto → `INC-XXXX` nace en `REPORTADA` con autor real del JWT y aviso `incidente`.
2. **`encargado`** pasa la incidencia a `EN_TRIAGE`.
3. **`mantenimiento`** la toma y la pasa a `EN_REPARACION`.
4. **`mantenimiento`** registra un consumo en **Registrar repuestos en reparación** llevando `disponible_libre <= minimo` → se guarda `MovimientoStock(CONSUMO)`, se emite `alerta_umbral` (RN-02) y el ítem aparece en `/api/v1/repuestos/necesidades`.
5. **`mantenimiento`** marca la incidencia como `RESUELTA` → aviso `informe_resolucion`.
6. **`encargado`** valida la reparación y la cierra como `CERRADA`.

### Flujo 2 — Reposición completa de compra con entrega parcial y total (RN-04 + RN-08)
1. **`mantenimiento`** crea un pedido con urgencia `urgente` o `normal` → estado `Pendiente de aprobación`, solicitante desde JWT, aviso `solicitud_compra`.
2. **`encargado`** envía el pedido a `En cotización`.
3. **`mantenimiento`** registra `proveedor` y `monto_estimado > 0` en **Registrar cotizaciones**.
4. **`encargado`** aprueba la cotización → estado `Aprobado` *(intentar aprobar antes de cotizar o con Gerencia falla con `409`/`403`)*.
5. **`encargado`** o **`mantenimiento`** registra una entrega parcial (ej. `2` de `5` unidades) → stock sube `+2`, pendiente `3`, estado sigue `Aprobado`.
6. Se registra la entrega final (`3` unidades) → stock sube `+3`, pendiente `0`, estado cambia automáticamente a `Recibido`.
7. Un intento de volver a recibir el mismo pedido devuelve `409 Conflict` sin duplicar stock.

### Flujo 3 — Reserva preventiva protegida (RN-05) y ejecución atómica (RN-10)
1. Sobre un repuesto con `10` unidades físicas, se crea una reserva activa de `3` unidades vinculada a una tarea preventiva → `disponible_libre = 7`.
2. Otro cliente que consulte el repuesto (UI o API) ve `disponible = 10`, `reservado = 3`, `disponible_libre = 7`.
3. Si se intenta consumir `8` unidades en otra incidencia, el servidor rechaza con `409 Conflict` protegiendo las `3` reservadas.
4. **`mantenimiento`** completa la tarea preventiva al **`100%`** en **Mis tareas asignadas** (o ejecuta la reserva directamente) → en una sola transacción: físico `10 → 7`, reservado `3 → 0`, reserva `Consumida`, tarea `Completada`, 1 `MovimientoStock(CONSUMO)`.
5. Reintentar la ejecución devuelve `409 Conflict` sin doble descuento.

### Flujo 4 — Liberación de reserva por emergencia (RN-05)
1. Ante una parada crítica, **`mantenimiento`** intenta liberar una reserva → `403 Forbidden`.
2. **`encargado`** ingresa motivo obligatorio y libera la reserva → estado `Liberada`, `autorizado_por` desde JWT, aviso `liberacion_reserva` en DB y las unidades vuelven al `disponible_libre`.

### Flujo 5 — Alta de máquina nueva con BOM sin stock inventado (RN-07)
1. **`encargado`** registra un equipo nuevo en **Equipos → Nueva máquina**.
2. La máquina y sus 3 repuestos críticos se crean en una sola transacción con **`disponible = 0`** y umbrales mínimos definidos.
3. Los repuestos aparecen en necesidades de reposición hasta ingresar existencia física mediante remito/recepción (Flujo 2).

---

## 11. Reglas de Negocio (RN-01 a RN-10), Máquinas de Estado y Casos Borde

### 11.1. Máquinas de Estado Oficiales

#### Incidencias
```mermaid
stateDiagram-v2
    [*] --> REPORTADA : OPERARIO
    REPORTADA --> EN_TRIAGE : ENCARGADO
    EN_TRIAGE --> EN_REPARACION : MANTENIMIENTO
    EN_TRIAGE --> RECHAZADA : ENCARGADO
    EN_REPARACION --> RESUELTA : MANTENIMIENTO (aviso RN-09)
    RESUELTA --> CERRADA : ENCARGADO (aviso RN-09)
    CERRADA --> [*]
    RECHAZADA --> [*]
```

#### Pedidos de Compra
```mermaid
stateDiagram-v2
    [*] --> Pendiente : MANTENIMIENTO / ENCARGADO
    Pendiente --> En_cotizacion : ENCARGADO
    Pendiente --> Rechazado : ENCARGADO
    En_cotizacion --> En_cotizacion : MANTENIMIENTO (proveedor + monto > 0)
    En_cotizacion --> Aprobado : ENCARGADO (exige cotización válida)
    En_cotizacion --> Rechazado : ENCARGADO
    Aprobado --> Aprobado : Recepción parcial RN-08
    Aprobado --> Recibido : Recepción completa RN-08
    Recibido --> [*]
    Rechazado --> [*]
```

#### Reservas de Repuestos
```mermaid
stateDiagram-v2
    [*] --> Activa : MANTENIMIENTO / ENCARGADO
    Activa --> Liberada : Solo ENCARGADO (motivo + aviso RN-05)
    Activa --> Consumida : RN-10 directo o tarea preventiva al 100%
    Liberada --> [*]
    Consumida --> [*]
```

### 11.2. Tabla de Casos Borde Verificados

| # | Caso borde | Resultado garantizado en servidor | Código HTTP |
|---:|---|---|---|
| 1 | Escritura sin cabecera `Authorization` en cualquier endpoint de dominio | Rechazo inmediato; DB intacta. | `401 Unauthorized` |
| 2 | Token expirado (> 8 h) o firmado con clave desconocida | Rechazo inmediato; DB intacta. | `401 Unauthorized` |
| 3 | `GERENCIA` intenta aprobar/rechazar compra o mutar cualquier recurso | Bloqueo por guard de rol; DB intacta. | `403 Forbidden` |
| 4 | Llamada a rutas heredadas eliminadas (`/decision-gerencia`, `/aprobar-pendientes`) | Rutas inexistentes; sin atajos posibles. | `404` / `405` |
| 5 | Consumo con físico `5`, reservado `4`, cantidad `2` | Rechazado por proteger stock reservado (`libre = 1 < 2`); físico sigue en `5`. | `409 Conflict` |
| 6 | Consumo sobre incidencia en `REPORTADA` o máquina distinta a la incidencia | Rechazado (`409` por estado / `422` por máquina no coincidente). | `409` / `422` |
| 7 | Dos consumos concurrentes compitiendo por la última unidad disponible (`disponible = 1`) | Bloqueo `SELECT ... FOR UPDATE` en PostgreSQL: 1 éxito (`201`), 1 conflicto (`409`), stock final `0`. | `201` + `409` |
| 8 | Doble ejecución (secuencial o concurrente) de una misma reserva RN-10 | Solo la primera descuenta (`10 → 7`); la segunda recibe `409` sin doble descuento. | `200` + `409` |
| 9 | Fallo intermedio durante ejecución RN-10 o cierre de tarea vinculada | `rollback()` total: stock físico, reserva (`Activa`), tarea y movimientos intactos. | Error revertido |
| 10 | `MANTENIMIENTO` intenta liberar una reserva RN-05 | Bloqueo de rol (solo `ENCARGADO`); reserva permanece `Activa` sin aviso. | `403 Forbidden` |
| 11 | Reintento de liberación de reserva ya `Liberada` o `Consumida` | Rechazado sin emitir notificaciones duplicadas. | `409 Conflict` |
| 12 | Error al persistir BOM en alta de máquina (ej. código duplicado en BOM) | `rollback()` atómico: no queda ni máquina ni repuesto parcial en DB. | `409 Conflict` |
| 13 | Doble recepción (secuencial o concurrente) de un pedido ya completado | Solo la entrega que completa la cantidad suma stock; la repetida falla con `409`. | `201` + `409` |
| 14 | Aprobar compra en `Pendiente` o en `En cotización` con proveedor vacío o monto `≤ 0` | Rechazo de validación/invariante; estado inalterado. | `422` / `409` |
| 15 | Reserva o consumo directo que deja `disponible_libre <= minimo` (ej. físico `10`, reservado `7`, mínimo `3`) | Persiste operación, emite `alerta_umbral` en DB y expone ítem en `/repuestos/necesidades`. | `201 Created` |
| 16 | Urgencia fuera de `normal`/`urgente` o intento de suplantar autor en body | Urgencia inválida → `422`; autor suplantado → ignorado y reemplazado por usuario del JWT. | `422` / `201` (autor real) |

---

## 12. Acceso desde Celulares y Tablets en Planta (Red Wi-Fi, HTTPS y Lector QR)

1. Conectá tu celular o tablet a la **misma red Wi-Fi** que la PC donde corre Docker Compose.
2. Obtené la IP local de la PC (en Linux: `hostname -I`, por ejemplo `192.168.1.50`).
3. Abrí en el navegador del celular: **`http://192.168.1.50:5173`**.
   * El servidor Vite escucha en `0.0.0.0:5173` y hace proxy de `/api` y `/uploads` hacia el backend, evitando problemas de `localhost` en el celular.
   * El backend autoriza los orígenes privados RFC 1918 (`10.x.x.x`, `172.16–31.x.x`, `192.168.x.x`) tanto en HTTP como en HTTPS mediante `CORS_ORIGIN_REGEX`.
4. **Uso de cámara QR desde el celular:**
   * **En HTTP (sin certificado TLS):** los navegadores móviles bloquean `navigator.mediaDevices.getUserMedia` porque `window.isSecureContext` es `false`. La pantalla de escáner detecta esta situación, muestra el aviso correspondiente y ofrece el botón **Escanear desde foto**, que abre la cámara nativa del teléfono para fotografiar el QR y consultarlo automáticamente contra la base de datos.
   * **En HTTPS (cámara en vivo en LAN):** generá un certificado local (por ejemplo con `mkcert`), configurá `VITE_HTTPS=true`, `VITE_SSL_KEY=<ruta-key>` y `VITE_SSL_CERT=<ruta-cert>` en el entorno de Vite y accedé por `https://192.168.1.50:5173`.

---

## 13. Referencia Rápida de Endpoints API y Suites de Verificación

### 13.1. Principales Endpoints REST (`/api/v1`)

| Módulo | Endpoints |
|---|---|
| **Salud y Auth** | `GET /api/health` · `POST /api/v1/auth/login` |
| **Incidencias y Fotos** | `GET/POST /api/v1/incidencias` · `GET /api/v1/incidencias/{id}` · `PATCH /api/v1/incidencias/{id}/estado` · `GET/POST /api/v1/incidencias/{id}/fotos` |
| **Repuestos y Necesidades** | `GET/POST /api/v1/repuestos` · `GET /api/v1/repuestos/necesidades` · `GET /api/v1/repuestos/codigo/{codigo}` · `GET/PATCH /api/v1/repuestos/{id}` · `PATCH .../{id}/desactivar` · `PATCH .../{id}/reactivar` |
| **Movimientos y Recepciones** | `GET /api/v1/repuestos/{id}/movimientos` · `POST /api/v1/repuestos/{id}/ingresos` · `POST /api/v1/repuestos/{id}/consumos` · `GET/POST /api/v1/repuestos/pedidos-compra/{pedido_id}/recepciones` |
| **Pedidos de Compra** | `GET/POST /api/v1/pedidos-compra` · `GET /api/v1/pedidos-compra/{id}` · `PATCH .../{id}/estado` · `PATCH .../{id}/cotizacion` · `PATCH .../{id}/notificacion-leida` |
| **Reservas (RN-05 / RN-10)** | `GET/POST /api/v1/reservas` · `PATCH /api/v1/reservas/{id}/liberar` · `POST /api/v1/reservas/{id}/ejecutar` |
| **Máquinas y BOM (RN-07)** | `GET/POST /api/v1/maquinas` · `POST /api/v1/maquinas/alta-bom` · `GET/PATCH /api/v1/maquinas/{id}` · `PATCH /api/v1/maquinas/{id}/activo` |
| **Tareas** | `GET/POST /api/v1/tareas` · `GET /api/v1/tareas/mis-tareas` · `GET /api/v1/tareas/tecnicos` · `GET /api/v1/tareas/{id}` · `PATCH /api/v1/tareas/{id}/progreso` |
| **Notificaciones (RN-09)** | `GET /api/v1/notificaciones` · `PATCH /api/v1/notificaciones/{id}/leer` |
| **Escáner QR** | `GET /api/v1/scanner/{codigo}` |
| **Gerencia (Solo Consulta)** | `GET /api/v1/tablero/resumen` · `GET /api/v1/estadisticas/historicos` |

### 13.2. Verificación Automatizada y CI
El proyecto incluye 3 suites claramente separadas (ejecutadas también automáticamente en `.github/workflows/ci.yml` con servicio `postgres:16` y build de frontend):

| Suite | Ubicación | Cantidad | Comando desde `Farmacia/backend` |
|---|---|---:|---|
| **Unitarios puros** (sin DB/HTTP, repos falsos y notificador espía) | `tests/unit/` (10 archivos) | **204** | `uv run pytest tests/unit -v` |
| **Integración HTTP + DB** (NI-01 a NI-06 completos) | `tests/integration/test_api_criterios_aceptacion.py` | **12** | `uv run pytest tests/integration -v` |
| **Concurrencia y rollback real en PostgreSQL** | `tests/postgres/test_concurrencia_postgres.py` | **4** | `TEST_POSTGRES_URL="postgresql+psycopg://farmacia:farmacia_dev@localhost:5433/farmacia_db" uv run pytest tests/postgres -v` |

---

## 14. Limitaciones Conocidas y Consideraciones para Producción

1. **Cámara en vivo en red local condicionada a HTTPS:** Por restricción de seguridad de Chrome/Safari móviles, el stream en vivo de cámara sobre IP LAN requiere HTTPS (`VITE_HTTPS=true` con certificado confiable). En HTTP se garantiza operatividad mediante el botón **Escanear desde foto**.
2. **Notificaciones persistidas en buzón interno (sin envío SMTP externo):** Los eventos RN-09 se registran de manera transaccional en la tabla `notificaciones` y se visualizan en el buzón del sistema; en un entorno productivo debería conectarse un adaptador de envío de correo/mensajería asíncrona sobre los eventos persistidos.
3. **Cuentas semilla con clave simple (`1234`) para entorno demo:** Las credenciales precargadas son exclusivamente para demostración y evaluación. Para producción se requiere rotación de contraseñas, políticas de complejidad y un ABM de usuarios.
4. **Serie histórica complementaria en estadísticas:** El endpoint de estadísticas combina los registros reales actuales de PostgreSQL con una serie semestral base de referencia para mostrar curvas completas desde el primer día en bases recién inicializadas.
5. **Almacenamiento local de evidencias fotográficas:** Las fotos se guardan en el volumen Docker `incidencias_fotos`. En despliegues con múltiples réplicas del backend conviene migrar el almacenamiento a un bucket S3/GCS.
6. **Sin borrado físico de maestros:** Máquinas y repuestos utilizan desactivación lógica (`activo = false`) para no romper referencias históricas de inventario y auditoría.

---

## 15. Resolución de Problemas Frecuentes (Troubleshooting)

| Problema / Mensaje | Causa probable | Acción correctiva |
|---|---|---|
| **El contenedor `farmacia_backend` se detiene con `Configuración insegura: JWT_SECRET...`** | No existe `Farmacia/backend/.env` o `JWT_SECRET` tiene menos de 32 caracteres. | Ejecutá `cp backend/.env.example backend/.env`, asigná un `JWT_SECRET` de ≥ 32 caracteres y relanzá `docker compose up -d --force-recreate backend`. |
| **`401 Unauthorized` al operar** | Token expirado (más de 8 h), cabecera faltante o clave JWT rotada sin `JWT_SECRET_PREVIOUS`. | Cerrá sesión y volvé a iniciar sesión en `http://localhost:5173`. |
| **`403 Forbidden` ("Permisos insuficientes")** | El rol actual no está autorizado para esa escritura (ej. `GERENCIA` intentando modificar pedidos o `MANTENIMIENTO` intentando liberar una reserva). | Consultá la [Matriz de Permisos](#5-roles-y-matriz-completa-de-permisos) e iniciá sesión con el rol adecuado. |
| **`409 Conflict` al registrar consumo** | La cantidad supera el `disponible_libre` debido a reservas activas (RN-05), o la incidencia no está en estado `EN_REPARACION`. | Verificá el estado de la incidencia y el stock disponible libre; solicitá liberación al `ENCARGADO` o generá un pedido de compra. |
| **`409 Conflict` al aprobar compra** | El pedido sigue en `Pendiente de aprobación` o no tiene `proveedor` / `monto_estimado > 0`. | Pasalo primero a `En cotización` y pedí a `MANTENIMIENTO` cargar proveedor y monto válido antes de aprobar. |
| **`409 Conflict` al recibir compra o ejecutar/liberar reserva** | El pedido ya está `Recibido` o la reserva ya fue `Consumida`/`Liberada`. | Recargá la pantalla; el bloqueo evita duplicar ingresos o descuentos. |
| **La cámara en vivo no abre desde el teléfono** | Acceso por HTTP en red Wi-Fi (`isSecureContext === false`) o permiso de cámara denegado. | Usá el botón **Escanear desde foto** en la misma pantalla o habilitá HTTPS en Vite (`VITE_HTTPS=true`). |
| **Error de puerto `5432` ocupado al levantar Docker** | Existe un servidor PostgreSQL local usando el puerto `5432`. | No requiere cambios: `docker-compose.yml` ya publica PostgreSQL en el puerto **`5433`** del host (`5433:5432`). |

---

## 16. Changelog

### `[2.0.0]` — Cierre integral de hallazgos (NI-01 a NI-06), pruebas clasificadas, CI y documentación final
* **Seguridad y control de acceso (NI-01 / NI-02):**
  * Protegidas todas las escrituras de dominio con JWT y `requerir_roles(...)`, garantizando `401`/`403` con base de datos intacta.
  * Validación de rol por transición de estado en incidencias.
  * Restricción estricta de `GERENCIA` a **solo consulta** en backend y frontend; eliminadas las rutas bypass `/decision-gerencia`, `/aprobar-pendientes` y `/marcar-todas-notificaciones-leidas`.
  * Unificada la máquina de estados de compras exigiendo proveedor y monto `> 0` antes de aprobar.
* **Reservas, RN-10 y alta de maquinaria/BOM (NI-03 / NI-04):**
  * Persistencia real de reservas en PostgreSQL (`reservas_repuesto`), protección de `disponible_libre` en consumos y liberación exclusiva por `ENCARGADO` con aviso `liberacion_reserva`.
  * Ejecución atómica RN-10 implementada tanto vía `POST /api/v1/reservas/{id}/ejecutar` como automáticamente al completar una tarea preventiva vinculada al `100%`, con rollback completo ante fallos y bloqueo de repetición.
  * Alta de maquinaria con BOM (`POST /api/v1/maquinas/alta-bom`) en una sola transacción atómica creando necesidades con `disponible = 0` (sin existencia ficticia) y rollback total ante cualquier fallo de BOM.
  * Protección contra recepciones repetidas y carrera concurrente mediante `SELECT ... FOR UPDATE`.
* **Fuente única de verdad, configuración y acceso móvil (NI-05 / NI-06):**
  * Persistencia transaccional de notificaciones en PostgreSQL (`notificaciones`) y vista derivada en tiempo real de necesidades (`GET /api/v1/repuestos/necesidades`).
  * Eliminación completa de mocks divergentes del frontend.
  * Eliminación de secreto JWT hardcodeado; requerimiento estricto de `JWT_SECRET` (≥ 32 chars) con rotación `JWT_SECRET_PREVIOUS`; desversionación de `.env` y agregado de `.gitignore`.
  * Autoría derivada exclusivamente del token JWT en incidencias, compras, consumos y reservas.
  * Normalización de urgencia canónica `normal` / `urgente`.
  * Soporte móvil completo: proxy Vite de mismo origen, CORS LAN, opción HTTPS y fallback **Escanear desde foto** en el lector QR.
* **Pruebas y CI:**
  * **204** tests unitarios puros (`tests/unit/`), **12** tests de integración HTTP/DB (`tests/integration/`), **4** tests de concurrencia y rollback real en PostgreSQL (`tests/postgres/`) y workflow `.github/workflows/ci.yml`.
* **Documentación:**
  * Publicado el manual de usuario ilustrado `docs/manual_usuario.md` y la galería PC/Mobile `docs/galeria_pantallas.md` con 20 capturas reales.

### `[1.0.0]` — Corte de auditoría 27/11/2026 (`SHA 9af076b5`)
* Incorporación de backend multicapa FastAPI, persistencia PostgreSQL y Docker Compose.
* Consumo con lock/transacción, pedidos de compra, recepciones parciales/totales, fotografías de incidencias, tareas y tablero ejecutivo.
* Limpieza de SPAs residuales y dependencias versionadas de M5.

### `[0.1.0]` — Hito M5
* Prototipo inicial de frontend SPA sin backend persistente ni orquestación con Docker Compose.
