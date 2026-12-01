export type RolUsuario =
  | "OPERARIO"
  | "MANTENIMIENTO"
  | "ENCARGADO"
  | "GERENCIA";


export type Permiso =
  | "incidencias.crear"
  | "maquinas.escanear"
  | "incidencias.consultar"
  | "incidencias.gestionar"
  | "stock.consultar"
  | "stock.ingresar"
  | "reparaciones.registrar_uso"
  | "compras.crear"
  | "compras.gestionar"
  | "compras.cotizar"
  | "compras.enviar_cotizacion"
  | "compras.aprobar"
  | "reservas.liberar"
  | "tareas.supervisar"
  | "tareas.consultar_propias"
  | "tableros.consultar"
  | "maquinas.consultar"
  | "estadisticas.consultar"
  | "repuestos.gestionar"
  | "maquinas.gestionar"
  | "compras.notificaciones";

export const permisosPorRol: Record<RolUsuario, Permiso[]> = {
  OPERARIO: [
    "incidencias.crear",
    "incidencias.consultar",
    "maquinas.escanear",
  ],

  MANTENIMIENTO: [
    "stock.ingresar",
    "stock.consultar",
    "maquinas.escanear",
    "reparaciones.registrar_uso",
    "compras.crear",
    "compras.gestionar",
    "compras.cotizar",
    "incidencias.gestionar",
    "tareas.consultar_propias",
  ],

  ENCARGADO: [
    "compras.gestionar",
    "compras.enviar_cotizacion",
    "compras.aprobar",
    "stock.ingresar",
    "tareas.supervisar",
    "reservas.liberar",
    "stock.consultar",
    "maquinas.consultar",
    "incidencias.gestionar",
    "repuestos.gestionar",
    "maquinas.gestionar",
  ],

  GERENCIA: [
    "tableros.consultar",
    "incidencias.consultar",
    "maquinas.consultar",
    "estadisticas.consultar",
    "compras.notificaciones",
  ],
};


export function tienePermiso(
  rol: RolUsuario,
  permiso: Permiso
): boolean {
  return permisosPorRol[rol].includes(permiso);
}

export interface PerfilUsuario {
  id: string;
  usuario: string;
  nombre: string;
  rol: RolUsuario;
  titulo: string;
  etiqueta: string;
  turno: string;
  avatar: string;
}

export const PERFILES: Record<string, PerfilUsuario> = {
  operario: {
    id: "operario",
    usuario: "operario",
    nombre: "Juan Pérez",
    rol: "OPERARIO",
    titulo: "Operario de planta",
    etiqueta: "",
    turno: "Turno Mañana",
    avatar: "JP",
  },
  mantenimiento: {
    id: "mantenimiento",
    usuario: "mantenimiento",
    nombre: "Carlos Gómez",
    rol: "MANTENIMIENTO",
    titulo: "Empleado de mantenimiento",
    etiqueta: "Operar stock",
    turno: "Turno Mañana",
    avatar: "EM",
  },
  encargado: {
    id: "encargado",
    usuario: "encargado",
    nombre: "Ing. Martín Bianchi",
    rol: "ENCARGADO",
    titulo: "Encargado de mantenimiento",
    etiqueta: "Administrar",
    turno: "Turno Central",
    avatar: "MB",
  },
  gerencia: {
    id: "gerencia",
    usuario: "gerencia",
    nombre: "Lic. Valeria Rossi",
    rol: "GERENCIA",
    titulo: "Gerencia / Administración",
    etiqueta: "Solo lectura",
    turno: "Sede Central",
    avatar: "VR",
  },
  admin: {
    id: "admin",
    usuario: "admin",
    nombre: "Ing. Martín Bianchi",
    rol: "ENCARGADO",
    titulo: "Encargado de mantenimiento",
    etiqueta: "Administrar",
    turno: "Turno Central",
    avatar: "MB",
  },
};

export type TipoIconoAccion =
  | "stock-in"
  | "stock"
  | "scan"
  | "tools"
  | "compras"
  | "report"
  | "incidents"
  | "tasks"
  | "shield-check"
  | "dashboard"
  | "machine"
  | "stats"
  | "bell"
  | "cart-check";

export interface AccionPerfil {
  id: string;
  permiso: Permiso;
  titulo: string;
  descripcion: string;
  icono: TipoIconoAccion;
  color: "blue" | "green" | "purple" | "orange" | "teal" | "slate";
}

