# Manual de Usuario — Sistema de Gestión de Mantenimiento y Stock (Pharma)

---

## Tabla de Contenidos

1. [Propósito y Alcance](#1-propósito-y-alcance)
2. [Roles y Matriz de Permisos](#2-roles-y-matriz-de-permisos)
3. [Puesta en Marcha (`docker compose up --build`)](#3-puesta-en-marcha-docker-compose-up---build)
4. [Credenciales Demo y Acceso al Sistema](#4-credenciales-demo-y-acceso-al-sistema)
5. [Recorrido de los Casos de Uso Centrales (con Resultado Esperado)](#5-recorrido-de-los-casos-de-uso-centrales-con-resultado-esperado)
6. [Reglas de Negocio (RN-01 a RN-10) y Casos Borde](#6-reglas-de-negocio-rn-01-a-rn-10-y-casos-borde)
7. [Acceso Móvil y Lector QR](#7-acceso-móvil-y-lector-qr)
8. [Limitaciones Conocidas](#8-limitaciones-conocidas)
9. [Resolución de Problemas Frecuentes](#9-resolución-de-problemas-frecuentes)
10. [Changelog](#10-changelog)

---

## 1. Propósito y Alcance

### Propósito
El **Sistema de Gestión de Mantenimiento y Stock (Pharma)** centraliza la operación diaria de mantenimiento industrial y almacén de repuestos de una planta farmacéutica. Su objetivo es garantizar la trazabilidad completa de fallas en línea, movimientos de inventario, reservas para mantenimiento preventivo, compras con cotización y monitoreo ejecutivo en tiempo real, evitando discrepancias entre la interfaz de usuario y la base de datos.

### Alcance del sistema
* **Arquitectura:** Frontend SPA (React + TypeScript + Vite), Backend API REST multicapa (FastAPI + SQLModel) y base de datos relacional (PostgreSQL 16), orquestados con Docker Compose.
* **Módulos incluidos:**
  * Autenticación con contraseñas hasheadas (`bcrypt`) y autorización en servidor basada en **JWT y roles** en todas las operaciones de escritura.
  * Gestión de incidencias de planta con carga de evidencias fotográficas y máquina de estados controlada por rol.
  * Almacén de repuestos con cálculo en tiempo real de `Stock disponible libre = Stock físico − Stock reservado activo`, trazabilidad por movimiento y vista derivada de necesidades de reposición.
  * Circuito unificado de compras (`Pendiente de aprobación → En cotización → Aprobado → Recibido` / `Rechazado`) con urgencia canónica (`normal` / `urgente`) y recepciones parciales o totales.
  * Gestión persistida de reservas para mantenimiento preventivo (RN-05) y ejecución atómica con descuento físico (RN-10), tanto directa como al completar tareas preventivas vinculadas al 100%.
  * Alta atómica de maquinaria y BOM de repuestos críticos sin inventar existencias iniciales (RN-07).
  * Buzón de notificaciones persistido en base de datos para eventos de dominio (RN-09).
  * Tablero ejecutivo, telemetría de máquinas, estadísticas históricas (`MTBF`, `MTTR`, tasa de averías, `OEE`) y seguimiento presupuestario en modo **solo consulta** para Gerencia.
  * Escáner de códigos QR/barras para repuestos y máquinas, con soporte para escritorio y dispositivos móviles.

---

## 2. Roles y Matriz de Permisos

### Descripción de Roles

| Rol | Identificador | Responsabilidad principal |
|---|---|---|
| **Operario de Planta** | `OPERARIO` | Detecta fallas en planta, reporta incidencias con fotos, realiza seguimiento de sus reportes y consulta fichas por QR. |
| **Empleado de Mantenimiento** | `MANTENIMIENTO` | Ejecuta tareas asignadas, atiende incidencias en reparación, consume repuestos (RN-01), ingresa/recibe stock (RN-08), solicita compras, registra cotizaciones, reserva y ejecuta preventivos (RN-10). |
| **Encargado de Mantenimiento** | `ENCARGADO` | Administra catálogos de máquinas y repuestos, da de alta maquinaria con BOM (RN-07), realiza triage/cierre de incidencias, aprueba o rechaza compras cotizadas, delega tareas y es el **único rol habilitado para liberar reservas activas (RN-05)**. |
| **Gerencia / Administración** | `GERENCIA` | Perfil estrictamente de **solo consulta**: visualiza tableros ejecutivos, incidencias, preventivos, telemetría de máquinas, estadísticas históricas y estado presupuestario de compras. No puede modificar registros ni aprobar/rechazar compras (`HTTP 403`). |

### Matriz de Permisos (validada en Backend y Frontend)

| Operación | `OPERARIO` | `MANTENIMIENTO` | `ENCARGADO` | `GERENCIA` |
|---|:---:|:---:|:---:|:---:|
| Reportar incidencia (`POST /api/v1/incidencias`) | Sí | No (403) | No (403) | No (403) |
| Adjuntar fotos a incidencia (`POST /api/v1/incidencias/{id}/fotos`) | Sí | Sí | Sí | No (403) |
| Triage / Rechazar / Cerrar incidencia (`REPORTADA → EN_TRIAGE`, `EN_TRIAGE → RECHAZADA`, `RESUELTA → CERRADA`) | No (403) | No (403) | Sí | No (403) |
| Atender / Resolver incidencia (`EN_TRIAGE → EN_REPARACION`, `EN_REPARACION → RESUELTA`) | No (403) | Sí | No (403) | No (403) |
| Escanear QR y consultar existencias / necesidades / trazabilidad | QR | Sí | Sí | Consulta |
| Registrar consumo de repuestos (`POST /api/v1/repuestos/{id}/consumos`) | No (403) | Sí | Sí | No (403) |
| Ingresar stock o recibir compras aprobadas (`POST .../ingresos`, `POST .../recepciones`) | No (403) | Sí | Sí | No (403) |
| Crear pedido de compra (`POST /api/v1/pedidos-compra`) | No (403) | Sí | Sí | No (403) |
| Cargar cotización (`PATCH /api/v1/pedidos-compra/{id}/cotizacion`) | No (403) | Sí | No (403) | No (403) |
| Enviar a cotización / Aprobar / Rechazar compra (`PATCH /api/v1/pedidos-compra/{id}/estado`) | No (403) | No (403) | Sí | **No (403)** |
| Crear reserva y ejecutar preventivo RN-10 (`POST /api/v1/reservas`, `POST .../ejecutar`) | No (403) | Sí | Sí | No (403) |
| Liberar reserva activa RN-05 (`PATCH /api/v1/reservas/{id}/liberar`) | No (403) | No (403) | **Sí (exclusivo)** | No (403) |
| Crear y asignar tareas (`POST /api/v1/tareas`) | No (403) | No (403) | Sí | No (403) |
| Actualizar avance de tareas (`PATCH /api/v1/tareas/{id}/progreso`) | No (403) | Propias | Todas | No (403) |
| CRUD Repuestos, CRUD Máquinas y Alta BOM RN-07 | No (403) | No (403) | Sí | No (403) |
| Tablero ejecutivo, estadísticas, telemetría y compras (solo consulta) | No | No | Consulta | **Sí (solo consulta)** |

---

## 3. Puesta en Marcha (`docker compose up --build`)

### 3.1. Requisitos previos
* **Docker** (Engine 24+) y **Docker Compose** (v2).
* Puertos libres en el host: `5173` (Frontend), `8000` (Backend) y `5433` (PostgreSQL).

### 3.2. Preparar variables de entorno externas (sin secretos versionados)
Los archivos `.env` están excluidos de Git mediante `.gitignore`. Antes del primer arranque, creá los archivos locales desde las plantillas `.env.example`:

```bash
cd Farmacia
cp backend/.env.example backend/.env
cp mi-primera-spa/.env.example mi-primera-spa/.env
```

Editá `Farmacia/backend/.env` y configurá un secreto `JWT_SECRET` propio de **al menos 32 caracteres** (el backend falla al arrancar si falta o es más corto):

```env
DATABASE_URL=postgresql+psycopg://farmacia:farmacia_dev@db:5432/farmacia_db
JWT_SECRET=<reemplazar-por-clave-secreta-de-al-menos-32-caracteres>
JWT_SECRET_PREVIOUS=
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,https://localhost:5173
CORS_ORIGIN_REGEX=^https?://(localhost|127\.0\.0\.1|10\.\d+\.\d+\.\d+|172\.(1[6-9]|2\d|3[0-1])\.\d+\.\d+|192\.168\.\d+\.\d+)(:\d+)?$
```

> **Rotación de clave JWT:** Para rotar `JWT_SECRET` sin cortar sesiones vigentes, mové el valor anterior a `JWT_SECRET_PREVIOUS` y colocá la nueva clave en `JWT_SECRET`.

### 3.3. Construir y levantar los servicios

Desde la carpeta `Farmacia`:

```bash
docker compose up --build
```

*(O en segundo plano con `docker compose up -d --build`.)*

Al iniciar sobre una base de datos vacía, el backend ejecuta automáticamente la creación de tablas, migraciones defensivas y carga de datos semilla (usuarios, máquinas, repuestos con movimientos de inventario inicial trazados, tareas, pedidos y reservas).

### 3.4. Verificación rápida de salud

| Servicio | URL | Verificación esperada |
|---|---|---|
| **Frontend (React + Vite)** | `http://localhost:5173` | Pantalla de inicio de sesión. |
| **Backend Health (directo)** | `http://localhost:8000/api/health` | `{"status":"ok","service":"Farmacia API","database":"conectada"}` |
| **Backend vía Proxy Vite** | `http://localhost:5173/api/health` | Misma respuesta JSON (confirma proxy de mismo origen). |
| **Swagger / OpenAPI** | `http://localhost:8000/docs` | Documentación interactiva de endpoints. |
| **PostgreSQL 16** | `localhost:5433` (`farmacia_db`) | Estado `healthy` en `docker compose ps`. |

### 3.5. Ejecución de pruebas automatizadas (opcional)

Desde `Farmacia/backend`:

```bash
# Unitarios puros (204 tests)
uv run pytest tests/unit -v

# Integración HTTP + DB (12 tests)
uv run pytest tests/integration -v

# Concurrencia y rollback real contra PostgreSQL (4 tests, con Docker levantado)
TEST_POSTGRES_URL="postgresql+psycopg://farmacia:farmacia_dev@localhost:5433/farmacia_db" uv run pytest tests/postgres -v
```

---

## 4. Credenciales Demo y Acceso al Sistema

1. Ingresá a `http://localhost:5173`.
2. Completá **Usuario** y **Contraseña** según el perfil a probar y presioná **Iniciar Sesión**.
3. El servidor emite un token JWT válido por **8 horas**; toda acción de escritura lo adjunta automáticamente en la cabecera `Authorization: Bearer <token>`.
4. Para cambiar de usuario, abrí el menú de perfil en la esquina superior derecha del **Navbar** y presioná **Cerrar sesión**.

| Rol | Usuario | Contraseña | Nombre en sistema | Perfil |
|---|---|---|---|---|
| **Operario de Planta** | `operario` | `1234` | Juan Operario | Reporte de incidencias, fotos y QR. |
| **Empleado de Mantenimiento** | `mantenimiento` | `1234` | Carlos Mantenimiento | Tareas, stock, consumo, cotizaciones, pedidos y QR. |
| **Encargado de Mantenimiento** | `encargado` | `1234` | Marta Encargada | Compras, recepciones, catálogos, máquinas/BOM, tareas, triage/cierre y reservas. |
| **Gerencia** | `gerencia` | `1234` | Roberto Gerente | Tableros, estadísticas, telemetría y compras (**solo consulta**). |
| **Gerencia (adicional)** | `pepe` | `1234` | Pepe Gerente | Mismo alcance **solo consulta** de Gerencia. |

---

## 5. Recorrido de los Casos de Uso Centrales (con Resultado Esperado)

### CU-01 — Reportar incidencia con evidencia fotográfica y seguimiento (`OPERARIO`)
* **Pantalla:** **Reportar incidencia** → **Mis incidencias** → **Detalle de Incidencia**.
* **Paso a paso:**
  1. Iniciá sesión como `operario` / `1234` y abrí **Reportar incidencia**.
  2. Elegí una máquina (ej. `SEC-ENV-03`), turno (`Mañana`, `Tarde` o `Noche`), prioridad (`BAJA`, `MEDIA`, `ALTA`, `CRITICA`) y describí la falla.
  3. *(Opcional)* Adjuntá entre 1 y 5 fotos (`JPG`, `PNG` o `WebP`, máximo 5 MB cada una).
  4. Presioná **Enviar incidencia**.
  5. Abrí **Mis incidencias** y hacé clic en el reporte generado.
* **Resultado esperado:**
  * Se persiste la incidencia en PostgreSQL con código correlativo (`INC-XXXX`), estado **`REPORTADA`** y `usuario_reportante_id` tomado automáticamente del JWT del operario.
  * Las imágenes quedan almacenadas en `/uploads/incidencias/...` y visibles en **Detalle de Incidencia** incluso al recargar o consultar desde otro cliente.
  * Se registra una notificación persistida de tipo `incidente` (RN-09).

### CU-02 — Escaneo de código QR o de barras (`OPERARIO` / `MANTENIMIENTO`)
* **Pantalla:** **Escanear códigos QR o de barras**.
* **Paso a paso:**
  1. Abrí **Escanear códigos QR o de barras**.
  2. Presioná **Activar cámara** (en `localhost`/HTTPS), **Escanear desde foto** (en móvil HTTP) o elegí un código de ejemplo (`SKU-6204-2R`, `SKU-VLV-420`, `MAQ-001`, `SKU-INEXISTENTE`).
* **Resultado esperado:**
  * El sistema consulta `GET /api/v1/scanner/{codigo}` en tiempo real.
  * Para un **repuesto**, muestra SKU, nombre, semáforo de estado, **Stock físico**, **Disponible libre** (con cantidad reservada), **Stock mínimo** y **Ubicación**.
  * Para una **máquina**, muestra código, nombre, estado, tipo y sector.
  * Para un código inexistente, informa claramente que no se encontró coincidencia en la base de datos.

### CU-03 — Triage, atención técnica y cierre de incidencias (`ENCARGADO` y `MANTENIMIENTO`)
* **Pantalla:** **Gestionar incidencias** → **Detalle de Incidencia**.
* **Paso a paso:**
  1. Con `encargado`, abrí una incidencia en `REPORTADA` y pasala a **`EN_TRIAGE`** (o desde `EN_TRIAGE` a **`RECHAZADA`**).
  2. Con `mantenimiento`, tomá la incidencia en `EN_TRIAGE`, pasala a **`EN_REPARACION`** y al finalizar la reparación marcála como **`RESUELTA`**.
  3. Con `encargado`, validá la resolución y cerrála definitivamente en **`CERRADA`**.
* **Resultado esperado:**
  * Cada transición valida estado origen y rol habilitado en servidor; cualquier salto o rol indebido devuelve `403` o `400/409` sin modificar la DB.
  * Al pasar a `RESUELTA` y `CERRADA`, se persiste automáticamente una notificación `informe_resolucion` (RN-09).

### CU-04 — Consumo real de repuestos en reparación y alerta de umbral (`MANTENIMIENTO` / `ENCARGADO`)
* **Pantalla:** **Registrar repuestos en reparación**.
* **Paso a paso:**
  1. Iniciá sesión como `mantenimiento` y abrí **Registrar repuestos en reparación**.
  2. Seleccioná una incidencia en estado **`EN_REPARACION`** (la máquina asociada se autocompleta en solo lectura).
  3. Seleccioná un repuesto y verificá su resumen real: **Stock Físico**, **Reservado (RN-05)**, **Disponible Libre** y **Umbral Mínimo**.
  4. Ingresá cantidad (`≥ 1` y `≤ disponible_libre`), número de Orden de Trabajo y motivo, y presioná **Descontar repuestos del stock físico**.
* **Resultado esperado:**
  * En una sola transacción con bloqueo de fila (`SELECT ... FOR UPDATE`), se descuenta `disponible`, se crea un `MovimientoStock(CONSUMO)` con el técnico tomado del JWT y se emite notificación `cambio_parte`.
  * Si tras el descuento `disponible_libre <= minimo`, el servidor emite automáticamente la notificación **`alerta_umbral` (RN-02)**, lo informa en pantalla y el repuesto pasa a figurar en `GET /api/v1/repuestos/necesidades`.
  * El consumo aparece en el historial inferior y en **Trazabilidad de Repuesto**.

### CU-05 — Circuito completo de compras y recepción parcial/total (`MANTENIMIENTO` y `ENCARGADO`)
* **Pantallas:** **Reportar faltantes y pedidos de compra** → **Gestionar la lista de compras** / **Registrar cotizaciones** → **Cargar el stock recibido y sus ubicaciones**.
* **Paso a paso:**
  1. Con `mantenimiento`, abrí **Reportar faltantes y pedidos de compra**, elegí repuesto, cantidad, urgencia canónica (**`normal`** o **`urgente`**) y justificación, y enviá el pedido.
  2. Con `encargado`, en **Gestionar la lista de compras**, pasá el pedido de `Pendiente de aprobación` a **`En cotización`**.
  3. Con `mantenimiento`, en **Registrar cotizaciones**, cargá **Proveedor** y **Monto estimado > 0** y guardá.
  4. Con `encargado`, en **Gestionar la lista de compras**, presioná **✓ Aprobar Cotización** → estado **`Aprobado`**.
  5. Con `encargado` (o `mantenimiento`), abrí **Cargar el stock recibido y sus ubicaciones**, seleccioná el pedido aprobado, ingresá una **cantidad parcial** con remito, proveedor y ubicación, y guardá; luego repetí con la **cantidad pendiente restante**.
* **Resultado esperado:**
  * Paso 1 crea `PED-2026-XXXXX` en `Pendiente de aprobación` con solicitante desde JWT y emite aviso `solicitud_compra`.
  * Paso 4 solo permite aprobar si existe cotización válida (`proveedor` no vacío y `monto_estimado > 0`).
  * Paso 5 suma el stock físico y registra un `MovimientoStock(INGRESO)` por cada entrega, visible en **Ver historial de recepciones**; al completar el saldo pendiente, el pedido pasa automáticamente a **`Recibido`** y bloquea recepciones adicionales (`409`).

### CU-06 — Reservas de repuestos (RN-05) y ejecución de mantenimiento preventivo (RN-10)
* **Pantallas / Endpoints:** **Mis tareas asignadas**, **Liberar Reservas** (`/api/v1/reservas`).
* **Paso a paso:**
  1. Se registra una reserva activa (ej. `3` unidades sobre `10` físicas) vinculada a una máquina o a una tarea preventiva (`tarea_id`).
  2. **Opción A — Ejecución preventiva (RN-10):** `mantenimiento` actualiza la tarea preventiva vinculada a **progreso `100%`** en **Mis tareas asignadas** (o ejecuta `POST /api/v1/reservas/{id}/ejecutar`).
  3. **Opción B — Liberación de emergencia (RN-05):** `encargado` abre **Liberar Reservas**, ingresa un motivo obligatorio y autoriza la liberación (`PATCH /api/v1/reservas/{id}/liberar`).
* **Resultado esperado:**
  * Mientras está `Activa`, la reserva reduce el `disponible_libre` (`10 − 3 = 7`) y protege esas `3` unidades frente a consumos de otras incidencias en todos los clientes.
  * Con **Opción A (RN-10)**: en una única transacción atómica, el stock físico baja de `10` a `7`, el reservado pasa a `0`, la reserva pasa a **`Consumida`**, la tarea queda **`Completada`**, se crea `MovimientoStock(CONSUMO)` y se emiten los avisos correspondientes. Reintentar la ejecución devuelve `409` sin doble descuento.
  * Con **Opción B (RN-05)**: solo `ENCARGADO` puede liberar (otros roles reciben `403`); la reserva pasa a **`Liberada`** con `autorizado_por` del JWT y se emite un aviso persistido `liberacion_reserva`.

### CU-07 — Alta de nueva maquinaria con BOM sin stock inventado (RN-07) (`ENCARGADO`)
* **Pantalla:** **Equipos → Nueva máquina** (`AltaMaquinaria`) y **Gestionar repuestos** / **Gestionar máquinas**.
* **Paso a paso:**
  1. Con `encargado`, abrí **Equipos → Nueva máquina**.
  2. Completá código único, criticidad, nombre, tipo, sector y responsable.
  3. Presioná **Registrar Máquina y Generar Repuestos (RN-07)**.
* **Resultado esperado:**
  * En una sola transacción atómica se registra la máquina y sus 3 repuestos críticos en catálogo, todos iniciando con **Stock inicial: `0`** y su umbral mínimo configurado (sin crear unidades físicas ficticias).
  * Los nuevos repuestos aparecen inmediatamente en **Necesidades de Reposición** listos para comprarse e ingresarse por remito/movimiento.
  * Si ocurre cualquier error durante la creación del BOM, el rollback garantiza que no queden máquinas ni repuestos parciales en la base de datos.

### CU-08 — Delegación y seguimiento de tareas (`ENCARGADO` y `MANTENIMIENTO`)
* **Pantallas:** **Delegar tareas y supervisar su cumplimiento** (`ENCARGADO`) y **Mis tareas asignadas** (`MANTENIMIENTO`).
* **Paso a paso:**
  1. Con `encargado`, creá una tarea seleccionando código único, título, máquina activa, técnico activo (`MANTENIMIENTO`), tipo (`Preventivo`/`Correctivo`/`Predictivo`), prioridad y fecha límite.
  2. Con `mantenimiento`, abrí **Mis tareas asignadas**, actualizá el progreso (`0% → 50% → 100%`) y agregá observaciones.
* **Resultado esperado:**
  * La tarea pasa automáticamente de `Pendiente` a `En Curso` (`1–99%`) y a `Completada` (`100%`), disparando RN-10 si tenía reservas preventivas asociadas.
  * El encargado visualiza el avance actualizado en tiempo real.

### CU-09 — Monitoreo ejecutivo, estadísticas y seguimiento de compras (`GERENCIA` — solo consulta)
* **Pantallas:** **Consultar tableros de seguimiento**, **Visualizar incidencias y reparaciones planificadas**, **Consultar el estado de las máquinas**, **Ver estadísticas e históricos** y **Consultar compras y pedidos de repuestos**.
* **Paso a paso:**
  1. Iniciá sesión como `gerencia` / `1234`.
  2. Recorré el tablero principal (semáforo de flota, OEE promedio, incidencias abiertas), los filtros combinados de máquinas por sector/estado, las métricas históricas (`MTBF`, `MTTR`, tasa de averías, ranking de repuestos y costos por sector) y el panel de compras.
* **Resultado esperado:**
  * Toda la información refleja el estado persistido en PostgreSQL en modo **solo lectura** (sin botones de aprobar/rechazar compras ni de dar de alta máquinas).
  * Cualquier intento de mutación directa contra la API con el token de `GERENCIA` devuelve **`HTTP 403 Forbidden`** sin alterar la base de datos.

---

## 6. Reglas de Negocio (RN-01 a RN-10) y Casos Borde

### Resumen de Reglas de Negocio

| Código | Regla | Garantía de servidor |
|---|---|---|
| **RN-01** | Consumo real en reparación | Exige incidencia `EN_REPARACION`, máquina coincidente, `cantidad >= 1` y `cantidad <= disponible_libre`. |
| **RN-02** | Alerta de umbral mínimo | Emitida en servidor al quedar `disponible_libre <= minimo` por consumo, ejecución o reserva directa. |
| **RN-03** | Lista de necesidades derivada | Calculada en vivo desde PostgreSQL (`/api/v1/repuestos/necesidades`), sin tabla duplicada ni mocks. |
| **RN-04** | Compras y urgencia canónica | Urgencia estricta `normal` / `urgente`; estados unificados con cotización obligatoria antes de aprobar. |
| **RN-05** | Reserva protegida y liberación | Bloquea consumo de unidades reservadas; liberación exclusiva de `ENCARGADO` con motivo y aviso `liberacion_reserva`. |
| **RN-07** | Alta de máquina y BOM atómico | Alta de máquina + BOM en una sola transacción; repuestos nuevos inician con `disponible = 0`. |
| **RN-08** | Recepción trazada | Todo ingreso físico genera `MovimientoStock(INGRESO)`; recepciones parciales y cierre automático a `Recibido`. |
| **RN-09** | Notificaciones de dominio | Persistidas en tabla `notificaciones` en la misma transacción del evento que las origina. |
| **RN-10** | Ejecución preventiva atómica | Descuento físico + cambio a `Consumida` + `MovimientoStock` + avisos en una sola transacción, tanto directa como al completar tarea al `100%`. |

### Casos Borde Verificados

| Escenario / Caso borde | Comportamiento esperado del sistema | Código HTTP |
|---|---|---|
| **Escritura anónima (sin token JWT)** en cualquier endpoint de dominio | Rechazo inmediato antes de tocar la base de datos; DB intacta. | `401 Unauthorized` |
| **Rol indebido** (ej. `GERENCIA` aprobando pedido, `MANTENIMIENTO` liberando reserva, `OPERARIO` ingresando stock) | Rechazo por guard de servidor; DB intacta. | `403 Forbidden` |
| **Consumo que invade stock reservado** (ej. físico `5`, reservado `4`, consumo `2`) | Se rechaza porque `disponible_libre = 1 < 2`; stock físico queda en `5`, sin movimiento. | `409 Conflict` |
| **Consumo o reserva directa que alcanza umbral** (ej. físico `10`, mínimo `3`, reserva `7` → libre `3`) | Se persiste la operación, se emite `alerta_umbral` en DB y el repuesto aparece en `/repuestos/necesidades`. | `201 Created` |
| **Doble ejecución de reserva RN-10** (secuencial o concurrente en PostgreSQL) | Solo la primera descuenta (`10 → 7`); la segunda falla con `409` gracias a `SELECT ... FOR UPDATE`, sin doble descuento. | `200 OK` + `409 Conflict` |
| **Carrera por la última unidad disponible** (dos consumos simultáneos con stock `1`) | Solo un consumo tiene éxito (`1 → 0`); el segundo recibe `409` y el stock nunca queda negativo. | `201 Created` + `409 Conflict` |
| **Doble recepción de compra** (secuencial o concurrente tras completar el pedido) | Solo la recepción que completa el saldo suma stock y pasa a `Recibido`; la repetida recibe `409` sin duplicar stock. | `201 Created` + `409 Conflict` |
| **Fallo intermedio en RN-10 o al completar tarea vinculada** | `rollback()` completo: stock físico, reserva (`Activa`), tarea y tabla de movimientos quedan intactos. | Error revertido |
| **Fallo al persistir el BOM en alta de maquinaria** (ej. código duplicado en BOM) | `rollback()` completo: no se guarda la máquina ni ningún repuesto parcial. | `409 Conflict` |
| **Intento de aprobar compra sin cotización válida** (`proveedor` vacío o `monto_estimado <= 0`, o salto `Pendiente → Aprobado`) | Rechazo en validación/servicio; el estado del pedido no cambia. | `422` / `409` |
| **Urgencia fuera del contrato canónico** (ej. `"prioridad_inventada"`) | Rechazo por validación de esquema; solo se aceptan valores canónicos (`normal` / `urgente`). | `422 Unprocessable Entity` |
| **Suplantación de autor en payload** (`usuario_id`, `solicitante` o `tecnico` falsos) | El servidor ignora el campo del body y guarda la identidad real extraída del token JWT. | `201 Created` (autor real) |
| **Subida de fotos inválida** (más de 5 fotos, archivo > 5 MB, vacío o formato no JPG/PNG/WebP) | Rechazo con mensaje claro; si falla el commit, se eliminan del disco los archivos temporales escritos. | `400 Bad Request` |
| **Retroceso de progreso de tarea por técnico** o edición de tarea ajena | Un técnico no puede bajar su progreso registrado ni modificar tareas asignadas a otro técnico. | `400` / `403` |

---

## 7. Acceso Móvil y Lector QR

1. Conectá el celular a la misma red Wi-Fi que la PC servidor.
2. Obtené la IP local de la PC (ej. `192.168.1.50`) y abrí en el navegador del celular: `http://192.168.1.50:5173`.
3. Todas las llamadas a la API y fotos (`/api/...`, `/uploads/...`) pasan por el **proxy de mismo origen** de Vite (`VITE_API_URL` vacío en `.env`), y el backend autoriza orígenes LAN mediante `CORS_ORIGIN_REGEX`.
4. **Cámara QR en móvil:**
   * En **HTTP** sobre red local, los navegadores bloquean el stream en vivo (`window.isSecureContext === false`). La pantalla detecta automáticamente esta condición, muestra un aviso explicativo y habilita el botón **Escanear desde foto** (`capture="environment"` + decodificación de archivo `Html5Qrcode.scanFile`).
   * Para habilitar cámara en vivo desde el celular en red local, configurá certificados TLS en Vite (`VITE_HTTPS=true`, `VITE_SSL_KEY`, `VITE_SSL_CERT`).

---

## 8. Limitaciones Conocidas

1. **Cámara en vivo en red local requiere HTTPS:** Por política de seguridad de los navegadores modernos (`MediaDevices.getUserMedia`), el escaneo en vivo desde un teléfono conectado por IP LAN exige servir el frontend con certificado HTTPS válido o aceptado. Sobre HTTP funciona el fallback **Escanear desde foto**.
2. **Notificaciones persistidas en buzón interno (sin SMTP externo):** Los eventos de dominio (RN-09) se persisten de forma transaccional en PostgreSQL y se consultan vía `/api/v1/notificaciones` y la pantalla de buzón; no se envían correos electrónicos reales hacia servidores SMTP externos en el entorno académico.
3. **Credenciales y usuarios semilla para entorno demo:** Los usuarios precargados (`1234`) están pensados únicamente para evaluación y demostración; en un despliegue productivo deben reemplazarse y gestionarse mediante un módulo de administración de cuentas.
4. **Historial base complementario en estadísticas:** El módulo de estadísticas históricas combina registros reales de PostgreSQL (máquinas, incidencias, consumos y montos de pedidos) con una serie semestral base de referencia para permitir visualizar tendencias cuando la base se inicia en blanco.
5. **Almacenamiento local de fotografías:** Las imágenes de incidencias se guardan en el volumen Docker `incidencias_fotos` (`/app/uploads/incidencias`); en producción multi-nodo requeriría almacenamiento de objetos compartido (ej. S3/GCS).
6. **Datos maestros sin eliminación física:** Máquinas y repuestos aplican baja lógica (`activo = false`) para preservar la integridad referencial e histórica de movimientos, pedidos e incidencias.

---

## 9. Resolución de Problemas Frecuentes

| Síntoma / Error | Causa probable | Solución |
|---|---|---|
| **Backend no inicia (`Configuración insegura: JWT_SECRET...`)** | Falta `Farmacia/backend/.env` o `JWT_SECRET` tiene menos de 32 caracteres. | Copiá `backend/.env.example` a `backend/.env` y definí una clave de ≥ 32 caracteres. |
| **`401 Unauthorized` o sesión cerrada** | Token vencido (8 h), sin cabecera `Authorization` o cambio de `JWT_SECRET` sin `JWT_SECRET_PREVIOUS`. | Volvé a iniciar sesión en `http://localhost:5173`. |
| **`403 Forbidden`** | El rol autenticado no tiene permiso para esa acción (ej. `GERENCIA` intentando modificar pedidos). | Verificá la [Matriz de Permisos](#2-roles-y-matriz-de-permisos) e ingresá con el rol habilitado. |
| **`409 Conflict` al consumir stock** | La cantidad supera el `disponible_libre` por reservas activas (RN-05) o la incidencia no está en `EN_REPARACION`. | Revisá las reservas activas o el estado de la incidencia; solicitá liberación al `ENCARGADO` si corresponde. |
| **`409 Conflict` al aprobar compra / recibir / ejecutar reserva** | Falta cotización válida, salto de estado no permitido, pedido ya `Recibido` o reserva ya procesada. | Recargá la pantalla y verificá el estado actual antes de reintentar. |
| **Puerto `5432` ocupado en el host** | PostgreSQL local corriendo en la máquina host. | El `docker-compose.yml` ya expone PostgreSQL en el puerto **`5433`** del host (`5433:5432`) para evitar conflictos. |

---

## 10. Changelog

### `[2.0.0]` — Cierre integral de auditoría (NI-01 a NI-06), pruebas y CI
* **Seguridad y permisos (NI-01 / NI-02):**
  * Protegidas todas las escrituras de dominio con JWT + `requerir_roles(...)` (`401` anónimo, `403` rol indebido, DB intacta).
  * Validación de rol por transición en el ciclo de vida de incidencias.
  * Rol `GERENCIA` restringido estrictamente a **solo consulta** en backend y frontend; eliminadas las rutas bypass de aprobación/decisión masiva de compras.
  * Unificada la máquina de estados de compras con validación obligatoria de `proveedor` y `monto_estimado > 0`.
* **Inventario, reservas y alta/BOM (NI-03 / NI-04 / NI-05):**
  * Persistidas las reservas en PostgreSQL (`reservas_repuesto`) con cálculo en vivo de `disponible_libre`, protección frente a consumos y liberación exclusiva de `ENCARGADO` con aviso RN-05.
  * Implementada ejecución atómica RN-10 tanto por endpoint directo (`POST /api/v1/reservas/{id}/ejecutar`) como automáticamente al completar tareas preventivas vinculadas (`progreso = 100%`), con rollback completo ante fallos y bloqueo de doble descuento.
  * Refactorizado `crear_con_bom` (RN-07) en una única transacción atómica creando necesidades con `disponible = 0` (sin stock inventado) y rollback total ante error de BOM.
  * Unificados los avisos de dominio (`notificaciones` en PostgreSQL) y la vista derivada de necesidades (`GET /api/v1/repuestos/necesidades`); eliminados todos los mocks residuales del frontend.
* **Configuración, autoría y acceso móvil (NI-06):**
  * Eliminado fallback JWT hardcodeado; exigido `JWT_SECRET` externo (≥ 32 chars) con soporte de rotación `JWT_SECRET_PREVIOUS`; desversionados los archivos `.env` y agregado `.gitignore`.
  * Autoría derivada exclusivamente del token JWT en incidencias, compras, consumos y reservas.
  * Normalizada urgencia canónica `normal` / `urgente` con migración defensiva de esquema.
  * Habilitado acceso móvil vía proxy de mismo origen en Vite, CORS LAN, soporte HTTPS opcional y fallback **Escanear desde foto** en el lector QR.
* **Testing y CI:**
  * Clasificadas las pruebas en 3 suites reales: **204 unitarios puros** (`tests/unit/`), **12 integración HTTP/DB** (`tests/integration/`) y **4 concurrencia/rollback real en PostgreSQL** (`tests/postgres/`).
  * Incorporado workflow de GitHub Actions (`.github/workflows/ci.yml`) ejecutando las 3 suites con servicio `postgres:16` y build de TypeScript/Vite.
* **Documentación:**
  * Publicado el entregable final `docs/manual_usuario.md`.

### `[1.0.0]` — Corte de auditoría 27/11/2026 (`SHA 9af076b5`)
* Incorporación de backend multicapa FastAPI + PostgreSQL + Docker Compose.
* Consumo con lock y transacción, pedidos de compra, recepciones parciales/totales, evidencias fotográficas, tareas y tablero ejecutivo.
* Limpieza de SPAs residuales y dependencias versionadas de M5.

### `[0.1.0]` — Hito M5
* Prototipo inicial de frontend SPA sin backend persistente ni orquestación con Docker Compose.
