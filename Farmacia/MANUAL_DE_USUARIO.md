# Manual de Usuario y Operación — Sistema de Gestión de Mantenimiento y Stock (Pharma)

| Campo | Detalle |
|---|---|
| **Código de documento** | `DOC-PHARMA-MU-001` |
| **Versión del sistema** | `2.0.0` |
| **Estado** | Vigente — Entrega final en `main` |
| **Plataforma** | React + TypeScript + Vite · FastAPI + SQLModel · PostgreSQL 16 · Docker Compose |
| **Público objetivo** | Operarios de Planta, Técnicos de Mantenimiento, Encargados de Mantenimiento, Gerencia y Administradores de Entorno |
| **Resolución soportada** | Escritorio PC (`1366×850` o superior) y Dispositivos Móviles (`390×844` responsive) |

---

## Tabla de Contenidos

1. [Propósito, Alcance y Arquitectura del Sistema](#1-propósito-alcance-y-arquitectura-del-sistema)
2. [Glosario Operativo y Fórmulas de Negocio](#2-glosario-operativo-y-fórmulas-de-negocio)
3. [Instalación, Configuración Segura y Puesta en Marcha (`docker compose up --build`)](#3-instalación-configuración-segura-y-puesta-en-marcha-docker-compose-up---build)
4. [Acceso al Sistema, Credenciales Demo y Navegación](#4-acceso-al-sistema-credenciales-demo-y-navegación)
5. [Segregación de Roles y Matriz Completa de Permisos (RBAC)](#5-segregación-de-roles-y-matriz-completa-de-permisos-rbac)
6. [Manual Operativo — Rol: Operario de Planta (`OPERARIO`)](#6-manual-operativo--rol-operario-de-planta-operario)
7. [Manual Operativo — Rol: Empleado de Mantenimiento (`MANTENIMIENTO`)](#7-manual-operativo--rol-empleado-de-mantenimiento-mantenimiento)
8. [Manual Operativo — Rol: Encargado de Mantenimiento (`ENCARGADO`)](#8-manual-operativo--rol-encargado-de-mantenimiento-encargado)
9. [Manual Operativo — Rol: Gerencia / Administración (`GERENCIA`)](#9-manual-operativo--rol-gerencia--administración-gerencia)
10. [Flujos Integrados de Punta a Punta (Guía de Operación y Demostración)](#10-flujos-integrados-de-punta-a-punta-guía-de-operación-y-demostración)
11. [Reglas de Negocio (RN-01 a RN-10), Máquinas de Estado y Casos Borde](#11-reglas-de-negocio-rn-01-a-rn-10-máquinas-de-estado-y-casos-borde)
12. [Operación en Dispositivos Móviles (Wi-Fi LAN, Proxy, HTTPS y Lector QR)](#12-operación-en-dispositivos-móviles-wi-fi-lan-proxy-https-y-lector-qr)
13. [Referencia Técnica de la API REST, Estrategia de Pruebas y CI](#13-referencia-técnica-de-la-api-rest-estrategia-de-pruebas-y-ci)
14. [Limitaciones Conocidas y Recomendaciones para Producción](#14-limitaciones-conocidas-y-recomendaciones-para-producción)
15. [Diagnóstico y Resolución de Problemas Frecuentes (Troubleshooting)](#15-diagnóstico-y-resolución-de-problemas-frecuentes-troubleshooting)
16. [Changelog](#16-changelog)

---

## 1. Propósito, Alcance y Arquitectura del Sistema

### 1.1. Propósito del sistema
En una planta industrial farmacéutica, la continuidad operativa de líneas críticas (blisteras, envasadoras rotativas, prensas hidráulicas, lavadoras de ampollas, reactores y servicios centrales) depende directamente de la coordinación entre producción, mantenimiento, depósito de repuestos y compras. Cuando estos circuitos se gestionan con planillas aisladas o comunicación informal aparecen cuatro riesgos críticos: pérdida de trazabilidad de fallas, quiebres inesperados de stock, uso indebido de piezas reservadas para mantenimiento preventivo y aprobaciones sin control presupuestario ni segregación de roles.

**Pharma** resuelve estos problemas ofreciendo una plataforma web unificada con respaldo transaccional en PostgreSQL que garantiza:
* **Identidad y segregación estricta en servidor:** Ninguna escritura ocurre sin token JWT válido ni fuera del rol autorizado.
* **Integridad de inventario bajo concurrencia:** Todo movimiento de stock, reserva y ejecución preventiva opera mediante transacciones ACID y bloqueo de fila (`SELECT ... FOR UPDATE`).
* **Fuente única de verdad:** Alertas de umbral mínimo, necesidades de reposición, reservas, trazabilidad y tablero ejecutivo se derivan directamente desde PostgreSQL, eliminando divergencias entre interfaz y API.
* **Operabilidad en piso de planta:** Interfaz responsive para PC y celulares en red local, con escáner QR/barras y captura fotográfica de evidencias.

### 1.2. Alcance funcional
El sistema abarca los siguientes dominios operativos:

| Dominio | Capacidades incluidas |
|---|---|
| **Seguridad y Auditoría** | Inicio de sesión con `bcrypt` + JWT (8 h), rotación de secretos (`JWT_SECRET_PREVIOUS`), guards de rol en todas las escrituras y autoría derivada del token. |
| **Incidencias y Evidencias** | Reporte de fallas con hasta 5 fotografías validadas (`JPG`/`PNG`/`WebP`), flujo controlado por rol (`REPORTADA → EN_TRIAGE → EN_REPARACION → RESUELTA → CERRADA` / `RECHAZADA`). |
| **Almacén y Trazabilidad** | ABM de repuestos (iniciando siempre en `disponible = 0`), ingresos trazados por remito, consumos imputados a incidencias en reparación e historial cronológico completo. |
| **Reservas y Preventivos** | Reservas persistidas en PostgreSQL (`Activa` / `Liberada` / `Consumida`), protección del disponible libre, liberación exclusiva del Encargado con aviso (RN-05) y ejecución atómica RN-10 directa o al completar tareas preventivas al 100%. |
| **Compras y Reposición** | Vista derivada de necesidades (`/repuestos/necesidades`), solicitudes con urgencia canónica (`normal` / `urgente`), cotización obligatoria por Mantenimiento, aprobación por Encargado y recepciones parciales o totales (RN-08). |
| **Parque de Máquinas y BOM** | Catálogo maestro con telemetría operativa y alta atómica de nueva maquinaria generando su lista BOM de repuestos críticos con stock inicial `0` (RN-07). |
| **Notificaciones** | Buzón persistido en base de datos para eventos de dominio (`incidente`, `cambio_parte`, `solicitud_compra`, `informe_resolucion`, `alerta_umbral`, `liberacion_reserva`). |
| **Lector QR / Barras** | Resolución en tiempo real de códigos de repuestos y máquinas desde cámara en vivo, fotografía móvil o simulador de pruebas. |
| **Control Ejecutivo (Gerencia)** | Tablero de disponibilidad y OEE, auditoría de incidencias/preventivos, telemetría por sector, estadísticas históricas (`MTBF`, `MTTR`, tasa de averías, costos) y consulta de compras en modo **solo lectura**. |

### 1.3. Arquitectura técnica

```mermaid
flowchart LR
    subgraph Clientes["Clientes Web (Escritorio PC y Mobile)"]
        SPA["SPA React + TypeScript"]
    end

    subgraph ContenedorFront["farmacia_frontend (:5173)"]
        VITE["Vite Server + Proxy (/api y /uploads)"]
    end

    subgraph ContenedorBack["farmacia_backend (:8000)"]
        GUARD["Auth JWT + requerir_roles"]
        CTRL["Controllers REST (/api/v1)"]
        SVC["Services (Reglas RN-01..RN-10 y Transacciones)"]
        REPO["Repositories (SQLModel + FOR UPDATE)"]
    end

    subgraph ContenedorDB["farmacia_db (:5433 -> 5432)"]
        PG[("PostgreSQL 16 (farmacia_db)")]
        VOL[("Volumen incidencias_fotos")]
    end

    SPA --> VITE
    VITE --> GUARD
    GUARD --> CTRL
    CTRL --> SVC
    SVC --> REPO
    REPO --> PG
    SVC --> VOL
```

### 1.4. Modelo conceptual de datos

```mermaid
erDiagram
    USUARIO ||--o{ INCIDENCIA : reporta
    USUARIO ||--o{ TAREA : ejecuta
    MAQUINA ||--o{ INCIDENCIA : presenta
    MAQUINA ||--o{ TAREA : requiere
    INCIDENCIA ||--o{ FOTO_INCIDENCIA : adjunta
    INCIDENCIA ||--o{ MOVIMIENTO_STOCK : consume
    REPUESTO ||--o{ MOVIMIENTO_STOCK : registra
    REPUESTO ||--o{ PEDIDO_COMPRA : solicita
    REPUESTO ||--o{ RESERVA_REPUESTO : aparta
    TAREA ||--o{ RESERVA_REPUESTO : vincula
    PEDIDO_COMPRA ||--o{ MOVIMIENTO_STOCK : recibe
    REPUESTO ||--o{ NOTIFICACION : origina
    INCIDENCIA ||--o{ NOTIFICACION : origina
    PEDIDO_COMPRA ||--o{ NOTIFICACION : origina
```

---

## 2. Glosario Operativo y Fórmulas de Negocio

| Término | Definición y fórmula aplicada en el sistema | Ejemplo práctico |
|---|---|---|
| **Stock Físico (`disponible`)** | Unidades totales presentes físicamente en depósito. Solo se modifica mediante `MovimientoStock` (`INGRESO` o `CONSUMO`). | Hay `10` rodamientos en el estante A-2. |
| **Stock Reservado (`reservado`)** | Suma de cantidades de todas las reservas del repuesto con `estado = Activa`. | Hay `4` rodamientos apartados para un preventivo programado. |
| **Stock Disponible Libre (`disponible_libre`)** | $\text{disponible\_libre} = \max(0,\; \text{disponible} - \text{reservado})$. Es el límite real para consumos correctivos y nuevas reservas. | `10 − 4 = 6` unidades libres para correctivos. |
| **Semáforo de Stock** | Calculado sobre `disponible_libre`: `Agotado` (`= 0`), `Stock Bajo` (`1 .. minimo`), `Disponible` (`> minimo`). | Si `minimo = 6` y `disponible_libre = 6` → **Stock Bajo**. |
| **Déficit y Reposición Sugerida** | $\text{déficit} = \max(0,\; \text{minimo} - \text{disponible\_libre})$. Si es crítico (`disponible_libre <= minimo`), la reposición sugerida es $\max(\text{déficit} \times 2,\; 5)$. | Si `minimo = 5` y `disponible_libre = 2` → déficit `3`, sugerido `6`. |
| **Nivel de Cobertura (%)** | $\text{cobertura} = \text{round}\left(\frac{\text{repuestos normales}}{\text{total repuestos activos}} \times 100\right)$ (`100%` si el catálogo está vacío). | `8` normales de `10` totales → `80%`. |
| **Urgencia Canónica** | Valores estrictos permitidos en pedidos de compra: `normal` o `urgente`. | Cualquier valor fuera del contrato devuelve `422`. |
| **BOM (Bill of Materials)** | Lista de repuestos críticos generada al dar de alta una máquina nueva (RN-07). Inicia siempre con `disponible = 0`. | Alta de blistera genera 3 repuestos críticos con stock `0` y mínimo sugerido. |
| **MTBF (horas)** | $\text{MTBF} = \frac{\text{horas operativas totales}}{\max(1,\; \text{fallas del semestre})}$. Mide confiabilidad entre fallas. | `40570 / 54 = 751.3 h`. |
| **MTTR (horas)** | $\text{MTTR} = \frac{\text{horas de parada acumuladas}}{\max(1,\; \text{fallas del semestre})}$. Mide velocidad promedio de recuperación. | `79.0 / 54 = 1.46 h`. |
| **Tasa de Averías (%)** | $\text{Tasa} = \frac{\text{horas de parada}}{\max(1,\; \text{horas operativas})} \times 100$. | `(79 / 40570) * 100 = 0.19%`. |
| **OEE Promedio (%)** | Promedio simple del indicador OEE de las máquinas activas (`0%–100%`). | Flota con `80%` y `90%` → `85.0%`. |
| **Autoría JWT** | Identificación server-side del usuario autenticado a partir del claim `sub` del token Bearer. | Un payload con `usuario_id: 999` es ignorado; se guarda el ID real del token. |
| **Baja Lógica (`activo = false`)** | Ocultamiento operativo de máquinas o repuestos sin borrar filas ni historiales referenciados. | Un repuesto desactivado conserva íntegra su trazabilidad previa. |

---

## 3. Instalación, Configuración Segura y Puesta en Marcha (`docker compose up --build`)

### 3.1. Requisitos previos
* **Docker Engine** (v24+) y **Docker Compose** (v2+).
* **Puertos disponibles en el host:**
  * `5173`: Servidor frontend Vite.
  * `8000`: API FastAPI / Swagger UI.
  * `5433`: PostgreSQL 16 (mapeado al puerto interno `5432` del contenedor).
* *(Opcional, solo para ejecutar pruebas fuera de Docker)*: Python `3.12+`, `uv` y Node.js `20+`.

### 3.2. Preparación de variables de entorno externas

> [!IMPORTANT]
> Por seguridad (NI-06), los archivos `.env` con secretos **no están versionados en Git** (se excluyen en `Farmacia/.gitignore`). En cada instalación nueva debés crearlos a partir de las plantillas `.env.example`.

```bash
cd Farmacia
cp backend/.env.example backend/.env
cp mi-primera-spa/.env.example mi-primera-spa/.env
```

Generá una clave criptográfica fuerte de 64 caracteres hexadecimales para `JWT_SECRET`:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

Editá `Farmacia/backend/.env` con tu clave generada:

```env
DATABASE_URL=postgresql+psycopg://farmacia:farmacia_dev@db:5432/farmacia_db
JWT_SECRET=<pegar-aqui-la-clave-generada-de-al-menos-32-caracteres>
JWT_SECRET_PREVIOUS=
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,https://localhost:5173
CORS_ORIGIN_REGEX=^https?://(localhost|127\.0\.0\.1|10\.\d+\.\d+\.\d+|172\.(1[6-9]|2\d|3[0-1])\.\d+\.\d+|192\.168\.\d+\.\d+)(:\d+)?$
```

#### Diccionario de variables de entorno

| Archivo | Variable | Obligatoria | Descripción |
|---|---|:---:|---|
| `backend/.env` | `DATABASE_URL` | Sí | URL de conexión SQLAlchemy/psycopg hacia PostgreSQL. |
| `backend/.env` | `JWT_SECRET` | **Sí (≥ 32 chars)** | Secreto activo para firmar y validar JWT (`HS256`). El backend se niega a iniciar si falta o es menor a 32 caracteres. |
| `backend/.env` | `JWT_SECRET_PREVIOUS` | No | Clave previa aceptada temporalmente solo para decodificar tokens emitidos antes de una rotación. |
| `backend/.env` | `CORS_ORIGINS` | No | Lista separada por comas de orígenes web autorizados explícitamente. |
| `backend/.env` | `CORS_ORIGIN_REGEX` | No | Expresión regular que autoriza acceso LAN HTTP/HTTPS desde celulares y tablets. |
| `mi-primera-spa/.env` | `VITE_API_URL` | No (dejar vacío) | Vacío habilita rutas relativas (`/api`, `/uploads`) a través del proxy Vite, eliminando referencias a `localhost:8000`. |
| `mi-primera-spa/.env` | `VITE_PROXY_TARGET` | No | Destino interno del proxy Vite (`http://backend:8000` en Compose). |
| `mi-primera-spa/.env` | `VITE_HTTPS` | No | `true` habilita TLS en Vite junto con `VITE_SSL_KEY` y `VITE_SSL_CERT`. |

### 3.3. Construcción y arranque del stack

Desde `Farmacia/`:

```bash
docker compose up --build
```

*(Para correr en segundo plano: `docker compose up -d --build`.)*

#### Secuencia automática de inicialización (base de datos vacía)
1. `farmacia_db` (PostgreSQL 16) inicia y responde saludable a `pg_isready`.
2. `farmacia_backend` (FastAPI) ejecuta su rutina de arranque (`lifespan`):
   * Crea el esquema completo (`SQLModel.metadata.create_all`).
   * Ejecuta migraciones defensivas idempotentes (`ALTER TABLE ... ADD COLUMN IF NOT EXISTS` y normalización de `pedidos_compra.prioridad` a `normal`/`urgente`).
   * Ejecuta la semilla inicial **solo si las tablas están vacías**: 5 usuarios, 6 máquinas, 4 repuestos base (con sus `MovimientoStock(INGRESO)` iniciales trazados para cada repuesto con existencia > 0), 4 tareas, pedidos de compra y 3 reservas (`RES-2026-002` vinculada a la tarea preventiva `TAR-2026-082`).
3. `farmacia_frontend` (Vite) levanta en `0.0.0.0:5173` con proxy activo hacia `http://backend:8000`.

### 3.4. Checklist de verificación post-despliegue

Ejecutá estas comprobaciones rápidas para confirmar que el despliegue quedó operativo al 100%:

| # | Verificación | Comando / URL | Resultado esperado |
|---:|---|---|---|
| 1 | Estado de contenedores | `docker compose ps` | `farmacia_db` (`healthy`), `farmacia_backend` (`running`), `farmacia_frontend` (`running`). |
| 2 | Salud de la API directa | `curl http://localhost:8000/api/health` | `{"status":"ok","service":"Farmacia API","database":"conectada"}` |
| 3 | Salud vía Proxy Vite | `curl http://localhost:5173/api/health` | Misma respuesta JSON (confirma enrutamiento de mismo origen). |
| 4 | Seguridad anónima (NI-01) | `curl -i -X POST http://localhost:8000/api/v1/repuestos -H "Content-Type: application/json" -d '{}'` | `HTTP/1.1 401 Unauthorized` |
| 5 | Documentación OpenAPI | `http://localhost:8000/docs` | Carga Swagger UI con todos los grupos de endpoints. |
| 6 | Interfaz Web | `http://localhost:5173` | Pantalla de Login operativa. |

### 3.5. Operación diaria, rotación de secretos y backup

```bash
# Ver logs en vivo
docker compose logs -f backend frontend

# Reiniciar limpio desde base vacía (recrea esquema y semilla)
docker compose down -v && docker compose up --build

# Generar backup lógico SQL de PostgreSQL
docker compose exec db pg_dump -U farmacia farmacia_db > backup_farmacia.sql

# Restaurar un backup SQL
docker compose exec -T db psql -U farmacia -d farmacia_db < backup_farmacia.sql
```

> [!TIP]
> **Rotación segura de `JWT_SECRET` sin expulsar usuarios conectados:**
> 1. Mové el valor actual de `JWT_SECRET` a `JWT_SECRET_PREVIOUS` en `backend/.env`.
> 2. Generá una nueva clave de ≥ 32 caracteres para `JWT_SECRET`.
> 3. Recreá el contenedor backend (`docker compose up -d --force-recreate backend`).
> 4. Tras 8 horas (vencimiento máximo de tokens anteriores), vaciá `JWT_SECRET_PREVIOUS`.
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

## 4. Acceso al Sistema, Credenciales Demo y Navegación

### 4.1. Inicio de sesión
1. Abrí **`http://localhost:5173`** desde PC o navegador móvil.
2. Ingresá **Usuario** (no distingue mayúsculas/minúsculas) y **Contraseña**.
3. Presioná **Iniciar Sesión**.

| Vista PC (`1366×850`) | Vista Mobile (`390×844`) |
| :---: | :---: |
| ![Login PC](capturas/01_login_pc.png) | ![Login Mobile](capturas/01_login_mobile.png) |

Al autenticarse correctamente:
* El backend verifica la contraseña contra su hash `bcrypt` (`verificar_password`) y firma un token JWT (`HS256`, vigencia **8 horas**) con `sub` (ID numérico del usuario), `username` y `rol`.
* El frontend guarda el token y lo incluye automáticamente como `Authorization: Bearer <token>` en cada petición de lectura/escritura a través de la capa `api.ts`.

### 4.2. Credenciales Demo Precargadas

| Rol | Usuario | Contraseña | Nombre mostrado | Alcance operativo |
|---|---|---|---|---|
| **Operario de Planta** | `operario` | `1234` | Juan Operario | Reporte de incidencias con fotos, consulta de incidencias propias y escaneo QR. |
| **Empleado de Mantenimiento** | `mantenimiento` | `1234` | Carlos Mantenimiento | Tareas asignadas (RN-10), consumo de repuestos (RN-01), ingresos/recepciones (RN-08), pedidos de compra, cotizaciones, incidencias y QR. |
| **Encargado de Mantenimiento** | `encargado` | `1234` | Marta Encargada | Gestión completa de compras, recepciones, catálogos de máquinas/repuestos, alta BOM (RN-07), delegación de tareas, triage/cierre de incidencias y liberación de reservas (RN-05). |
| **Gerencia / Administración** | `gerencia` | `1234` | Roberto Gerente | **Solo consulta:** tablero ejecutivo, incidencias y preventivos, estado de máquinas, estadísticas históricas y seguimiento de compras. |
| **Gerencia (cuenta auxiliar)** | `pepe` | `1234` | Pepe Gerente | Mismo alcance **solo consulta** que `gerencia`. |

### 4.3. Estructura de navegación (Navbar y Dashboard)
* **Marca `+ Pharma` (extremo izquierdo):** Vuelve al Dashboard principal (**Inicio**) desde cualquier pantalla.
* **Menús agrupados por dominio:** Se muestran únicamente los grupos habilitados para el rol autenticado (`Incidencias`, `Stock`, `Compras`, `Equipos`, `Tareas`, `Seguimiento`). En pantallas móviles (`≤ 768 px`) se agrupan bajo el botón de menú hamburguesa (`☰`).
* **Menú de perfil (extremo derecho):** Muestra avatar con iniciales, nombre completo, rol, turno y la acción **Cerrar sesión** (pide confirmación y limpia la sesión activa).
* **Botón `←` en cabecera de subpantalla:** Permite regresar de forma segura a la vista anterior sin perder el contexto.

---

## 5. Segregación de Roles y Matriz Completa de Permisos (RBAC)

> [!IMPORTANT]
> Ocultar botones en la interfaz no es una medida de seguridad suficiente. En Pharma, **todas las reglas de autorización se validan en el servidor** antes de ejecutar cualquier cambio en PostgreSQL. Todo intento no autenticado devuelve `401 Unauthorized` y todo intento con rol indebido devuelve `403 Forbidden`, garantizando que la base de datos permanezca intacta.

| Módulo y Operación | Endpoint Backend | `OPERARIO` | `MANTENIMIENTO` | `ENCARGADO` | `GERENCIA` |
|---|---|:---:|:---:|:---:|:---:|
| Reportar incidencia | `POST /api/v1/incidencias` | **Permitido (201)** | `403` | `403` | `403` |
| Adjuntar fotografías | `POST /api/v1/incidencias/{id}/fotos` | **Permitido (201)** | **Permitido (201)** | **Permitido (201)** | `403` |
| Triage / Rechazar / Cerrar incidencia | `PATCH /api/v1/incidencias/{id}/estado` | `403` | `403` | **Permitido (200)** | `403` |
| Tomar en reparación / Resolver incidencia | `PATCH /api/v1/incidencias/{id}/estado` | `403` | **Permitido (200)** | `403` | `403` |
| Consultar incidencias y galería de fotos | `GET /api/v1/incidencias...` | Sí | Sí | Sí | Sí |
| Resolver código QR / barras | `GET /api/v1/scanner/{codigo}` | Sí | Sí | Sí | Sí |
| Consultar stock, movimientos y necesidades | `GET /api/v1/repuestos...` | Sí | Sí | Sí | Sí |
| Crear / editar / desactivar / reactivar repuestos | `POST`/`PATCH /api/v1/repuestos...` | `403` | `403` | **Permitido** | `403` |
| Registrar ingreso o recepción de compra (RN-08) | `POST .../ingresos`, `POST .../recepciones` | `403` | **Permitido (201)** | **Permitido (201)** | `403` |
| Registrar consumo en reparación (RN-01) | `POST /api/v1/repuestos/{id}/consumos` | `403` | **Permitido (201)** | **Permitido (201)** | `403` |
| Crear solicitud de compra (RN-04) | `POST /api/v1/pedidos-compra` | `403` | **Permitido (201)** | **Permitido (201)** | `403` |
| Registrar cotización (proveedor + monto) | `PATCH /api/v1/pedidos-compra/{id}/cotizacion` | `403` | **Permitido (200)** | `403` | `403` |
| Enviar a cotización / Aprobar / Rechazar compra | `PATCH /api/v1/pedidos-compra/{id}/estado` | `403` | `403` | **Permitido (200)** | **`403`** |
| Consultar pedidos de compra | `GET /api/v1/pedidos-compra` | Sí | Sí | Sí | **Solo consulta** |
| Crear reserva / Ejecutar preventivo (RN-10) | `POST /api/v1/reservas`, `POST .../ejecutar` | `403` | **Permitido** | **Permitido** | `403` |
| Liberar reserva activa (RN-05) | `PATCH /api/v1/reservas/{id}/liberar` | `403` | `403` | **Exclusivo (200)** | `403` |
| Crear y delegar tareas | `POST /api/v1/tareas` | `403` | `403` | **Permitido (201)** | `403` |
| Actualizar avance de tarea (RN-10 al 100%) | `PATCH /api/v1/tareas/{id}/progreso` | `403` | **Propias (200)** | **Todas (200)** | `403` |
| Crear / editar / baja máquinas y Alta BOM (RN-07) | `POST`/`PATCH /api/v1/maquinas...` | `403` | `403` | **Permitido** | `403` |
| Consultar tablero ejecutivo y estadísticas | `GET /api/v1/tablero/resumen`, `GET /api/v1/estadisticas/historicos` | `403` | `403` | `403` | **Permitido (200)** |
| Consultar notificaciones | `GET /api/v1/notificaciones` | Sí | Sí | Sí | Sí |
| Marcar notificación como leída | `PATCH /api/v1/notificaciones/{id}/leer` | **Permitido (200)** | **Permitido (200)** | **Permitido (200)** | **`403`** |

---

## 6. Manual Operativo — Rol: Operario de Planta (`OPERARIO`)

**Perfil:** Personal de línea de producción/envasado responsable de detectar desvíos, reportar fallas con evidencia y verificar equipos/repuestos mediante QR.  
**Qué NO puede hacer:** No puede modificar stock, aprobar compras, ejecutar reparaciones técnicas, cambiar estados de incidencias ni gestionar catálogos maestros.

### Panel de Inicio del Operario

| Vista PC (`1366×850`) | Vista Mobile (`390×844`) |
| :---: | :---: |
| ![Operario Home PC](capturas/02_operario_home_pc.png) | ![Operario Home Mobile](capturas/02_operario_home_mobile.png) |

---

### CU-01 — Reportar incidencia con evidencia fotográfica
* **Propósito:** Registrar formalmente una falla o parada en una máquina de la planta para iniciar el circuito de atención técnica.
* **Precondiciones:** Sesión activa con rol `OPERARIO` y al menos una máquina activa en catálogo.
* **Ruta de acceso:** Inicio → **Reportar incidencia** (o Navbar → **Incidencias → Reportar incidencia**).

| Vista PC (`1366×850`) | Vista Mobile (`390×844`) |
| :---: | :---: |
| ![Reportar Incidencia PC](capturas/03_operario_reportar_incidencia_pc.png) | ![Reportar Incidencia Mobile](capturas/03_operario_reportar_incidencia_mobile.png) |

#### Especificación de campos

| Campo | Tipo | Obligatorio | Validaciones y ejemplo |
|---|---|:---:|---|
| **Máquina / Equipo** | Selector | Sí | Listado dinámico de máquinas activas (`GET /api/v1/maquinas`). Ej.: `Envasadora Rotativa #03 (SEC-ENV-03)`. |
| **Turno** | Selector | Sí | `Mañana`, `Tarde` o `Noche`. |
| **Prioridad** | Selector | Sí | `BAJA`, `MEDIA`, `ALTA` o `CRITICA`. |
| **Descripción** | Área de texto | Sí | Texto no vacío describiendo el síntoma, ruido, fuga o código de error observado. |
| **Fotos (opcional)** | Carga múltiple | No | Máximo **5 fotos** por incidencia; tamaño entre `1 byte` y **5 MB** c/u; formatos verificados binariamente con Pillow: **JPG, PNG o WebP**. |

#### Procedimiento paso a paso
1. Seleccioná la **Máquina / Equipo** que presenta la falla.
2. Indicá el **Turno** actual y la **Prioridad** estimada según el impacto en la producción.
3. Escribí una **Descripción** precisa del problema (ej.: *"Fuga de aceite en el pistón hidráulico y caída de presión en manómetro secundario"*).
4. *(Opcional)* Presioná el recuadro **+** para seleccionar fotos desde tu equipo o tomar fotos desde la cámara del celular. Podés revisar las miniaturas y quitar cualquiera con el botón **×**.
5. Presioná **Enviar incidencia**.

#### Resultado esperado
* **Interfaz:** Muestra confirmación con el código correlativo asignado (ej.: `✓ Incidencia INC-0005 registrada correctamente`), limpia el formulario y regresa al panel anterior.
* **Base de datos:** Se inserta la fila en `incidencias` con estado **`REPORTADA`** y `usuario_reportante_id` tomado automáticamente desde tu JWT. Si adjuntaste fotos, se guardan en `/uploads/incidencias/` y en `fotos_incidencia`.
* **Notificaciones (RN-09):** Se persiste automáticamente una notificación `incidente` dirigida a `mantenimiento@planta.farmacia.com` y `encargados@planta.farmacia.com`.

> [!NOTE]
> Si la incidencia se crea correctamente pero falla la subida de alguna fotografía (por ejemplo, formato no admitido o pérdida momentánea de conexión), el sistema conserva el reporte creado e informa exactamente el código generado para que puedas verificar los adjuntos en **Detalle de Incidencia**.

---

### CU-02 — Consultar Mis Incidencias y Detalle de Incidencia
* **Propósito:** Realizar el seguimiento de las fallas reportadas y visualizar evidencias adjuntas.
* **Ruta de acceso:** Inicio → **Mis incidencias** (o Navbar → **Incidencias → Mis incidencias**).
* **Procedimiento paso a paso:**
  1. Revisá las tarjetas de reportes ordenadas del más reciente al más antiguo.
  2. Filtrá por estado mediante las pestañas superiores (`Todas`, `Reportadas`, `En triage`, `En reparación`, `Resueltas`, `Cerradas`, `Rechazadas`).
  3. Hacé clic sobre cualquier incidencia para abrir **Detalle de Incidencia**, donde se muestran todos los metadatos, el estado vigente y la galería completa de fotografías cargadas.
  4. Para crear una nueva incidencia sin volver al inicio, usá el botón **+ Reportar nueva**.
* **Resultado esperado:** Toda actualización de estado realizada por el Encargado o por Mantenimiento queda reflejada inmediatamente al recargar o abrir desde cualquier dispositivo.

---

### CU-03 — Escanear códigos QR o de barras
* **Propósito:** Identificar instantáneamente un repuesto o una máquina en planta y consultar su disponibilidad real.
* **Ruta de acceso:** Inicio → **Escanear códigos QR o de barras** (habilitado para `OPERARIO` y `MANTENIMIENTO`).

| Vista PC (`1366×850`) | Vista Mobile (`390×844`) |
| :---: | :---: |
| ![Lector QR PC](capturas/04_operario_lector_qr_pc.png) | ![Lector QR Mobile](capturas/04_operario_lector_qr_mobile.png) |

#### Procedimiento paso a paso
1. Elegí el método de lectura según tu dispositivo:
   * **Activar cámara:** Abre la cámara trasera (`environment`) en vivo (disponible en `localhost` o bajo HTTPS). Ubicá el código QR dentro del recuadro láser.
   * **Escanear desde foto:** Abre el selector o la cámara nativa del celular (`capture="environment"`) para decodificar una foto fija. Ideal cuando se accede por HTTP en red Wi-Fi.
   * **Códigos de ejemplo:** Si estás en una PC sin cámara, hacé clic en cualquiera de los chips (`SKU-6204-2R`, `SKU-VLV-420`, `MAQ-001`, `SKU-INEXISTENTE`).
2. Al detectarse el texto del código, la aplicación consulta automáticamente `GET /api/v1/scanner/{codigo}`.
3. Para consultar otro elemento, presioná **Escanear otro código**.

#### Resultado esperado
* **Repuesto encontrado (`REPUESTO`):** Tarjeta con badge de estado (`Disponible` / `Stock Bajo` / `Agotado`), SKU, nombre completo, **Stock físico**, **Disponible libre** (aclarando cuántas unidades están reservadas si `reservado > 0`), **Stock mínimo** y **Ubicación exacta** en depósito.
* **Máquina encontrada (`MAQUINA`):** Tarjeta con estado operativo, código, nombre, tipo y sector.
* **Código inexistente (`DESCONOCIDO`):** Muestra el contenido bruto del QR e indica claramente que no existe coincidencia en el catálogo.

---

## 7. Manual Operativo — Rol: Empleado de Mantenimiento (`MANTENIMIENTO`)

**Perfil:** Técnico encargado de ejecutar órdenes preventivas/correctivas, atender reparaciones, operar movimientos de almacén, solicitar faltantes y cargar cotizaciones de proveedores.  
**Qué NO puede hacer:** No puede aprobar/rechazar compras (`403`), liberar reservas (`403`), crear/editar/dar de baja catálogos maestros de máquinas o repuestos (`403`), ni realizar triage o cierre definitivo de incidencias (`403`).

---

### CU-04 — Mis tareas asignadas y ejecución automática RN-10
* **Propósito:** Gestionar las órdenes de trabajo asignadas al técnico, reportar progreso y completar mantenimientos preventivos con consumo atómico de reservas.
* **Ruta de acceso:** Inicio → **Mis tareas asignadas** (o Navbar → **Tareas → Mis tareas asignadas**).
* **Procedimiento paso a paso:**
  1. Consultá el listado de tareas filtradas automáticamente a tu usuario (`GET /api/v1/tareas/mis-tareas`).
  2. Filtrá por estado (`Pendiente`, `En Curso`, `Completada`, `Demorada`).
  3. Seleccioná una tarea activa, ingresá el nuevo **porcentaje de progreso (`0%–100%`)** y detallá tus **observaciones técnicas**.
  4. Guardá el avance (`PATCH /api/v1/tareas/{id}/progreso`).

#### Reglas de control y resultado esperado
* **Progreso `1%–99%`:** La tarea transiciona automáticamente a **`En Curso`** (o mantiene `Demorada` si correspondía).
* **Progreso `100%` (disparo automático RN-10):**
  1. La tarea pasa a estado **`Completada`**.
  2. En la **misma transacción de base de datos**, el servidor busca y bloquea todas las reservas activas vinculadas a esa tarea (`ReservaRepuesto.tarea_id == tarea.id`).
  3. Por cada reserva vinculada: descuenta `repuesto.disponible -= reserva.cantidad`, marca la reserva como **`Consumida`**, crea el `MovimientoStock(CONSUMO)` con tu identidad JWT y emite las notificaciones `cambio_parte` y `alerta_umbral` (si `disponible_libre <= minimo`).
  4. Si cualquier validación o escritura intermedia falla, el servidor ejecuta **`rollback()` completo**, dejando la tarea sin completar, el stock sin descontar y la reserva `Activa`.
* **Restricciones de seguridad:** No podés bajar un porcentaje de progreso ya guardado (`400`), editar tareas ya completadas (`400`) ni modificar tareas asignadas a otro técnico (`403`).

---

### CU-05 — Atención técnica de incidencias
* **Propósito:** Tomar incidencias evaluadas en triage, ejecutar la reparación y notificar su resolución.
* **Ruta de acceso:** Inicio → **Gestionar incidencias** → **Detalle de Incidencia**.
* **Procedimiento paso a paso:**
  1. Filtrá incidencias en estado **`EN_TRIAGE`** (ya aprobadas por el Encargado).
  2. Abrí el detalle y ejecutá la transición **`EN_TRIAGE` → `EN_REPARACION`**. A partir de este momento la incidencia queda habilitada en el selector de consumos de repuestos (CU-06).
  3. Al concluir la reparación física del equipo, ejecutá **`EN_REPARACION` → `RESUELTA`**.
* **Resultado esperado:** El cambio de estado se persiste en PostgreSQL y, al pasar a `RESUELTA`, el servidor emite automáticamente una notificación **`informe_resolucion` (RN-09)** para Encargados y Gerencia.

---

### CU-06 — Registrar repuestos en reparación (Consumo RN-01 / RN-02 / RN-05)
* **Propósito:** Descontar del almacén físico las piezas empleadas en una reparación en curso, respetando las unidades reservadas para mantenimiento preventivo.
* **Precondiciones:** Existencia de al menos una incidencia en estado **`EN_REPARACION`** y `disponible_libre >= cantidad`.
* **Ruta de acceso:** Inicio → **Registrar repuestos en reparación** (o Navbar → **Stock → Registrar repuestos en reparación**).

| Vista PC (`1366×850`) | Vista Mobile (`390×844`) |
| :---: | :---: |
| ![Registrar Uso PC](capturas/05_mantenimiento_registrar_uso_pc.png) | ![Registrar Uso Mobile](capturas/05_mantenimiento_registrar_uso_mobile.png) |

#### Especificación de campos

| Campo | Obligatorio | Regla aplicada |
|---|:---:|---|
| **Incidencia asociada** | Sí | Solo muestra incidencias actualmente en estado **`EN_REPARACION`**. |
| **Máquina o equipo reparado** | Automático | Se completa en solo lectura desde la incidencia elegida; el backend valida coincidencia exacta (`422` si difiere). |
| **Repuesto utilizado** | Sí | Despliega resumen en tiempo real: **Ubicación**, **Stock Físico**, **Reservado (RN-05)**, **Disponible Libre** y **Umbral Mínimo**. |
| **Cantidad consumida** | Sí | Entero `≥ 1` y estrictamente `≤ disponible_libre`. |
| **N° Orden de Trabajo** | Sí | Código de OT (máx. 100 caracteres, ej. `OT-2026-089`). |
| **Motivo o detalle** | Sí | Descripción técnica del cambio (máx. 300 caracteres). |

#### Procedimiento paso a paso
1. Seleccioná la **Incidencia asociada** en reparación y verificá la máquina autocompletada.
2. Elegí el **Repuesto utilizado**. Revisá el recuadro de stock real: si **Disponible Libre** es `0` porque todo el stock físico está reservado, el sistema te mostrará el aviso RN-05 y bloqueará el envío.
3. Ingresá **Cantidad consumida**, **N° Orden de Trabajo** y **Motivo**.
4. Presioná **Descontar repuestos del stock físico**.

#### Resultado esperado
* Con bloqueo pesimista de fila (`SELECT ... FOR UPDATE`), se descuenta `repuesto.disponible` y se crea un `MovimientoStock(CONSUMO)` registrando automáticamente tu usuario desde el JWT.
* Se emite notificación `cambio_parte` en el buzón.
* Si tras el consumo `disponible_libre <= minimo`, el servidor emite automáticamente **`alerta_umbral` (RN-02)**, el banner de confirmación lo notifica y el repuesto aparece inmediatamente en la lista derivada de **Necesidades de Reposición**.
* Si intentás consumir más que el disponible libre, el sistema rechaza la operación (`409 Conflict`), mantiene intacto el stock y te ofrece el botón **Reportar Faltante y Generar Pedido de Compra →**.
* El bloque inferior **Usos registrados recientemente** se actualiza en vivo desde PostgreSQL.

---

### CU-07 — Consultar existencias, ubicaciones y Trazabilidad de Repuesto
* **Propósito:** Localizar piezas en depósito, verificar semáforos de disponibilidad y auditar el historial completo de entradas y salidas.
* **Ruta de acceso:** Inicio → **Consultar existencias y ubicaciones**.
* **Procedimiento paso a paso:**
  1. Escribí el código SKU o parte del nombre en el buscador para filtrar en tiempo real.
  2. Revisá en cada ficha el estado (`Disponible`, `Stock Bajo`, `Agotado`), ubicación física, stock disponible y umbral mínimo.
  3. Presioná **Ver trazabilidad** para abrir **Trazabilidad de Repuesto** y consultar la línea de tiempo completa de movimientos `INGRESO` y `CONSUMO` (fecha, cantidad, remito, proveedor, orden de trabajo, incidencia y responsable).
  4. Si detectás faltante, presioná **Solicitar compra** para saltar directamente al formulario de pedidos con el repuesto preseleccionado.

---

### CU-08 — Ingresar repuestos al almacén y Recepción de compras aprobadas (RN-08)
* **Propósito:** Incorporar físicamente al depósito las unidades recibidas de proveedores correspondientes a pedidos en estado **`Aprobado`**.
* **Ruta de acceso:** Inicio → **Ingresar repuestos al almacén**.
* **Procedimiento paso a paso:**
  1. Seleccioná un **Pedido de compra aprobado** del selector superior. Se desplegarán: código de pedido, cantidad solicitada, cantidad ya recibida, **cantidad pendiente** y proveedor.
  2. Ingresá la **Cantidad recibida** (entrega parcial o total; debe ser `≥ 1` y `≤ pendiente`).
  3. Completá **N° de Remito / Orden de Compra**, **Ubicación física en depósito**, **Técnico delegado**, **Proveedor** y **Observaciones** opcionales.
  4. Presioná el botón de confirmación.
* **Resultado esperado:**
  * Se incrementa `repuesto.disponible`, se actualiza la ubicación del repuesto y se crea `MovimientoStock(INGRESO)` vinculado al `pedido_compra_id`, junto con la notificación `cambio_parte`.
  * Si la entrega fue parcial, el pedido continúa en **`Aprobado`** mostrando el nuevo saldo pendiente.
  * Al completarse el 100% de lo solicitado, el estado del pedido cambia automáticamente a **`Recibido`** y bloquea cualquier recepción duplicada (`409 Conflict`).

---

### CU-09 — Reportar faltantes y generar pedidos de compra (RN-03 / RN-04)
* **Propósito:** Solicitar reposición formal de materiales agotados, en stock bajo o para mantenimiento programado.
* **Ruta de acceso:** Inicio → **Reportar faltantes y pedidos de compra**.
* **Procedimiento paso a paso:**
  1. Revisá el recuadro de alerta superior **Repuestos con stock bajo o agotado**; podés hacer clic en **+ Pedir compra** sobre cualquiera para precargar repuesto, cantidad sugerida, urgencia y justificación.
  2. Seleccioná o confirmá el **Repuesto a solicitar** y la **Cantidad requerida** (`≥ 1`).
  3. Elegí el **Grado de urgencia canónico**:
     * **`urgente`** (`Urgente`): máquina detenida o riesgo inminente de parada.
     * **`normal`** (`Normal`): stock bajo o reposición programada estándar.
  4. Completá la **Justificación técnica** (máx. 1000 caracteres) y presioná **Enviar Pedido de Compra**.
* **Resultado esperado:** Se persiste `PED-2026-XXXXX` en estado **`Pendiente de aprobación`** con tu nombre/rol tomado desde el JWT, se emite la notificación **`solicitud_compra`** en PostgreSQL y aparece en el historial inferior.

---

### CU-10 — Registrar cotizaciones de proveedores
* **Propósito:** Incorporar el presupuesto formal (proveedor y monto) a los pedidos que el Encargado envió a cotización.
* **Precondiciones:** Pedido en estado **`En cotización`**.
* **Ruta de acceso:** Inicio → **Registrar cotizaciones**.
* **Procedimiento paso a paso:**
  1. Filtrá por la pestaña **En cotización**.
  2. Presioná **Registrar Cotización** (o **Editar Cotización**) en la tarjeta del pedido.
  3. Completá **Proveedor** (texto no vacío, máx. 200 caracteres) y **Monto estimado ($)** (número `> 0`).
  4. Presioná **✓ Guardar Cotización**.
* **Resultado esperado:** El presupuesto queda registrado en PostgreSQL y habilita el botón **✓ Aprobar Cotización** en el panel del Encargado.

---

## 8. Manual Operativo — Rol: Encargado de Mantenimiento (`ENCARGADO`)

**Perfil:** Responsable técnico-administrativo de la operación de mantenimiento y almacén (`encargado` / `1234`). Centraliza aprobaciones de compra, administración de catálogos, alta de nueva maquinaria con BOM, delegación de tareas, cierre de incidencias y liberación de reservas.

---

### CU-11 — Gestionar la lista de compras (RN-04)
* **Propósito:** Conducir todo el flujo de aprobación presupuestaria y control de entregas de compras de repuestos.
* **Ruta de acceso:** Inicio → **Gestionar la lista de compras** (o Navbar → **Compras → Gestionar la lista de compras**).

| Vista PC (`1366×850`) | Vista Mobile (`390×844`) |
| :---: | :---: |
| ![Gestión Compras PC](capturas/06_encargado_gestion_compras_pc.png) | ![Gestión Compras Mobile](capturas/06_encargado_gestion_compras_mobile.png) |

#### Panel de control y acciones paso a paso
1. Revisá los **3 KPIs superiores**:
   * **Pendientes Aprobación:** cantidad de solicitudes nuevas esperando decisión.
   * **Urgencias Activas:** pedidos con urgencia `urgente` aún no finalizados.
   * **Monto en Curso:** suma comprometida en pedidos `En cotización` y `Aprobado`.
2. Utilizá las pestañas de filtro (`Todos`, `Pendientes`, `En cotización`, `Aprobados`, `Rechazados`, `Recibidos`).
3. Ejecutá las transiciones válidas según estado:
   * En **`Pendiente de aprobación`**: presioná **Enviar a Cotización** (habilita a Mantenimiento a cargar presupuesto) o **✕ Rechazar** (con confirmación).
   * En **`En cotización`**: una vez que Mantenimiento cargó proveedor y monto `> 0`, aparece el botón **✓ Aprobar Cotización** (también podés **✕ Rechazar Pedido**).
   * En **`Aprobado`** o **`Recibido`**: presioná **Ver historial de recepciones** para auditar remitos parciales/totales, fechas, proveedores y saldo pendiente.

#### Resultado esperado
* Todas las transiciones respetan la máquina de estados unificada. Intentar aprobar un pedido sin cotización válida o saltar directamente de `Pendiente de aprobación` a `Aprobado` es rechazado por el backend con `409 Conflict`.

---

### CU-12 — Cargar el stock recibido y sus ubicaciones (RN-08)
* **Ruta de acceso:** Inicio → **Cargar el stock recibido y sus ubicaciones**.
* Misma operatoria transaccional de recepciones parciales y totales descrita en [CU-08](#cu-08--ingresar-repuestos-al-almacén-y-recepción-de-compras-rn-08).

---

### CU-13 — Delegar tareas y supervisar su cumplimiento
* **Propósito:** Planificar y asignar órdenes de mantenimiento (`Preventivo`, `Correctivo`, `Predictivo`) a técnicos activos y auditar su cumplimiento.
* **Ruta de acceso:** Inicio → **Delegar tareas y supervisar su cumplimiento**.
* **Procedimiento paso a paso:**
  1. Completá los campos de la nueva tarea: **Código** (único, ej. `TAR-2026-105`), **Título**, **Descripción**, **Máquina** (solo activas), **Técnico asignado** (lista filtrada a usuarios activos con rol `MANTENIMIENTO`), **Prioridad** (`Alta` / `Media` / `Baja`), **Tipo** (`Preventivo` / `Correctivo` / `Predictivo`) y **Fecha límite**.
  2. Presioná guardar (`POST /api/v1/tareas`).
  3. Monitoreá en la lista inferior el avance porcentual, observaciones y estado de todas las tareas de la planta.
* **Resultado esperado:** La tarea queda persistida en PostgreSQL y visible al instante para el técnico asignado. Códigos duplicados son rechazados con `409 Conflict`.

---

### CU-14 — Triage, rechazo y cierre definitivo de incidencias
* **Propósito:** Validar los reportes de operarios, filtrar reportes improcedentes y cerrar formalmente las reparaciones concluidas.
* **Ruta de acceso:** Inicio → **Gestionar incidencias** → **Detalle de Incidencia**.
* **Acciones exclusivas de `ENCARGADO`:**
  * **`REPORTADA` → `EN_TRIAGE`:** Evalúa y habilita la falla para intervención de Mantenimiento.
  * **`EN_TRIAGE` → `RECHAZADA`:** Desestima un reporte duplicado o improcedente.
  * **`RESUELTA` → `CERRADA`:** Valida la reparación ejecutada por Mantenimiento, cierra el ticket definitivamente y emite notificación `informe_resolucion` (RN-09).

---

### CU-15 — Gestionar catálogo de repuestos
* **Propósito:** Administrar el maestro de repuestos del almacén sin comprometer la integridad del inventario físico.
* **Ruta de acceso:** Inicio → **Gestionar repuestos**.
* **Operaciones:**
  * **Crear repuesto:** Ingresá código SKU único, nombre, umbral mínimo, unidad (ej. `unid.`, `mts.`, `lts.`) y ubicación física. **Por regla NI-04, el repuesto siempre inicia con `disponible = 0`**, sin existencia ficticia.
  * **Editar repuesto:** Actualizá código (verificando unicidad), nombre, umbral mínimo, unidad o ubicación. El stock físico nunca se edita manualmente desde el ABM.
  * **Desactivar / Reactivar:** Baja o reactivación lógica (`activo = false / true`), conservando todo el historial de movimientos.

---

### CU-16 — Gestión de Máquinas y Alta con BOM (RN-07)
* **Rutas de acceso:**
  * Inicio → **Gestionar máquinas** (ABM completo, edición de parámetros operativos y desactivación/reactivación).
  * Navbar → **Equipos → Nueva máquina** (Alta de Nueva Maquinaria con generación automática de BOM RN-07).

| Vista PC (`1366×850`) | Vista Mobile (`390×844`) |
| :---: | :---: |
| ![Alta Maquinaria BOM PC](capturas/07_encargado_alta_maquinaria_bom_pc.png) | ![Alta Maquinaria BOM Mobile](capturas/07_encargado_alta_maquinaria_bom_mobile.png) |

#### Procedimiento paso a paso (Alta con BOM RN-07)
1. Abrí **Equipos → Nueva máquina**.
2. Completá **Código de identificación** (único, ej. `BLS-ROT-05`), **Nivel de Criticidad** (`Crítica`, `Media`, `Baja`), **Nombre / Descripción**, **Tipo de equipo**, **Sector / Línea de planta** y **Técnico responsable asignado**.
3. Presioná **Registrar Máquina y Generar Repuestos (RN-07)**.

#### Resultado esperado
* En **una sola transacción atómica** (`POST /api/v1/maquinas/alta-bom`), se registra la máquina y se generan sus 3 repuestos críticos de seguridad (Rodamiento, Correa sincrónica y Válvula reguladora) con **Stock inicial: `0`** y sus umbrales mínimos y ubicaciones sugeridas.
* El servidor emite una notificación RN-07 en PostgreSQL.
* Si ocurre cualquier error al persistir alguno de los repuestos del BOM (ej. código duplicado dentro del BOM o fallo de base de datos), el servidor hace **`rollback()` completo**, sin dejar máquinas ni repuestos parciales.
* Presioná **Ver Parque de Máquinas Actualizado →** para confirmar el equipo incorporado.

---

### CU-17 — Trazabilidad, Reservas (RN-05 / RN-10), Necesidades y Buzón de Notificaciones
* **Trazabilidad:** Navbar → **Stock → Trazabilidad** para auditar ingresos y consumos históricos de cualquier repuesto.
* **Gestión de Reservas (`/api/v1/reservas` y pantalla `LiberarReservas`):**
  * **Crear reserva (`POST /api/v1/reservas`):** Permite apartar `cantidad <= disponible_libre` para una máquina y vincularla opcionalmente a una tarea preventiva (`tarea_id`). Si tras reservar `disponible_libre <= minimo`, se emite alerta RN-02 automáticamente.
  * **Liberar reserva (RN-05 — exclusivo `ENCARGADO`):** Ingresá el **motivo de liberación obligatorio** y confirmá (`PATCH /api/v1/reservas/{id}/liberar`). La reserva cambia a **`Liberada`**, se graba tu usuario desde el JWT y se emite aviso inmediato **`liberacion_reserva`**. Repetir la liberación sobre una reserva ya procesada devuelve `409 Conflict` sin duplicar avisos.
  * **Ejecutar mantenimiento preventivo (RN-10):** Presioná ejecutar (`POST /api/v1/reservas/{id}/ejecutar`) para descontar el stock físico, marcar la reserva como **`Consumida`** y registrar el `MovimientoStock(CONSUMO)` en una sola transacción atómica (doble ejecución bloqueada con `409`).
* **Necesidades de Reposición (`GET /api/v1/repuestos/necesidades`):** Vista derivada en tiempo real desde PostgreSQL que clasifica repuestos críticos (`disponible_libre <= minimo`) vs. normales, calcula cobertura (%), déficit, reposición sugerida y vincula el pedido activo más reciente.
* **Buzón de Notificaciones (`GET /api/v1/notificaciones`):** Historial persistido filtrable por tipo de evento y estado leído/no leído, con marcado individual (`PATCH /api/v1/notificaciones/{id}/leer`).

---

## 9. Manual Operativo — Rol: Gerencia / Administración (`GERENCIA`)

> [!IMPORTANT]
> **Alcance estrictamente de solo consulta (NI-02):** El perfil de Gerencia (`gerencia` / `1234` o `pepe` / `1234`) brinda visibilidad ejecutiva integral en tiempo real sobre planta, confiabilidad y presupuestos, pero **no está habilitado para modificar datos operativos ni aprobar o rechazar compras**. Cualquier intento de mutación directa contra la API con token de `GERENCIA` devuelve **`HTTP 403 Forbidden`** sin modificar la base de datos.

---

### CU-18 — Consultar tableros de seguimiento ejecutivo
* **Propósito:** Monitorear de un vistazo la salud operativa global de la planta.
* **Ruta de acceso:** Inicio → **Consultar tableros de seguimiento**.

| Vista PC (`1366×850`) | Vista Mobile (`390×844`) |
| :---: | :---: |
| ![Tablero Gerencia PC](capturas/08_gerencia_tablero_pc.png) | ![Tablero Gerencia Mobile](capturas/08_gerencia_tablero_mobile.png) |

* **Información presentada (desde `GET /api/v1/tablero/resumen`):**
  * **Disponibilidad de Maquinaria:** Contadores semaforizados de equipos **`Operativos`**, **`En Alerta`**, **`En Mantenimiento`** y **`Detenidos`**, flota total y **OEE promedio (%)**, con acceso directo al parque de máquinas.
  * **Fallas en Curso e Incidencias Activas:** Total de incidencias abiertas (excluye `RESUELTA`, `CERRADA` y `RECHAZADA`) y tarjetas con código, máquina, estado, prioridad, turno, técnico y fecha de reporte.

---

### CU-19 — Visualizar incidencias y reparaciones planificadas
* **Propósito:** Auditar en paralelo los eventos correctivos no planificados y el cumplimiento del calendario preventivo.
* **Ruta de acceso:** Inicio → **Visualizar incidencias y reparaciones planificadas**.
* **Pestañas disponibles:**
  1. **Incidencias de Planta:** Filtros (`Todas`, `En Reparación`, `Resueltas`), responsable, turno, fecha y cantidad de fotografías adjuntas como evidencia.
  2. **Reparaciones Planificadas:** Cronograma de mantenimientos preventivos mostrando equipo, prioridad, técnico designado, fecha límite y porcentaje de avance `%`.

---

### CU-20 — Consultar el estado de las máquinas
* **Propósito:** Supervisar telemetría y criticidad equipo por equipo en toda la planta.
* **Ruta de acceso:** Inicio → **Consultar el estado de las máquinas**.
* **Funciones:**
  * Filtros combinados por **estado operativo** (`Todas`, `Operativas`, `En Alerta`, `En Taller`, `Detenidas`) y **sector de planta**.
  * Ficha de telemetría por máquina: **OEE (%)** coloreado ($\ge 85\%$ verde, $\ge 65\%$ ámbar, $< 65\%$ rojo), **temperatura**, **presión**, **horas de operación**, **responsable** y **próximo mantenimiento**.
  * Sin botón de alta de maquinaria (reservado exclusivamente al rol `ENCARGADO`).

---

### CU-21 — Ver estadísticas e históricos
* **Propósito:** Evaluar indicadores de confiabilidad industrial y evolución de costos de mantenimiento.
* **Ruta de acceso:** Inicio → **Ver estadísticas e históricos**.

| Vista PC (`1366×850`) | Vista Mobile (`390×844`) |
| :---: | :---: |
| ![Estadísticas PC](capturas/09_gerencia_estadisticas_pc.png) | ![Estadísticas Mobile](capturas/09_gerencia_estadisticas_mobile.png) |

* **Bloques mostrados (desde `GET /api/v1/estadisticas/historicos`):**
  1. **KPIs de Confiabilidad:** **MTBF (h)**, **MTTR (h)**, **Tasa de Averías (%)** y **OEE Promedio de Planta (%)**.
  2. **Tendencia Semestral:** Evolución mensual de cantidad de fallas y horas de parada acumuladas.
  3. **Ranking de Repuestos más Utilizados:** Piezas ordenadas por cantidad de reemplazos, inversión acumulada ($) y consumo promedio mensual (`unid./mes`).
  4. **Distribución de Costos por Sector:** Monto invertido y porcentaje de participación por área productiva.

---

### CU-22 — Consultar compras y pedidos de repuestos (Solo Consulta)
* **Propósito:** Realizar seguimiento presupuestario, de urgencias y del estado de las compras en trámite.
* **Ruta de acceso:** Inicio → **Consultar compras y pedidos de repuestos**.

| Vista PC (`1366×850`) | Vista Mobile (`390×844`) |
| :---: | :---: |
| ![Compras Gerencia PC](capturas/10_gerencia_compras_consulta_pc.png) | ![Compras Gerencia Mobile](capturas/10_gerencia_compras_consulta_mobile.png) |

* **Información presentada:**
  * **KPIs presupuestarios:** Pedidos pendientes de aprobación, **Monto comprometido ($)**, **Urgencias activas (`urgente`)** y **Compras aprobadas / recibidas**.
  * **Filtros por estado** y detalle completo de cada pedido (código, SKU, cantidad, solicitante, proveedor, monto estimado, urgencia canónica y justificación), estrictamente en modo **solo lectura**.

---

## 10. Flujos Integrados de Punta a Punta (Guía de Operación y Demostración)

### Flujo 1 — Incidencia con foto → Reparación + Consumo → Alerta Umbral RN-02 → Cierre

```mermaid
sequenceDiagram
    actor Op as Operario
    actor Enc as Encargado
    actor Mant as Mantenimiento
    participant API as FastAPI + PostgreSQL

    Op->>API: POST /incidencias + POST /fotos (JWT Operario)
    API-->>Op: 201 INC-XXXX (REPORTADA) + aviso incidente
    Enc->>API: PATCH /incidencias/{id}/estado (EN_TRIAGE)
    Mant->>API: PATCH /incidencias/{id}/estado (EN_REPARACION)
    Mant->>API: POST /repuestos/{id}/consumos (cantidad <= libre)
    API-->>Mant: 201 MovimientoStock + alerta_umbral RN-02 (si libre <= min)
    Mant->>API: PATCH /incidencias/{id}/estado (RESUELTA)
    API-->>Mant: 200 + aviso informe_resolucion
    Enc->>API: PATCH /incidencias/{id}/estado (CERRADA)
    API-->>Enc: 200 + aviso informe_resolucion
```

### Flujo 2 — Faltante → Pedido → Cotización → Aprobación Encargado → Recepción Parcial y Total (RN-08)

```mermaid
sequenceDiagram
    actor Mant as Mantenimiento
    actor Enc as Encargado
    actor Ger as Gerencia
    participant API as FastAPI + PostgreSQL

    Mant->>API: POST /pedidos-compra (urgencia: urgente/normal)
    API-->>Mant: 201 Pendiente de aprobación + aviso solicitud_compra
    Ger->>API: PATCH /pedidos-compra/{id}/estado (Aprobado)
    API-->>Ger: 403 Forbidden (DB intacta)
    Enc->>API: PATCH /pedidos-compra/{id}/estado (En cotización)
    Mant->>API: PATCH /pedidos-compra/{id}/cotizacion (proveedor + monto > 0)
    Enc->>API: PATCH /pedidos-compra/{id}/estado (Aprobado)
    Enc->>API: POST /pedidos-compra/{id}/recepciones (entrega parcial)
    API-->>Enc: 201 Stock +parcial (estado sigue Aprobado)
    Enc->>API: POST /pedidos-compra/{id}/recepciones (saldo restante)
    API-->>Enc: 201 Stock +saldo (estado pasa a Recibido)
    Enc->>API: POST /pedidos-compra/{id}/recepciones (repetición)
    API-->>Enc: 409 Conflict (sin duplicar stock)
```

### Flujo 3 — Reserva Protegida (RN-05) y Ejecución Preventiva Atómica (RN-10)

```mermaid
sequenceDiagram
    actor Mant as Mantenimiento
    actor Enc as Encargado
    participant API as FastAPI + PostgreSQL

    Mant->>API: POST /reservas (3 unid. sobre físico 10, tarea_id=T1)
    API-->>Mant: 201 Activa (libre = 7; alerta RN-02 si libre <= min)
    Mant->>API: POST /repuestos/{id}/consumos (cantidad=8)
    API-->>Mant: 409 Conflict (protege las 3 reservadas)
    Mant->>API: PATCH /tareas/T1/progreso (progreso=100)
    API-->>Mant: 200 Completada + RN-10 atómico (físico=7, reservado=0, Consumida, MovimientoStock)
    Mant->>API: POST /reservas/{id}/ejecutar (reintento)
    API-->>Mant: 409 Conflict (sin doble descuento)
```

### Flujo 4 — Liberación de Reserva por Emergencia (RN-05)
1. Si **`mantenimiento`** intenta `PATCH /api/v1/reservas/{id}/liberar` → recibe **`403 Forbidden`**.
2. **`encargado`** envía el motivo obligatorio → en una transacción la reserva cambia a **`Liberada`**, se registra `autorizado_por` desde el JWT, se emite aviso **`liberacion_reserva`** en DB y las unidades retornan al `disponible_libre`.
3. Reintentar la liberación devuelve **`409 Conflict`** sin duplicar avisos.

### Flujo 5 — Alta de Maquinaria Nueva con BOM sin Stock Inventado (RN-07)
1. **`encargado`** da de alta un equipo mediante **Equipos → Nueva máquina**.
2. En una transacción atómica se crea la máquina y sus 3 repuestos críticos con **`disponible = 0`** y sus umbrales mínimos.
3. Si un código del BOM falla (ej. duplicado), el rollback deja la base sin máquina ni repuestos parciales.
4. Los repuestos aparecen en **Necesidades de Reposición** hasta ingresar existencia física por compra/recepción (Flujo 2).

---

## 11. Reglas de Negocio (RN-01 a RN-10), Máquinas de Estado y Casos Borde

### 11.1. Resumen de Reglas de Negocio

| Regla | Título | Implementación verificada en servidor |
|---|---|---|
| **RN-01** | Consumo real en reparación | Valida incidencia `EN_REPARACION`, máquina coincidente, `cantidad >= 1` y `cantidad <= disponible_libre`; descuenta con `SELECT ... FOR UPDATE` y crea `MovimientoStock(CONSUMO)`. |
| **RN-02** | Alerta de umbral mínimo | Emitida automáticamente al quedar `disponible_libre <= minimo` tras consumo, ejecución preventiva o reserva directa. |
| **RN-03** | Necesidades de reposición | Vista derivada en tiempo real desde PostgreSQL (`GET /api/v1/repuestos/necesidades`), sin tablas duplicadas ni mocks. |
| **RN-04** | Pedidos de compra | Urgencia canónica `normal` / `urgente`; estados unificados con cotización obligatoria antes de aprobar. |
| **RN-05** | Reservas protegidas y liberación | Bloquea consumos sobre unidades reservadas; liberación exclusiva de `ENCARGADO` con motivo y aviso inmediato `liberacion_reserva`. |
| **RN-07** | Alta de máquina con BOM | Transacción única atómica para máquina + repuestos BOM iniciando en `disponible = 0`; rollback total ante fallo. |
| **RN-08** | Ingreso y recepción trazada | Toda existencia física entra con `MovimientoStock(INGRESO)`; admite entregas parciales y cierra a `Recibido` bloqueando repeticiones. |
| **RN-09** | Notificaciones de dominio | Avisos persistidos en tabla `notificaciones` en la misma transacción del evento de origen. |
| **RN-10** | Ejecución atómica preventiva | Descuento físico + cambio a `Consumida` + `MovimientoStock` + avisos en una sola transacción (vía endpoint directo o al completar tarea vinculada al `100%`). |

### 11.2. Diagramas de Estado

#### Incidencias
```mermaid
stateDiagram-v2
    [*] --> REPORTADA : OPERARIO
    REPORTADA --> EN_TRIAGE : ENCARGADO
    EN_TRIAGE --> EN_REPARACION : MANTENIMIENTO
    EN_TRIAGE --> RECHAZADA : ENCARGADO
    EN_REPARACION --> RESUELTA : MANTENIMIENTO
    RESUELTA --> CERRADA : ENCARGADO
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
    Aprobado --> Aprobado : Recepción parcial (RN-08)
    Aprobado --> Recibido : Recepción completa (RN-08)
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

### 11.3. Catálogo de 16 Casos Borde Verificados

| # | Escenario / Caso borde | Garantía del sistema y estado en DB | Código HTTP |
|---:|---|---|---|
| 1 | Escritura sin token JWT en cualquier endpoint | Rechazo previo al servicio; DB intacta. | `401` |
| 2 | Token expirado (> 8 h) o firmado con clave incorrecta | Rechazo en `decodificar_token`; DB intacta. | `401` |
| 3 | `GERENCIA` intenta aprobar/rechazar pedido o escribir cualquier entidad | Bloqueo en `requerir_roles`; DB intacta. | `403` |
| 4 | Invocación de rutas bypass eliminadas (`/decision-gerencia`, `/aprobar-pendientes`) | Endpoints removidos del router. | `404` / `405` |
| 5 | Consumo con físico `5`, reservado `4`, solicitado `2` | `disponible_libre = 1 < 2`; rechazado sin descontar ni crear movimiento. | `409` |
| 6 | Consumo sobre incidencia en `REPORTADA` o máquina distinta | Validación de precondición; DB intacta. | `409` / `422` |
| 7 | Carrera concurrente por la última unidad disponible (`disponible = 1`) | Lock `FOR UPDATE` en PostgreSQL: 1 éxito (`201`), 1 conflicto (`409`), stock final `0`. | `201` + `409` |
| 8 | Doble ejecución (secuencial o concurrente) de reserva RN-10 | Solo la primera descuenta (`10 → 7`); la segunda falla con `409`. | `200` + `409` |
| 9 | Fallo intermedio en RN-10 o al completar tarea preventiva vinculada | `rollback()` total: stock, reserva (`Activa`), tarea y movimientos intactos. | Error revertido |
| 10 | `MANTENIMIENTO` intenta liberar una reserva RN-05 | Bloqueo de rol exclusivo `ENCARGADO`; reserva queda `Activa` sin aviso. | `403` |
| 11 | Reintento de liberación sobre reserva ya `Liberada` o `Consumida` | Rechazado sin emitir notificaciones duplicadas. | `409` |
| 12 | Error al persistir BOM en alta de máquina (ej. código duplicado en BOM) | `rollback()` atómico: no persiste ni máquina ni repuestos parciales. | `409` |
| 13 | Doble recepción (secuencial o concurrente) de pedido ya completado | Solo la recepción que salda el pedido suma stock; la repetida falla con `409`. | `201` + `409` |
| 14 | Aprobación de compra en `Pendiente` o con `proveedor` vacío / `monto <= 0` | Rechazo de validación/invariante; estado sin cambios. | `422` / `409` |
| 15 | Reserva o consumo directo que deja `disponible_libre <= minimo` (`10 / 7 / min 3`) | Emite `alerta_umbral` persistida en DB y expone ítem en `/repuestos/necesidades`. | `201` |
| 16 | Urgencia inválida o suplantación de autor (`usuario_id`, `solicitante`, `tecnico`) | Urgencia inválida → `422`; autor del body ignorado e impuesto desde JWT. | `422` / `201` |

---

## 12. Operación en Dispositivos Móviles (Wi-Fi LAN, Proxy, HTTPS y Lector QR)

El sistema está preparado para operar desde teléfonos y tablets en el piso de planta:

1. **Conexión en red local (HTTP):**
   * Verificá que la PC servidor y el celular estén en la misma red Wi-Fi.
   * Consultá la IP local de la PC (`hostname -I` en Linux o `ipconfig` en Windows, ej. `192.168.1.50`).
   * Abrí en el navegador del celular: **`http://192.168.1.50:5173`**.
   * Gracias a `VITE_API_URL` vacío y el proxy configurado en `vite.config.ts`, todas las peticiones a `/api` y `/uploads` se resuelven contra el mismo origen sin errores de CORS ni referencias a `localhost:8000`.
2. **Lector QR desde celular en HTTP:**
   * Los navegadores móviles deshabilitan `getUserMedia` cuando `window.isSecureContext` es `false` (HTTP por IP LAN).
   * Al detectar esto, la pantalla del escáner muestra un aviso claro y habilita **Escanear desde foto**, que abre la cámara nativa del teléfono para tomar una fotografía del QR y decodificarla al instante.
3. **Habilitar cámara en vivo por HTTPS en LAN (opcional):**
   * Generá un certificado local (ej. con `mkcert 192.168.1.50 localhost`).
   * Configurá `VITE_HTTPS=true`, `VITE_SSL_KEY=<ruta.key>` y `VITE_SSL_CERT=<ruta.crt>` en el entorno del frontend y accedé por **`https://192.168.1.50:5173`**.

---

## 13. Referencia Técnica de la API REST, Estrategia de Pruebas y CI

### 13.1. Catálogo de Endpoints REST

| Grupo | Rutas principales |
|---|---|
| **Salud y Autenticación** | `GET /api/health` · `POST /api/v1/auth/login` |
| **Incidencias y Fotos** | `GET/POST /api/v1/incidencias` · `GET /api/v1/incidencias/{id}` · `PATCH /api/v1/incidencias/{id}/estado` · `GET/POST /api/v1/incidencias/{id}/fotos` |
| **Repuestos y Necesidades** | `GET/POST /api/v1/repuestos` · `GET /api/v1/repuestos/necesidades` · `GET /api/v1/repuestos/codigo/{codigo}` · `GET/PATCH /api/v1/repuestos/{id}` · `PATCH .../{id}/desactivar` · `PATCH .../{id}/reactivar` |
| **Movimientos y Recepciones** | `GET /api/v1/repuestos/{id}/movimientos` · `POST /api/v1/repuestos/{id}/ingresos` · `POST /api/v1/repuestos/{id}/consumos` · `GET/POST /api/v1/repuestos/pedidos-compra/{pedido_id}/recepciones` |
| **Pedidos de Compra** | `GET/POST /api/v1/pedidos-compra` · `GET /api/v1/pedidos-compra/{id}` · `PATCH .../{id}/estado` · `PATCH .../{id}/cotizacion` · `PATCH .../{id}/notificacion-leida` |
| **Reservas (RN-05 / RN-10)** | `GET/POST /api/v1/reservas` · `PATCH /api/v1/reservas/{id}/liberar` · `POST /api/v1/reservas/{id}/ejecutar` |
| **Máquinas y BOM (RN-07)** | `GET/POST /api/v1/maquinas` · `POST /api/v1/maquinas/alta-bom` · `GET/PATCH /api/v1/maquinas/{id}` · `PATCH .../{id}/activo` |
| **Tareas** | `GET/POST /api/v1/tareas` · `GET /api/v1/tareas/mis-tareas` · `GET /api/v1/tareas/tecnicos` · `GET /api/v1/tareas/{id}` · `PATCH /api/v1/tareas/{id}/progreso` |
| **Notificaciones** | `GET /api/v1/notificaciones` · `PATCH /api/v1/notificaciones/{id}/leer` |
| **Escáner QR** | `GET /api/v1/scanner/{codigo}` |
| **Gerencia (Solo Consulta)** | `GET /api/v1/tablero/resumen` · `GET /api/v1/estadisticas/historicos` |

### 13.2. Clasificación de Suites de Pruebas y Pipeline CI
El proyecto clasifica sus pruebas según el tipo real de evidencia (ejecutadas también en GitHub Actions mediante `.github/workflows/ci.yml` con un servicio `postgres:16` y compilación `tsc -b && vite build`):

| Suite | Ubicación | Cantidad | Qué acredita | Comando (`Farmacia/backend`) |
|---|---|---:|---|---|
| **Unitarios puros** | `tests/unit/` (10 módulos) | **204** | Lógica de servicios, validadores, guards, políticas, rotación JWT y notificador espía (sin DB ni HTTP). | `uv run pytest tests/unit -v` |
| **Integración HTTP + DB** | `tests/integration/test_api_criterios_aceptacion.py` | **12** | NI-01 a NI-06 completos a través de FastAPI `TestClient`, verificando `401`/`403`/`409`/`422`, persistencia y rollback. | `uv run pytest tests/integration -v` |
| **PostgreSQL real + Concurrencia** | `tests/postgres/test_concurrencia_postgres.py` | **4** | Carrera por última unidad, doble ejecución RN-10 concurrente, doble recepción concurrente y rollback real en PostgreSQL. | `TEST_POSTGRES_URL="postgresql+psycopg://farmacia:farmacia_dev@localhost:5433/farmacia_db" uv run pytest tests/postgres -v` |

---

## 14. Limitaciones Conocidas y Recomendaciones para Producción

1. **Cámara en vivo en red local sujeta a HTTPS:** Por política de seguridad de navegadores móviles, `getUserMedia` requiere HTTPS fuera de `localhost`. Sobre HTTP se ofrece el fallback funcional **Escanear desde foto**; en producción debe desplegarse detrás de un reverse proxy TLS (Nginx/Caddy/Traefik).
2. **Buzón interno de notificaciones (sin pasarela SMTP externa):** Las notificaciones RN-09 se persisten en PostgreSQL para auditoría y visualización en la aplicación. En producción conviene acoplar un worker de despacho SMTP/Slack/WhatsApp sobre los eventos persistidos.
3. **Credenciales semilla de evaluación (`1234`):** Los usuarios iniciales están pensados exclusivamente para demostración y pruebas. En producción deben reemplazarse por gestión formal de cuentas, política de contraseñas robustas y expiración/refresh tokens.
4. **Serie histórica base complementaria en estadísticas:** El cálculo de estadísticas combina datos reales de PostgreSQL (máquinas, incidencias, consumos y pedidos) con una serie semestral base para que las gráficas sean interpretables incluso con una base recién inicializada.
5. **Almacenamiento local de fotografías:** Las imágenes de incidencias se persisten en el volumen Docker `incidencias_fotos`. Para alta disponibilidad multi-instancia se recomienda migrar a almacenamiento de objetos (S3/GCS/MinIO).
6. **Sin borrado físico de maestros:** Máquinas y repuestos utilizan baja lógica (`activo = false`) para garantizar integridad referencial histórica.

---

## 15. Diagnóstico y Resolución de Problemas Frecuentes (Troubleshooting)

| Síntoma o Código | Causa más frecuente | Resolución paso a paso |
|---|---|---|
| **Backend no inicia (`Configuración insegura: JWT_SECRET...`)** | Falta `Farmacia/backend/.env` o `JWT_SECRET` tiene menos de 32 caracteres. | Ejecutá `cp backend/.env.example backend/.env`, generá una clave de ≥ 32 chars y relanzá `docker compose up -d --force-recreate backend`. |
| **`401 Unauthorized` al realizar una acción** | Token expirado (> 8 h), sesión cerrada o rotación de `JWT_SECRET` sin `JWT_SECRET_PREVIOUS`. | Cerrá sesión desde el Navbar y volvé a iniciar sesión en `http://localhost:5173`. |
| **`403 Forbidden` ("Permisos insuficientes")** | El usuario autenticado no tiene rol habilitado para esa operación (ej. `GERENCIA` intentando aprobar una compra). | Verificá la [Matriz de Permisos](#5-segregación-de-roles-y-matriz-completa-de-permisos-rbac) e iniciá sesión con el rol correspondiente. |
| **`409 Conflict` al consumir repuesto** | Cantidad solicitada mayor que `disponible_libre` (protección de reservas RN-05) o incidencia no está en `EN_REPARACION`. | Revisá el stock reservado en la ficha del repuesto o pasá la incidencia a `EN_REPARACION`; solicitá al `ENCARGADO` liberar la reserva si es urgente. |
| **`409 Conflict` al aprobar compra** | El pedido aún está en `Pendiente de aprobación` o le falta `proveedor` / `monto_estimado > 0`. | Envialo primero a `En cotización` y pedí a `MANTENIMIENTO` registrar una cotización completa. |
| **`409 Conflict` al recibir compra o ejecutar/liberar reserva** | El pedido ya pasó a `Recibido` o la reserva ya fue `Consumida` / `Liberada`. | Recargá la pantalla; el sistema bloquea repeticiones para impedir duplicar stock o descuentos. |
| **`422 Unprocessable Entity`** | Datos de formulario inválidos (urgencia fuera de `normal`/`urgente`, monto ≤ 0, máquina distinta a la incidencia, campo obligatorio en blanco). | Corregí los campos indicados en el mensaje de error antes de reenviar. |
| **Cámara QR bloqueada en el celular** | Navegación por HTTP en IP de red local (`isSecureContext === false`) o permiso de cámara denegado. | Usá el botón **Escanear desde foto** en la misma vista o habilitá HTTPS en Vite (`VITE_HTTPS=true`). |
| **Conflicto de puerto `5432` en la PC** | Existe otro servidor PostgreSQL local usando el puerto `5432`. | No requiere acción: `docker-compose.yml` ya mapea la base del proyecto al puerto **`5433`** del host. |

---

## 16. Changelog

### `[2.0.0]` — Cierre integral de hallazgos (NI-01 a NI-06), suites de pruebas, CI y manual ilustrado
* **Seguridad y segregación de roles (NI-01 / NI-02):**
  * Protegidas todas las escrituras de dominio con JWT + `requerir_roles(...)` (`401` anónimo, `403` rol indebido, DB intacta).
  * Validación de rol por transición en el ciclo de vida de incidencias.
  * Rol `GERENCIA` restringido estrictamente a **solo consulta** en backend y frontend; eliminadas las rutas bypass de aprobación/decisión masiva de compras.
  * Unificada la máquina de estados de compras con precondición obligatoria de `proveedor` y `monto_estimado > 0`.
* **Reservas persistidas, RN-10 y Alta/BOM atómica (NI-03 / NI-04):**
  * Persistencia de reservas en PostgreSQL (`reservas_repuesto`), cálculo en tiempo real de `disponible_libre`, protección de reservado en consumos y liberación exclusiva por `ENCARGADO` con aviso `liberacion_reserva`.
  * Ejecución atómica RN-10 implementada tanto por endpoint directo (`POST /api/v1/reservas/{id}/ejecutar`) como automáticamente al completar una tarea preventiva vinculada al `100%`, con rollback total ante fallos y bloqueo de doble descuento.
  * Refactorización de `crear_con_bom` (RN-07) en una transacción atómica única creando repuestos con `disponible = 0` (sin existencia ficticia) y rollback completo ante fallo de BOM.
  * Bloqueo de recepciones repetidas y concurrencia mediante `SELECT ... FOR UPDATE`.
* **Fuente única de verdad, configuración y acceso móvil (NI-05 / NI-06):**
  * Persistencia transaccional de notificaciones (`notificaciones`) y vista derivada de necesidades (`GET /api/v1/repuestos/necesidades`); eliminación completa de mocks divergentes del frontend.
  * Eliminado secreto JWT hardcodeado; exigido `JWT_SECRET` externo (≥ 32 chars) con rotación `JWT_SECRET_PREVIOUS`; desversionados `.env` y agregado `.gitignore`.
  * Autoría derivada exclusivamente del token JWT en incidencias, compras, consumos y reservas.
  * Urgencia canónica `normal` / `urgente` en modelo, migración de esquema y frontend.
  * Acceso móvil mediante proxy Vite de mismo origen, CORS LAN, soporte HTTPS y fallback **Escanear desde foto** en el lector QR.
* **Pruebas y CI:**
  * Clasificación en **204** tests unitarios puros (`tests/unit/`), **12** tests de integración HTTP/DB (`tests/integration/`), **4** tests de concurrencia y rollback real en PostgreSQL (`tests/postgres/`) y workflow `.github/workflows/ci.yml`.
* **Documentación:**
  * Publicación del manual ilustrado `docs/manual_usuario.md` con 20 capturas reales en PC y Mobile (`docs/capturas/`) y galería comparativa `docs/galeria_pantallas.md`.

### `[1.0.0]` — Corte de auditoría 27/11/2026 (`SHA 9af076b5`)
* Incorporación de backend multicapa FastAPI, persistencia PostgreSQL y Docker Compose.
* Consumo con lock y transacción, pedidos de compra, recepciones parciales/totales, fotografías de incidencias, tareas y tablero ejecutivo.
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