export function getAccionesParaRol(rol: RolUsuario): AccionPerfil[] {
  if (rol === "OPERARIO") {
    return [
      {
        id: "reportar-incidencia",
        permiso: "incidencias.crear",
        titulo: "Reportar incidencia",
        descripcion: "Foto + máquina + descripción de la falla",
        icono: "report",
        color: "purple",
      },
      {
        id: "mis-incidencias",
        permiso: "incidencias.consultar",
        titulo: "Mis incidencias",
        descripcion: "Ver estado y seguimiento de mis reportes",
        icono: "incidents",
        color: "blue",
      },
      {
        id: "escanear-qr",
        permiso: "maquinas.escanear",
        titulo: "Escanear códigos QR o de barras",
        descripcion: "Identificar máquinas y equipos con la cámara",
        icono: "scan",
        color: "teal",
      },
    ];
  }

  if (rol === "MANTENIMIENTO") {
    return [
      {
        id: "mis-tareas",
        permiso: "tareas.consultar_propias",
        titulo: "Mis tareas asignadas",
        descripcion: "Consultar trabajos asignados y registrar su avance",
        icono: "tasks",
        color: "teal",
      },
      {
        id: "ingresar-stock",
        permiso: "stock.ingresar",
        titulo: "Ingresar repuestos al almacén",
        descripcion: "Alta y recepción de repuestos en depósito",
        icono: "stock-in",
        color: "green",
      },
      {
        id: "consultar-stock",
        permiso: "stock.consultar",
        titulo: "Consultar existencias y ubicaciones",
        descripcion: "Buscar piezas, stock disponible y estanterías",
        icono: "stock",
        color: "blue",
      },
      {
        id: "escanear-qr",
        permiso: "maquinas.escanear",
        titulo: "Escanear códigos QR o de barras",
        descripcion: "Identificar piezas o máquinas con la cámara",
        icono: "scan",
        color: "teal",
      },
      {
        id: "registrar-uso",
        permiso: "reparaciones.registrar_uso",
        titulo: "Registrar repuestos en reparación",
        descripcion: "Descontar repuestos y cantidades utilizadas",
        icono: "tools",
        color: "orange",
      },
      {
        id: "pedidos-compra",
        permiso: "compras.crear",
        titulo: "Reportar faltantes y pedidos de compra",
        descripcion: "Generar solicitudes de reposición de materiales",
        icono: "compras",
        color: "purple",
      },
      {
        id: "gestionar-compras",
        permiso: "compras.gestionar",
        titulo: "Registrar cotizaciones",
        descripcion: "Consultar solicitudes y cargar cotizaciones de proveedores",
        icono: "cart-check",
        color: "green",
      },
      {
        id: "gestionar-incidencias",
        permiso: "incidencias.gestionar",
        titulo: "Gestionar incidencias",
        descripcion: "Consultar incidencias y actualizar sus estados según el rol",
        icono: "incidents",
        color: "blue",
      },
    ];
  }

  if (rol === "ENCARGADO") {
    return [
      {
        id: "gestionar-compras",
        permiso: "compras.gestionar",
        titulo: "Gestionar la lista de compras",
        descripcion: "Revisar cotizaciones, pedidos y necesidades de reposición",
        icono: "cart-check",
        color: "green",
      },
      {
        id: "cargar-stock-recibido",
        permiso: "stock.ingresar",
        titulo: "Cargar el stock recibido y sus ubicaciones",
        descripcion: "Registrar remitos de ingreso y asignar ubicación física en depósito",
        icono: "stock-in",
        color: "blue",
      },
      {
        id: "supervisar-tareas",
        permiso: "tareas.supervisar",
        titulo: "Delegar tareas y supervisar su cumplimiento",
        descripcion: "Asignar trabajos a técnicos y auditar avance de preventivos",
        icono: "tasks",
        color: "orange",
      },
      {
        id: "gestionar-incidencias",
        permiso: "incidencias.gestionar",
        titulo: "Gestionar incidencias",
        descripcion: "Consultar incidencias y actualizar sus estados según el rol",
        icono: "incidents",
        color: "blue",
      },
      {
        id: "gestionar-repuestos",
        permiso: "repuestos.gestionar",
        titulo: "Gestionar repuestos",
        descripcion: "Agregar, editar, desactivar y reactivar repuestos del almacén",
        icono: "stock",
        color: "teal",
      },
      {
        id: "gestionar-maquinas",
        permiso: "maquinas.gestionar",
        titulo: "Gestionar máquinas",
        descripcion: "Agregar, editar, desactivar y reactivar máquinas",
        icono: "machine",
        color: "teal",
      },
    ];
  }

  // GERENCIA
  return [
    {
      id: "tableros-seguimiento",
      permiso: "tableros.consultar",
      titulo: "Consultar tableros de seguimiento.",
      descripcion: "Indicadores ejecutivos, disponibilidad global y cumplimiento OEE",
      icono: "dashboard",
      color: "blue",
    },
    {
      id: "visualizar-incidencias",
      permiso: "incidencias.consultar",
      titulo: "Visualizar incidencias y reparaciones planificadas.",
      descripcion: "Seguimiento en tiempo real de paradas y calendario de trabajos",
      icono: "incidents",
      color: "orange",
    },
    {
      id: "estado-maquinas",
      permiso: "maquinas.consultar",
      titulo: "Consultar el estado de las máquinas.",
      descripcion: "Parque de maquinaria con telemetría, semáforo operativo y criticidad",
      icono: "machine",
      color: "teal",
    },
    {
      id: "estadisticas-historicos",
      permiso: "estadisticas.consultar",
      titulo: "Ver estadísticas e históricos.",
      descripcion: "Métricas MTTR/MTBF, tasa de averías y costos de repuestos acumulados",
      icono: "stats",
      color: "purple",
    },
    {
      id: "notificaciones-compras",
      permiso: "compras.notificaciones",
      titulo: "Consultar compras y pedidos de repuestos.",
      descripcion: "Seguimiento ejecutivo de compras, presupuestos y estado de pedidos (solo consulta)",
      icono: "cart-check",
      color: "green",
    },
  ];
}
