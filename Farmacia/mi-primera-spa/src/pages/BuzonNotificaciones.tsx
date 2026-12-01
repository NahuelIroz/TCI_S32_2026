import { useEffect, useState } from "react";
import {
  marcarNotificacionComoLeida,
  obtenerNotificaciones,
  type NotificacionAPI,
  type TipoNotificacionCorreo,
} from "../services/notificacionesService";
import "./styles.css";

interface BuzonNotificacionesProps {
  onBack?: () => void;
}

function formatearFecha(fecha: string): string {
  const valor = new Date(fecha);
  if (Number.isNaN(valor.getTime())) return fecha;
  return valor.toLocaleString("es-AR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function BuzonNotificaciones({ onBack }: BuzonNotificacionesProps) {
  const [correos, setCorreos] = useState<NotificacionAPI[]>([]);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState("");
  const [filtroTipo, setFiltroTipo] = useState<string>("todos");

  useEffect(() => {
    let activo = true;

    async function cargar() {
      try {
        setCargando(true);
        setError("");
        const data = await obtenerNotificaciones();
        if (activo) {
          setCorreos(data);
        }
      } catch (err) {
        if (activo) {
          setError(
            err instanceof Error
              ? err.message
              : "No se pudieron cargar las notificaciones."
          );
        }
      } finally {
        if (activo) {
          setCargando(false);
        }
      }
    }

    void cargar();
    return () => {
      activo = false;
    };
  }, []);

  const handleMarcarLeido = async (id: number) => {
    try {
      setError("");
      const actualizada = await marcarNotificacionComoLeida(id);
      setCorreos((prev) =>
        prev.map((c) => (c.id === actualizada.id ? actualizada : c))
      );
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "No se pudo marcar la notificación como leída."
      );
    }
  };

  const correosFiltrados = correos.filter((c) => {
    if (filtroTipo === "todos") return true;
    return c.tipo === filtroTipo;
  });

  const getTipoTag = (tipo: TipoNotificacionCorreo) => {
    switch (tipo) {
      case "alerta_umbral":
        return { label: "RN-02 · Umbral Mínimo", clase: "badge-urgente" };
      case "solicitud_compra":
        return { label: "RN-04 · Pedido de Compra", clase: "badge-cotizacion" };
      case "cambio_parte":
        return { label: "RN-01 · Cambio de Parte", clase: "badge-aprobado" };
      case "liberacion_reserva":
        return { label: "RN-05 / RN-10 · Reserva", clase: "badge-pendiente" };
      case "informe_resolucion":
        return { label: "RN-09 · Resolución", clase: "badge-aprobado" };
      default:
        return { label: "RN-09 · Incidente", clase: "badge-cotizacion" };
    }
  };

  return (
    <div className="incidencia-container">
      <header className="incidencia-header">
        <button
          type="button"
          className="boton-volver"
          onClick={onBack}
          aria-label="Volver"
        >
          ←
        </button>
        <h1>Buzón de Avisos y Notificaciones</h1>
      </header>

      <div className="gestion-compras-body">
        <div className="subpantalla-encabezado">
          <span className="badge-seccion verde">Puerto de Notificaciones · Persistido en DB</span>
          <p className="subpantalla-descripcion">
            Registro unificado de avisos emitidos desde el backend (incidentes, consumos, solicitudes de compra, resoluciones, reservas y alertas de umbral RN-02).
          </p>
        </div>

        {error && (
          <div className="alerta-error" role="alert">
            ⚠️ {error}
          </div>
        )}

        <div className="kpi-grid">
          <div className="kpi-card">
            <span className="kpi-label">Total Emitidos</span>
            <strong className="kpi-value text-blue">{correos.length}</strong>
            <span className="kpi-desc">Avisos registrados en PostgreSQL</span>
          </div>
          <div className="kpi-card">
            <span className="kpi-label">No Leídos</span>
            <strong className="kpi-value text-amber">
              {correos.filter((c) => !c.leido).length}
            </strong>
            <span className="kpi-desc">Avisos pendientes de lectura</span>
          </div>
          <div className="kpi-card">
            <span className="kpi-label">Fuente</span>
            <strong className="kpi-value text-green">Backend API</strong>
          </div>
        </div>

        <div className="filtro-tabs">
          <button
            type="button"
            className={`filtro-tab ${filtroTipo === "todos" ? "active" : ""}`}
            onClick={() => setFiltroTipo("todos")}
          >
            Todos ({correos.length})
          </button>
          <button
            type="button"
            className={`filtro-tab ${filtroTipo === "alerta_umbral" ? "active" : ""}`}
            onClick={() => setFiltroTipo("alerta_umbral")}
          >
            Alertas Umbral
          </button>
          <button
            type="button"
            className={`filtro-tab ${filtroTipo === "liberacion_reserva" ? "active" : ""}`}
            onClick={() => setFiltroTipo("liberacion_reserva")}
          >
            Reservas
          </button>
          <button
            type="button"
            className={`filtro-tab ${filtroTipo === "solicitud_compra" ? "active" : ""}`}
            onClick={() => setFiltroTipo("solicitud_compra")}
          >
            Compras
          </button>
          <button
            type="button"
            className={`filtro-tab ${filtroTipo === "cambio_parte" ? "active" : ""}`}
            onClick={() => setFiltroTipo("cambio_parte")}
          >
            Cambios de Parte
          </button>
          <button
            type="button"
            className={`filtro-tab ${filtroTipo === "incidente" ? "active" : ""}`}
            onClick={() => setFiltroTipo("incidente")}
          >
            Incidentes
          </button>
        </div>

        {cargando ? (
          <p className="no-items-msg">Cargando avisos del sistema...</p>
        ) : correosFiltrados.length === 0 ? (
          <p className="no-items-msg">No hay avisos registrados en esta categoría.</p>
        ) : (
          <div className="pedidos-lista">
            {correosFiltrados.map((correo) => {
              const tag = getTipoTag(correo.tipo);
              return (
                <div
                  key={correo.id}
                  className={`pedido-card ${!correo.leido ? "notificacion-no-leida" : ""}`}
                >
                  <div className="pedido-header">
                    <div>
                      <span className="pedido-id">{correo.codigo}</span>
                      <span className={`badge-estado-pedido ${tag.clase}`}>
                        {tag.label}
                      </span>
                    </div>
                    <span className="timeline-fecha">
                      {formatearFecha(correo.fecha)}
                    </span>
                  </div>

                  <h3 className="pedido-titulo">{correo.asunto}</h3>

                  <div className="correo-destinatarios-box">
                    <span className="detalle-rotulo">Destinatarios (to):</span>
                    <div className="destinatarios-tags">
                      {correo.destinatarios.map((d) => (
                        <span key={d} className="destinatario-chip">
                          ✉️ {d}
                        </span>
                      ))}
                    </div>
                  </div>

                  <p className="pedido-justificacion correo-cuerpo-box">
                    {correo.cuerpo}
                  </p>

                  <div className="pedido-acciones">
                    {!correo.leido ? (
                      <button
                        type="button"
                        className="btn-accion btn-aprobar"
                        onClick={() => void handleMarcarLeido(correo.id)}
                      >
                        ✓ Marcar como leído
                      </button>
                    ) : (
                      <span className="estado-finalizado-label">
                        ✓ Aviso revisado
                      </span>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
