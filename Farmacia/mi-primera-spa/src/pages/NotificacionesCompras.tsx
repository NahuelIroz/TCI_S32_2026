import { useState, useEffect } from "react";
import {
  obtenerPedidosCompra,
  type PedidoCompraAPI,
} from "../services/pedidosCompraService";
import "./styles.css";

interface NotificacionesComprasProps {
  onBack?: () => void;
}

function formatearFecha(fecha: string): string {
  const valor = new Date(fecha);
  if (Number.isNaN(valor.getTime())) {
    return fecha;
  }
  return valor.toLocaleDateString("es-AR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  });
}

function etiquetaUrgencia(prioridad: PedidoCompraAPI["prioridad"]): string {
  return prioridad === "urgente" ? "Urgente" : "Normal";
}

export default function NotificacionesCompras({
  onBack,
}: NotificacionesComprasProps) {
  const [pedidos, setPedidos] = useState<PedidoCompraAPI[]>([]);
  const [cargando, setCargando] = useState<boolean>(true);
  const [error, setError] = useState<string>("");
  const [filtro, setFiltro] = useState<"todos" | "pendientes" | "aprobados" | "urgentes">("todos");

  useEffect(() => {
    let montado = true;

    async function cargar() {
      try {
        setCargando(true);
        setError("");
        const data = await obtenerPedidosCompra();
        if (montado) {
          setPedidos(data);
        }
      } catch (err) {
        if (montado) {
          setError(
            err instanceof Error
              ? err.message
              : "No se pudieron cargar las solicitudes de compra."
          );
        }
      } finally {
        if (montado) {
          setCargando(false);
        }
      }
    }

    void cargar();

    return () => {
      montado = false;
    };
  }, []);

  const totalPendientes = pedidos.filter(
    (p) => p.estado === "Pendiente de aprobación" || p.estado === "En cotización"
  ).length;
  const totalAprobados = pedidos.filter((p) => p.estado === "Aprobado").length;
  const totalUrgentes = pedidos.filter(
    (p) => p.prioridad === "urgente" && p.estado !== "Recibido" && p.estado !== "Rechazado"
  ).length;

  const montoTotalPendiente = pedidos
    .filter((p) => p.estado === "Pendiente de aprobación" || p.estado === "En cotización")
    .reduce((acc, curr) => acc + curr.monto_estimado, 0);

  const pedidosFiltrados = pedidos.filter((p) => {
    if (filtro === "pendientes") return p.estado === "Pendiente de aprobación" || p.estado === "En cotización";
    if (filtro === "aprobados") return p.estado === "Aprobado";
    if (filtro === "urgentes") return p.prioridad === "urgente";
    return true;
  });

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
        <h1>Seguimiento de Compras y Pedidos</h1>
      </header>

      <div className="gestion-compras-body">
        <div className="subpantalla-encabezado">
          <span className="badge-seccion verde">Perfil Gerencia · Solo consulta</span>
          <p className="subpantalla-descripcion">
            Seguimiento ejecutivo de solicitudes de compra, urgencias, presupuestos y estados. Las aprobaciones y rechazos son realizados por el Encargado de Mantenimiento.
          </p>
        </div>

        {error && (
          <div className="alerta-error" role="alert">
            ⚠️ {error}
          </div>
        )}

        <div className="kpi-grid">
          <div className="kpi-card">
            <span className="kpi-label">En Trámite</span>
            <strong className="kpi-value text-amber">{totalPendientes}</strong>
            <span className="kpi-desc">Pendientes o en cotización</span>
          </div>

          <div className="kpi-card">
            <span className="kpi-label">Monto en Curso</span>
            <strong className="kpi-value text-blue">
              ${montoTotalPendiente.toLocaleString("es-AR")}
            </strong>
            <span className="kpi-desc">Impacto presupuestario estimado</span>
          </div>

          <div className="kpi-card">
            <span className="kpi-label">Urgencias Activas</span>
            <strong className="kpi-value text-red">{totalUrgentes}</strong>
            <span className="kpi-desc">Solicitudes con urgencia crítica</span>
          </div>

          <div className="kpi-card">
            <span className="kpi-label">Compras Aprobadas</span>
            <strong className="kpi-value text-purple">{totalAprobados}</strong>
            <span className="kpi-desc">Autorizadas por Encargado</span>
          </div>
        </div>

        <div className="filtro-tabs">
          <button
            type="button"
            className={`filtro-tab ${filtro === "todos" ? "active" : ""}`}
            onClick={() => setFiltro("todos")}
          >
            Todos ({pedidos.length})
          </button>
          <button
            type="button"
            className={`filtro-tab ${filtro === "pendientes" ? "active" : ""}`}
            onClick={() => setFiltro("pendientes")}
          >
            En trámite ({totalPendientes})
          </button>
          <button
            type="button"
            className={`filtro-tab ${filtro === "aprobados" ? "active" : ""}`}
            onClick={() => setFiltro("aprobados")}
          >
            Aprobados ({totalAprobados})
          </button>
          <button
            type="button"
            className={`filtro-tab ${filtro === "urgentes" ? "active" : ""}`}
            onClick={() => setFiltro("urgentes")}
          >
            Urgentes ({totalUrgentes})
          </button>
        </div>

        {cargando ? (
          <p className="no-items-msg">Cargando solicitudes de compra...</p>
        ) : (
          <div className="pedidos-lista">
            {pedidosFiltrados.length === 0 ? (
              <p className="no-items-msg">No hay órdenes en esta categoría.</p>
            ) : (
              pedidosFiltrados.map((pedido) => (
                <div key={pedido.id} className="pedido-card">
                  <div className="pedido-header">
                    <div>
                      <span className="pedido-id">{pedido.codigo_pedido}</span>
                      <span className="pedido-sku">{pedido.codigo}</span>
                    </div>
                    <div className="pedido-badges">
                      <span
                        className={`badge-prioridad ${
                          pedido.prioridad === "urgente"
                            ? "badge-urgente"
                            : "badge-media"
                        }`}
                      >
                        {etiquetaUrgencia(pedido.prioridad)}
                      </span>
                      <span
                        className={`badge-estado-pedido ${
                          pedido.estado === "Aprobado"
                            ? "badge-aprobado"
                            : pedido.estado === "Pendiente de aprobación"
                            ? "badge-pendiente"
                            : pedido.estado === "Rechazado"
                            ? "badge-rechazado"
                            : "badge-cotizacion"
                        }`}
                      >
                        {pedido.estado}
                      </span>
                    </div>
                  </div>

                  <h3 className="pedido-titulo">
                    Solicitud de reposición: {pedido.repuesto_nombre}
                  </h3>

                  <p className="pedido-justificacion">
                    <strong>Motivo / Justificación:</strong> {pedido.justificacion}
                  </p>

                  <div className="pedido-detalles-grid">
                    <div>
                      <span className="detalle-rotulo">Cantidad solicitada:</span>
                      <span className="detalle-valor">
                        {pedido.cantidad} {pedido.unidad}
                      </span>
                    </div>
                    <div>
                      <span className="detalle-rotulo">Impacto presupuestario:</span>
                      <span className="detalle-valor text-blue">
                        {pedido.monto_estimado > 0
                          ? `$${pedido.monto_estimado.toLocaleString("es-AR")}`
                          : "Pendiente de cotización"}
                      </span>
                    </div>
                    <div>
                      <span className="detalle-rotulo">Solicitante:</span>
                      <span className="detalle-valor">{pedido.solicitante}</span>
                    </div>
                    <div>
                      <span className="detalle-rotulo">Proveedor:</span>
                      <span className="detalle-valor">
                        {pedido.proveedor || "Sin definir"}
                      </span>
                    </div>
                    <div>
                      <span className="detalle-rotulo">Fecha de emisión:</span>
                      <span className="detalle-valor">
                        {formatearFecha(pedido.fecha)}
                      </span>
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>
        )}
      </div>
    </div>
  );
}
