# Galería de Pantallas — Pharma (PC y Mobile)

Documento visual con capturas reales de la aplicación en ejecución (`http://localhost:5173`, conectada a FastAPI y PostgreSQL), comparando la experiencia en **Escritorio PC (`1366×850`)** y **Mobile (`390×844`)** a lo largo de todos los roles del sistema.

---

## Índice

1. [Inicio de Sesión (Login)](#1-inicio-de-sesión-login)
2. [Operario — Panel de Inicio](#2-operario--panel-de-inicio)
3. [Operario — Reportar Incidencia](#3-operario--reportar-incidencia)
4. [Operario / Mantenimiento — Lector QR (`SKU-6204-2R`)](#4-operario--mantenimiento--lector-qr-sku-6204-2r)
5. [Mantenimiento — Registrar Repuestos en Reparación (RN-01 / RN-05)](#5-mantenimiento--registrar-repuestos-en-reparación-rn-01--rn-05)
6. [Encargado — Gestión de Lista de Compras (RN-04)](#6-encargado--gestión-de-lista-de-compras-rn-04)
7. [Encargado — Ingreso de Nueva Maquinaria y BOM (RN-07)](#7-encargado--ingreso-de-nueva-maquinaria-y-bom-rn-07)
8. [Gerencia — Tablero de Seguimiento Ejecutivo](#8-gerencia--tablero-de-seguimiento-ejecutivo)
9. [Gerencia — Estadísticas e Históricos](#9-gerencia--estadísticas-e-históricos)
10. [Gerencia — Seguimiento de Compras (Solo Consulta)](#10-gerencia--seguimiento-de-compras-solo-consulta)

---

## 1. Inicio de Sesión (Login)

Autenticación contra `POST /api/v1/auth/login` con contraseñas hasheadas (`bcrypt`) y emisión de token JWT.

| Vista PC (`1366×850`) | Vista Mobile (`390×844`) |
| :---: | :---: |
| ![Login PC](capturas/01_login_pc.png) | ![Login Mobile](capturas/01_login_mobile.png) |

---

## 2. Operario — Panel de Inicio

Dashboard personalizado para el rol `OPERARIO` con accesos rápidos a reporte de incidencias, seguimiento propio y lector QR.

| Vista PC (`1366×850`) | Vista Mobile (`390×844`) |
| :---: | :---: |
| ![Operario Home PC](capturas/02_operario_home_pc.png) | ![Operario Home Mobile](capturas/02_operario_home_mobile.png) |

---

## 3. Operario — Reportar Incidencia

Formulario de carga de fallas en planta con selección de máquina desde PostgreSQL, turno, prioridad, descripción y carga de hasta 5 fotografías. La autoría se toma automáticamente del JWT.

| Vista PC (`1366×850`) | Vista Mobile (`390×844`) |
| :---: | :---: |
| ![Reportar Incidencia PC](capturas/03_operario_reportar_incidencia_pc.png) | ![Reportar Incidencia Mobile](capturas/03_operario_reportar_incidencia_mobile.png) |

---

## 4. Operario / Mantenimiento — Lector QR (`SKU-6204-2R`)

Escáner conectado a `GET /api/v1/scanner/{codigo}` con cámara en vivo, fallback **Escanear desde foto** para dispositivos móviles en HTTP y ficha en tiempo real con **Stock físico**, **Disponible libre**, **Stock mínimo** y **Ubicación**.

| Vista PC (`1366×850`) | Vista Mobile (`390×844`) |
| :---: | :---: |
| ![Lector QR PC](capturas/04_operario_lector_qr_pc.png) | ![Lector QR Mobile](capturas/04_operario_lector_qr_mobile.png) |

---

## 5. Mantenimiento — Registrar Repuestos en Reparación (RN-01 / RN-05)

Descuento real de stock sobre incidencias en estado `EN_REPARACION`, mostrando **Stock Físico**, **Reservado (RN-05)**, **Disponible Libre** y **Umbral Mínimo** calculados desde PostgreSQL, más el historial de consumos recientes.

| Vista PC (`1366×850`) | Vista Mobile (`390×844`) |
| :---: | :---: |
| ![Registrar Uso PC](capturas/05_mantenimiento_registrar_uso_pc.png) | ![Registrar Uso Mobile](capturas/05_mantenimiento_registrar_uso_mobile.png) |

---

## 6. Encargado — Gestión de Lista de Compras (RN-04)

Panel operativo de compras para `ENCARGADO` con KPIs en vivo, filtros por estado, urgencia canónica (`Urgente` / `Normal`), validación de cotización obligatoria antes de aprobar e historial de recepciones.

| Vista PC (`1366×850`) | Vista Mobile (`390×844`) |
| :---: | :---: |
| ![Gestión Compras PC](capturas/06_encargado_gestion_compras_pc.png) | ![Gestión Compras Mobile](capturas/06_encargado_gestion_compras_mobile.png) |

---

## 7. Encargado — Ingreso de Nueva Maquinaria y BOM (RN-07)

Alta atómica de nueva maquinaria industrial y generación automática de su lista BOM de repuestos críticos iniciando con **`disponible = 0`** (sin inventar existencia ficticia).

| Vista PC (`1366×850`) | Vista Mobile (`390×844`) |
| :---: | :---: |
| ![Alta Maquinaria BOM PC](capturas/07_encargado_alta_maquinaria_bom_pc.png) | ![Alta Maquinaria BOM Mobile](capturas/07_encargado_alta_maquinaria_bom_mobile.png) |

---

## 8. Gerencia — Tablero de Seguimiento Ejecutivo

Vista consolidada para `GERENCIA` con semáforo de disponibilidad de flota (`Operativas`, `En Alerta`, `En Mantenimiento`, `Detenidas`), OEE promedio y listado de incidencias activas en planta.

| Vista PC (`1366×850`) | Vista Mobile (`390×844`) |
| :---: | :---: |
| ![Tablero Gerencia PC](capturas/08_gerencia_tablero_pc.png) | ![Tablero Gerencia Mobile](capturas/08_gerencia_tablero_mobile.png) |

---

## 9. Gerencia — Estadísticas e Históricos

Indicadores de confiabilidad industrial (`MTBF`, `MTTR`, tasa de averías, OEE promedio), tendencia semestral de fallas/paradas, ranking de repuestos más utilizados y distribución de costos por sector.

| Vista PC (`1366×850`) | Vista Mobile (`390×844`) |
| :---: | :---: |
| ![Estadísticas PC](capturas/09_gerencia_estadisticas_pc.png) | ![Estadísticas Mobile](capturas/09_gerencia_estadisticas_mobile.png) |

---

## 10. Gerencia — Seguimiento de Compras (Solo Consulta)

Seguimiento presupuestario y de urgencias para `GERENCIA` estrictamente en modo **solo lectura** (sin botones ni rutas de aprobación/rechazo, cumpliendo NI-02).

| Vista PC (`1366×850`) | Vista Mobile (`390×844`) |
| :---: | :---: |
| ![Compras Gerencia PC](capturas/10_gerencia_compras_consulta_pc.png) | ![Compras Gerencia Mobile](capturas/10_gerencia_compras_consulta_mobile.png) |
