# Manual de Usuario — Sistema de Gestión de Mantenimiento y Stock (Pharma)

Este manual describe el funcionamiento integral del sistema organizado por **roles de usuario**, incluyendo credenciales de acceso, flujos paso a paso de cada pantalla y reglas de negocio aplicadas.

---

## 1. Acceso al Sistema e Inicio de Sesión

1. Abrí el navegador en **[http://localhost:5173](http://localhost:5173)**.
2. Ingresá el **Usuario** y la **Contraseña** correspondientes a tu perfil operativo.
3. Al presionar **Iniciar Sesión**, el sistema valida tus credenciales (con hash `bcrypt`) y habilita automáticamente la barra de navegación superior (**Navbar**) y el panel de acciones exclusivas de tu rol.

### Credenciales de Acceso por Rol

| Rol | Usuario | Contraseña | Perfil y Alcance |
|---|---|---|---|
| **Operario de Planta** | `operario` | `1234` | Reporte de fallas en línea de producción, carga de fotos y lectura QR. |
| **Mantenimiento** | `mantenimiento` | `1234` | Ejecución de tareas asignadas, consumo e ingreso de stock, cotizaciones y gestión técnica de incidencias. |
| **Encargado** | `encargado` | `1234` | Administración de catálogo de máquinas y repuestos, delegación de tareas, recepción de compras y supervisión. |
| **Gerencia** | `gerencia` o `pepe` | `1234` | Tablero ejecutivo, auditoría de incidencias y preventivos, telemetría de máquinas, KPIs históricos y aprobación de compras. |

---

## 2. Rol: Operario de Planta (`OPERARIO`)

El operario es el primer eslabón en la detección de anomalías en las líneas de producción y envasado.

### 2.1. Reportar incidencia
* **Objetivo:** Registrar una falla o parada no programada en una máquina de la planta.
* **Paso a paso:**
  1. Desde el panel de inicio, seleccioná **Reportar incidencia**.
  2. Elegí la **Máquina** afectada del selector (ej. `SEC-ENV-03 - Envasadora Rotativa #03`).
  3. Seleccioná el **Turno** (`Mañana`, `Tarde` o `Noche`) y el nivel de **Prioridad** (`BAJA`, `MEDIA`, `ALTA`, `CRITICA`).
  4. Escribí la **Descripción de la falla** detallando el síntoma observado.
  5. *(Opcional)* Adjuntá una o más **Fotografías de evidencia** desde tu dispositivo.
  6. Presioná **Enviar reporte**. El sistema genera un código único (ej. `INC-0001`) con estado inicial **`REPORTADA`**.

### 2.2. Mis incidencias
* **Objetivo:** Consultar el estado y seguimiento de todas las incidencias reportadas por el operario.
* **Paso a paso:**
  1. Seleccioná **Mis incidencias**.
  2. Filtrá por estado (`Todas`, `Reportadas`, `En triage`, `En reparación`, `Resueltas`, `Cerradas`).
  3. Hacé clic en cualquier tarjeta para abrir el **Detalle de Incidencia**, ver las fotografías adjuntas y conocer en qué etapa de resolución se encuentra.

### 2.3. Escanear códigos QR o de barras
* **Objetivo:** Identificar rápidamente un repuesto o máquina en planta usando la cámara.
* **Paso a paso:**
  1. Seleccioná **Escanear códigos QR o de barras**.
  2. Presioná **Activar cámara** y enfocá el código QR dentro del recuadro (o bien utilizá los botones del **simulador de códigos** si tu PC no cuenta con cámara web: `SKU-6204-2R`, `SKU-VLV-420`, `SKU-FLT-880`).
  3. El sistema consulta la base de datos en tiempo real y muestra la ficha con **SKU, nombre, estado de disponibilidad, stock actual, stock mínimo y ubicación física** (pasillo y estante).

---

## 3. Rol: Empleado de Mantenimiento (`MANTENIMIENTO`)

El técnico de mantenimiento ejecuta las reparaciones en planta, opera el stock de repuestos y carga cotizaciones de proveedores.

### 3.1. Mis tareas asignadas
* **Objetivo:** Consultar las órdenes de trabajo asignadas al técnico y actualizar su porcentaje de avance.
* **Paso a paso:**
  1. Ingresá a **Mis tareas asignadas**.
  2. Filtrá tus tareas por estado (`Pendiente`, `En Curso`, `Completada`, `Demorada`).
  3. Deslizá o ingresá el **porcentaje de progreso (`0%` a `100%`)** y agregá **observaciones técnicas**.
  4. Al guardar:
     * Si el progreso supera `0%`, la tarea pasa automáticamente a **`En Curso`**.
     * Al llegar a `100%`, pasa automáticamente a **`Completada`**.

### 3.2. Gestionar incidencias
* **Objetivo:** Atender las incidencias reportadas por los operarios y avanzar su ciclo de vida técnico.
* **Transiciones de estado:**
  * `REPORTADA` → **`EN_TRIAGE`** (evaluación inicial del problema).
  * `EN_TRIAGE` → **`EN_REPARACION`** (intervención activa en máquina) o **`RECHAZADA`**.
  * `EN_REPARACION` → **`RESUELTA`** (una vez finalizada la reparación).

### 3.3. Registrar repuestos en reparación (Consumo de Stock)
* **Objetivo:** Descontar del almacén los repuestos utilizados durante una reparación activa.
* **Regla de negocio aplicada:** Solo se permite consumir repuestos sobre incidencias que estén en estado **`EN_REPARACION`**, verificando que la máquina coincida con la de la incidencia y que exista stock físico suficiente.
* **Paso a paso:**
  1. Seleccioná **Registrar repuestos en reparación**.
  2. Elegí el **Repuesto**, la **Incidencia en reparación** asociada y el número de **Orden de Trabajo** (ej. `OT-2026-501`).
  3. Ingresá la **Cantidad** utilizada y el **Motivo**.
  4. Al confirmar, el sistema descuenta el stock inmediatamente y deja trazabilidad del movimiento. Si el stock cae por debajo del mínimo, te ofrece generar un **Pedido de Compra**.

### 3.4. Consultar existencias y ubicaciones
* **Objetivo:** Buscar repuestos por código o nombre, verificar su semáforo de stock (`Disponible`, `Stock Bajo`, `Agotado`) y consultar su ubicación en estantería o su historial de trazabilidad.

### 3.5. Ingresar repuestos al almacén
* **Objetivo:** Registrar ingresos de stock con número de remito, proveedor, ubicación de guardado y técnico receptor.

### 3.6. Reportar faltantes y pedidos de compra
* **Objetivo:** Generar una solicitud de reposición cuando un repuesto está agotado o en nivel crítico.
* **Paso a paso:**
  1. Seleccioná el **Repuesto**, la **Cantidad** requerida y el nivel de **Prioridad** (`Baja`, `Media`, `Urgente`).
  2. Completá la **Justificación técnica** de la necesidad.
  3. Al confirmar, el pedido se crea con código `PED-2026-XXXXX` en estado **`Pendiente de aprobación`**.

### 3.7. Registrar cotizaciones
* **Objetivo:** Cargar el proveedor y el monto presupuestado en los pedidos que se encuentran en estado **`En cotización`**.
* **Paso a paso:**
  1. Ingresá a **Registrar cotizaciones** y filtrá por la pestaña **En cotización**.
  2. En la tarjeta del pedido, presioná **Registrar Cotización**.
  3. Completá el **Nombre del proveedor** y el **Monto estimado ($)** (> 0) y presioná **Guardar Cotización**.

---

## 4. Rol: Encargado de Mantenimiento (`ENCARGADO`)

El encargado administra los catálogos maestros (máquinas y repuestos), coordina las compras, recibe mercadería y delega tareas a los técnicos.

### 4.1. Gestionar la lista de compras
* **Objetivo:** Administrar el flujo de solicitudes de compra de repuestos.
* **Acciones disponibles:**
  * Para pedidos en **`Pendiente de aprobación`**: enviarlos a **`En cotización`** (para que Mantenimiento cargue presupuesto) o **`Rechazar`**.
  * Para pedidos en **`En cotización`** que ya tienen proveedor y monto cargado: **`✓ Aprobar Cotización`** o **`✕ Rechazar Pedido`**.
  * Consultar el **historial de recepciones parciales o totales** de cada pedido aprobado.

### 4.2. Cargar el stock recibido y sus ubicaciones (RN-08)
* **Objetivo:** Registrar la entrada física de mercadería correspondiente a pedidos de compra en estado **`Aprobado`**.
* **Paso a paso:**
  1. Seleccioná el **Pedido de compra aprobado**.
  2. Ingresá la **Cantidad recibida**, el número de **Remito**, el **Proveedor**, la **Ubicación física** en almacén y observaciones.
  3. El sistema incrementa automáticamente el stock disponible del repuesto:
     * Si la entrega es parcial, calcula la cantidad pendiente restante.
     * Si se completa la cantidad solicitada, cambia automáticamente el estado del pedido a **`Recibido`**.

### 4.3. Delegar tareas y supervisar su cumplimiento
* **Objetivo:** Crear órdenes de mantenimiento (`Preventivo`, `Correctivo` o `Predictivo`), asignarlas a un técnico activo y auditar su barra de progreso.
* **Paso a paso:**
  1. Completá **Código**, **Título**, **Descripción**, **Máquina**, **Técnico asignado**, **Prioridad**, **Tipo** y **Fecha límite**.
  2. Presioná crear tarea y monitoreá en el listado inferior el avance reportado por cada técnico.

### 4.4. Gestionar incidencias
* **Objetivo:** Supervisar todas las incidencias de la planta y realizar el cierre definitivo (**`RESUELTA` → `CERRADA`**) una vez validada la conformidad de la reparación.

### 4.5. Gestionar repuestos
* **Objetivo:** Alta, edición de datos maestros (código SKU, nombre, stock mínimo, unidad, ubicación) y baja/reactivación lógica (`activo` / `inactivo`) de repuestos del catálogo.

### 4.6. Gestionar máquinas
* **Objetivo:** Alta, modificación de parámetros operativos (código, nombre, tipo, sector, estado, criticidad, OEE, temperatura, presión, horas de operación, próximo mantenimiento y responsable) y desactivación/reactivación de equipos.

---

## 5. Rol: Gerencia / Administración (`GERENCIA`)

El perfil de Gerencia cuenta con una vista ejecutiva de control de planta, auditoría operacional en tiempo real y autorización presupuestaria de compras.

### 5.1. Consultar tableros de seguimiento
* **Objetivo:** Visualizar de un vistazo el estado operativo general de la planta en tiempo real.
* **Qué muestra:**
  * **Disponibilidad de Maquinaria:** Contadores con semáforo de máquinas **`Operativas`** (verde), **`En Alerta`** (amarillo), **`En Mantenimiento`** (azul) y **`Detenidas`** (rojo), con acceso directo al parque de máquinas.
  * **Fallas en Curso e Incidencias:** Cantidad total de incidencias abiertas en planta (excluyendo las ya resueltas o cerradas) y tarjetas de seguimiento con código de incidencia, máquina afectada, estado, técnico responsable, turno, prioridad y fecha de reporte.

### 5.2. Visualizar incidencias y reparaciones planificadas
* **Objetivo:** Auditar en detalle tanto los eventos imprevistos como el cumplimiento del calendario preventivo.
* **Pestañas:**
  1. **Incidencias de Planta:** Listado completo con filtros rápidos (`Todas`, `En Reparación`, `Resueltas`), mostrando técnico responsable, turno, fecha y cantidad de **evidencias fotográficas adjuntas**.
  2. **Reparaciones Planificadas:** Cronograma de tareas de **Mantenimiento Preventivo** con prioridad, equipo objetivo, técnico designado, fecha de intervención y porcentaje de avance completado.

### 5.3. Consultar el estado de las máquinas (y Alta RN-07)
* **Objetivo:** Monitorear la telemetría e indicadores de cada equipo industrial e incorporar nueva maquinaria.
* **Funciones:**
  * **Filtros combinados:** Por estado (`Todas`, `Operativas`, `En Alerta`, `En Taller`, `Detenidas`) y por **Sector de planta** (`Línea de Envasado A`, `Prensas y Formado`, `Servicios Centrales`, `Empaque Secundario`, `Zona Estéril`, `Planta Química`).
  * **Telemetría en cada tarjeta:** Indicador **OEE (%)** coloreado según rendimiento ($\ge 85\%$ verde, $\ge 65\%$ ámbar, $< 65\%$ rojo), **Temperatura**, **Presión**, **Horas de operación**, **Responsable** y **Próximo service**.
  * **Botón `+ Ingresar Máquina` (Regla RN-07):** Permite dar de alta un nuevo equipo en la base de datos y **genera automáticamente en el almacén su lista BOM de 3 repuestos críticos de seguridad** (Rodamiento, Correa sincrónica y Válvula reguladora) con sus umbrales mínimos y ubicaciones sugeridas.

### 5.4. Ver estadísticas e históricos
* **Objetivo:** Evaluar indicadores de confiabilidad industrial y costos acumulados de mantenimiento.
* **Qué muestra:**
  * **4 KPIs de Confiabilidad:**
    * **MTBF (Tiempo Medio Entre Fallas)** en horas.
    * **MTTR (Tiempo Medio de Reparación)** en horas.
    * **Tasa de Averías (%)** sobre horas operativas.
    * **OEE Promedio de Planta (%)**.
  * **Tendencia Semestral de Incidencias:** Evolución mes a mes de cantidad de fallas y horas de parada acumuladas.
  * **Ranking de Repuestos más Utilizados:** Piezas ordenadas por cantidad de reemplazos registrados, mostrando **inversión acumulada ($)** y **consumo promedio mensual (unid./mes)**.
  * **Distribución de Costos por Sector:** Monto invertido y porcentaje de participación de cada línea de la planta.

### 5.5. Aprobar compras y pedidos de repuestos
* **Objetivo:** Evaluar el impacto presupuestario y autorizar o rechazar órdenes de compra de repuestos.
* **Funciones:**
  * **KPIs Presupuestarios:** Cantidad de pedidos pendientes de aprobación, **Monto total por autorizar ($)**, **Urgencias activas** y total de **Compras aprobadas**.
  * **Acciones por pedido:**
    * **`✓ Aprobar Compra` / `✓ Autorizar Cotización`:** Aprueba la solicitud y marca la notificación como leída.
    * **`✕ Rechazar` / `✕ Cancelar`:** Desestima la solicitud.
    * **`Revocar`** (en pedidos aprobados aún no recibidos) o **`Reconsiderar y Aprobar`** (en pedidos rechazados).
    * **`Marcar como leída`** en notificaciones nuevas (identificadas con el badge `NUEVO`).
  * **Acciones masivas en cabecera:**
    * **`✓ Aprobar pendientes ($...)`:** Autoriza en un solo clic todas las solicitudes pendientes y en cotización.
    * **`✓ Marcar leídas`:** Limpia todas las notificaciones pendientes de lectura.
