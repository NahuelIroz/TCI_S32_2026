import { useEffect, useState } from "react";
import {
  ejecutarReservaPreventivo,
  liberarReserva,
  obtenerReservas,
  type ReservaAPI,
} from "../services/reservasService";
import "./styles.css";

interface LiberarReservasProps {
  onBack?: () => void;
}

function formatearFecha(fecha: string | null): string {
  if (!fecha) return "";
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

export default function LiberarReservas({ onBack }: LiberarReservasProps) {
  const [reservas, setReservas] = useState<ReservaAPI[]>([]);
  const [cargando, setCargando] = useState(true);
  const [procesandoId, setProcesandoId] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [reservaSeleccionada, setReservaSeleccionada] = useState<ReservaAPI | null>(null);
  const [motivoLiberacion, setMotivoLiberacion] = useState("");
  const [mensajeExito, setMensajeExito] = useState("");

  async function cargarReservas() {
    try {
      setCargando(true);
      setError("");
      const data = await obtenerReservas();
      setReservas(data);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "No se pudieron cargar las reservas."
      );
    } finally {
      setCargando(false);
    }
  }

  useEffect(() => {
    void cargarReservas();
  }, []);

  const handleAutorizar = (reserva: ReservaAPI) => {
    setReservaSeleccionada(reserva);
    setMotivoLiberacion(
      `Liberación autorizada para orden de intervención inmediata en ${reserva.maquina}.`
    );
    setError("");
    setMensajeExito("");
  };

  const handleConfirmarLiberacion = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!reservaSeleccionada || procesandoId !== null) return;

    try {
      setProcesandoId(reservaSeleccionada.id);
      setError("");
      const actualizada = await liberarReserva(
        reservaSeleccionada.id,
        motivoLiberacion.trim()
      );
      setReservas((prev) =>
        prev.map((r) => (r.id === actualizada.id ? actualizada : r))
      );
      setMensajeExito(
        `✓ Reserva ${actualizada.codigo} liberada por Encargado (RN-05). Se registró y emitió el aviso inmediato en el buzón de notificaciones.`
      );
      setReservaSeleccionada(null);
      setMotivoLiberacion("");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "No se pudo liberar la reserva."
      );
    } finally {
      setProcesandoId(null);
    }
  };

  const handleEjecutarPreventivo = async (reserva: ReservaAPI) => {
    if (procesandoId !== null) return;
    const confirmado = window.confirm(
      `¿Confirmás ejecutar el mantenimiento preventivo ${reserva.codigo} y descontar ${reserva.cantidad} ${reserva.unidad} del stock físico (RN-10)?`
    );
    if (!confirmado) return;

    try {
      setProcesandoId(reserva.id);
      setError("");
      setMensajeExito("");
      const resultado = await ejecutarReservaPreventivo(reserva.id, reserva.codigo);
      setReservas((prev) =>
        prev.map((r) => (r.id === resultado.reserva.id ? resultado.reserva : r))
      );
      setMensajeExito(
        `✓ RN-10 Ejecutado: Se descontaron ${reserva.cantidad} ${reserva.unidad} y se consumió la reserva ${reserva.codigo} en la misma transacción. Stock físico restante: ${resultado.stock_actual}.`
      );
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "No se pudo ejecutar la reserva preventiva."
      );
    } finally {
      setProcesandoId(null);
    }
  };

  const reservasActivas = reservas.filter((r) => r.estado === "Activa");
  const reservasLiberadas = reservas.filter((r) => r.estado === "Liberada");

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
        <h1>Gestión y Liberación de Reservas</h1>
      </header>

      <div className="gestion-compras-body">
        <div className="subpantalla-encabezado">
          <p className="subpantalla-descripcion">
            Autorizá la liberación de repuestos reservados (RN-05) o ejecutá consumos preventivos atómicos (RN-10) persistidos en PostgreSQL.
          </p>
        </div>

        {mensajeExito && (
          <div className="feedback-banner feedback-banner-success" role="status">
            {mensajeExito}
          </div>
        )}

        {error && (
          <div className="alerta-error" role="alert">
            ⚠️ {error}
          </div>
        )}

        {reservaSeleccionada && (
          <form
            className="formulario-delegar-tarea"
            onSubmit={(e) => void handleConfirmarLiberacion(e)}
          >
            <h3>Confirmar Autorización de Liberación</h3>
            <p className="modal-subtexto">
              Estás a punto de desbloquear{" "}
              <strong>
                {reservaSeleccionada.cantidad} {reservaSeleccionada.unidad}
              </strong>{" "}
              de <strong>{reservaSeleccionada.repuesto_nombre}</strong> (
              {reservaSeleccionada.codigo}).
            </p>

            <div className="form-group">
              <label htmlFor="motivoLib">
                Justificación de la liberación técnica (RN-05)
              </label>
              <textarea
                id="motivoLib"
                rows={3}
                value={motivoLiberacion}
                onChange={(e) => setMotivoLiberacion(e.target.value)}
                required
              />
            </div>

            <div className="form-botones-fila">
              <button
                type="button"
                className="boton-cancelar"
                onClick={() => setReservaSeleccionada(null)}
                disabled={procesandoId !== null}
              >
                Cancelar
              </button>
              <button
                type="submit"
                className="boton-enviar"
                disabled={procesandoId !== null}
              >
                {procesandoId !== null
                  ? "Procesando..."
                  : "Confirmar y Firmar Liberación"}
              </button>
            </div>
          </form>
        )}

        <div className="kpi-grid">
          <div className="kpi-card">
            <span className="kpi-label">Reservas Activas</span>
            <strong className="kpi-value text-amber">{reservasActivas.length}</strong>
            <span className="kpi-desc">Piezas retenidas en depósito</span>
          </div>
          <div className="kpi-card">
            <span className="kpi-label">Liberadas</span>
            <strong className="kpi-value text-green">{reservasLiberadas.length}</strong>
            <span className="kpi-desc">Disponibles para consumo libre</span>
          </div>
        </div>

        {cargando ? (
          <p className="no-items-msg">Cargando reservas desde PostgreSQL...</p>
        ) : (
          <div className="pedidos-lista">
            {reservas.map((res) => (
              <div key={res.id} className="pedido-card">
                <div className="pedido-header">
                  <div>
                    <span className="pedido-id">{res.codigo}</span>
                    <span className="pedido-sku">{res.repuesto_codigo}</span>
                  </div>
                  <div>
                    <span
                      className={`badge-estado-pedido ${
                        res.estado === "Activa"
                          ? "badge-pendiente"
                          : res.estado === "Liberada"
                          ? "badge-aprobado"
                          : "badge-cotizacion"
                      }`}
                    >
                      {res.estado === "Activa"
                        ? "🔒 Retenida (Activa)"
                        : res.estado === "Liberada"
                        ? "✓ Liberada"
                        : "✓ Consumida (RN-10)"}
                    </span>
                  </div>
                </div>

                <h3 className="pedido-titulo">{res.repuesto_nombre}</h3>

                <div className="pedido-detalles-grid">
                  <div>
                    <span className="detalle-rotulo">Cantidad retenida:</span>
                    <span className="detalle-valor">
                      {res.cantidad} {res.unidad}
                    </span>
                  </div>
                  <div>
                    <span className="detalle-rotulo">Equipo de destino:</span>
                    <span className="detalle-valor">{res.maquina}</span>
                  </div>
                  <div>
                    <span className="detalle-rotulo">Solicitante:</span>
                    <span className="detalle-valor">{res.solicitante}</span>
                  </div>
                  <div>
                    <span className="detalle-rotulo">Fecha programada:</span>
                    <span className="detalle-valor">
                      {res.fecha_programada || "Sin fecha"}
                    </span>
                  </div>
                </div>

                <p className="pedido-justificacion">
                  <strong>Motivo de la reserva:</strong> {res.motivo}
                </p>

                {res.motivo_liberacion && (
                  <p className="reserva-nota-liberacion">
                    <strong>Autorización técnica:</strong> {res.motivo_liberacion}{" "}
                    ({res.autorizado_por} · {formatearFecha(res.fecha_liberacion)})
                  </p>
                )}

                <div className="pedido-acciones">
                  {res.estado === "Activa" ? (
                    <>
                      <button
                        type="button"
                        className="btn-accion btn-aprobar"
                        disabled={procesandoId !== null}
                        onClick={() => handleAutorizar(res)}
                      >
                        Autorizar Liberación (RN-05)
                      </button>
                      <button
                        type="button"
                        className="btn-accion btn-cotizar"
                        disabled={procesandoId !== null}
                        onClick={() => void handleEjecutarPreventivo(res)}
                      >
                        Ejecutar Preventivo (RN-10)
                      </button>
                    </>
                  ) : (
                    <span className="estado-finalizado-label">
                      {res.estado === "Liberada"
                        ? "✓ Stock liberado y disponible para retiro"
                        : `✓ Ejecutada por ${res.ejecutado_por ?? "Mantenimiento"}`}
                    </span>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
