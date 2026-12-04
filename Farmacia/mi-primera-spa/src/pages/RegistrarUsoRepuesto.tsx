import { useEffect, useState } from "react";
import type { FormEvent } from "react";

import type { Repuesto } from "../data/repuestos";

import {
  obtenerRepuestos,
  obtenerMovimientosRepuesto,
  registrarConsumoStock,
  type MovimientoStockAPI,
} from "../services/repuestosService";

import { obtenerIncidencias, type IncidenciaAPI } from "../services/incidenciasService";
import { obtenerMaquinas, type MaquinaAPI } from "../services/maquinasService";
import { obtenerReservas, type ReservaAPI } from "../services/reservasService";

import "./styles.css";

interface RegistrarUsoRepuestoProps {
  onBack?: () => void;
  onGenerarPedidoCompra?: (repuesto: Repuesto) => void;
}

interface RegistroUso {
  id: number;
  maquina: string;
  incidenciaId: number | null;
  repuestoNombre: string;
  codigo: string;
  cantidad: number;
  unidad: string;
  motivo: string;
  fecha: string;
  ordenTrabajo: string;
}

function formatearFecha(fecha: string): string {
  const valor = new Date(fecha);

  if (Number.isNaN(valor.getTime())) {
    return fecha;
  }

  return valor.toLocaleString("es-AR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function RegistrarUsoRepuesto({
  onBack,
  onGenerarPedidoCompra,
}: RegistrarUsoRepuestoProps) {
  const [listaRepuestos, setListaRepuestos] = useState<Repuesto[]>([]);
  const [reservas, setReservas] = useState<ReservaAPI[]>([]);
  const [incidencias, setIncidencias] = useState<IncidenciaAPI[]>([]);
  const [maquinas, setMaquinas] = useState<MaquinaAPI[]>([]);
  const [incidenciaId, setIncidenciaId] = useState<number | null>(null);
  const [cargandoIncidencias, setCargandoIncidencias] = useState(true);
  const [repuestoId, setRepuestoId] = useState<number | null>(null);
  const [cantidad, setCantidad] = useState(1);
  const [motivo, setMotivo] = useState(
    "Cambio correctivo por vibración y desgaste"
  );
  const [ordenTrabajo, setOrdenTrabajo] = useState("OT-2026-089");

  const [mensajeExito, setMensajeExito] = useState("");
  const [error, setError] = useState("");
  const [mostrarBotonCompra, setMostrarBotonCompra] = useState(false);

  const [cargando, setCargando] = useState(true);
  const [guardando, setGuardando] = useState(false);
  const [cargandoHistorial, setCargandoHistorial] = useState(false);
  const [errorHistorial, setErrorHistorial] = useState("");

  const [historialUsos, setHistorialUsos] = useState<RegistroUso[]>([]);

  const repuestoActual = listaRepuestos.find(
    (r) => r.id === repuestoId
  );

  const incidenciasDisponibles = incidencias.filter(
    (inc) => inc.estado === "EN_REPARACION"
  );

  const incidenciaSeleccionada = incidenciasDisponibles.find(
    (inc) => inc.id === incidenciaId
  );

  const maquinaSeleccionada = maquinas.find(
    (m) => m.id === incidenciaSeleccionada?.maquina_id
  );

  const maquina = maquinaSeleccionada?.nombre ?? "";

  const reservasActivasRepuesto = reservas.filter(
    (res) =>
      res.repuesto_id === repuestoActual?.id &&
      res.estado === "Activa"
  );

  const cantidadReservada =
    repuestoActual?.reservado ??
    reservasActivasRepuesto.reduce((acc, r) => acc + r.cantidad, 0);

  const disponibleLibre =
    repuestoActual?.disponible_libre ??
    Math.max(0, (repuestoActual?.disponible ?? 0) - cantidadReservada);

  async function cargarRepuestos() {
    const [datos, reservasDB] = await Promise.all([
      obtenerRepuestos(),
      obtenerReservas("Activa"),
    ]);

    setListaRepuestos(datos);
    setReservas(reservasDB);

    setRepuestoId((actual) => {
      if (datos.some((r) => r.id === actual)) {
        return actual;
      }

      return datos[0]?.id ?? null;
    });

    return datos;
  }

  async function cargarHistorial(repuestosActuales: Repuesto[]) {
    setCargandoHistorial(true);
    setErrorHistorial("");

    try {
      const resultados = await Promise.all(
        repuestosActuales.map(async (repuesto) => {
          const movimientos = await obtenerMovimientosRepuesto(
            repuesto.id
          );

          return movimientos
            .filter((m) => m.tipo === "CONSUMO")
            .map((m: MovimientoStockAPI): RegistroUso => ({
              id: m.id,
              maquina: m.maquina ?? "No informada",
              incidenciaId: m.incidencia_id ?? null,
              repuestoNombre: repuesto.nombre,
              codigo: repuesto.codigo,
              cantidad: m.cantidad,
              unidad: repuesto.unidad,
              motivo: m.motivo,
              fecha: m.fecha,
              ordenTrabajo: m.orden_trabajo ?? "",
            }));
        })
      );

      const historial = resultados
        .flat()
        .sort(
          (a, b) =>
            new Date(b.fecha).getTime() -
              new Date(a.fecha).getTime() ||
            b.id - a.id
        );

      setHistorialUsos(historial);
    } catch (err) {
      setErrorHistorial(
        err instanceof Error
          ? err.message
          : "No se pudo consultar el historial de consumos."
      );
    } finally {
      setCargandoHistorial(false);
    }
  }

  useEffect(() => {
    let activo = true;

    async function iniciar() {
      try {
        setCargando(true);

        const [datos, reservasDB] = await Promise.all([
          obtenerRepuestos(),
          obtenerReservas("Activa"),
        ]);

        if (!activo) return;

        setListaRepuestos(datos);
        setReservas(reservasDB);
        setRepuestoId(datos[0]?.id ?? null);
      } catch (err) {
        if (!activo) return;

        setError(
          err instanceof Error
            ? err.message
            : "No se pudieron cargar los repuestos."
        );
      } finally {
        if (activo) {
          setCargando(false);
        }
      }
    }

    iniciar();

    return () => {
      activo = false;
    };
  }, []);

  useEffect(() => {
    if (cargando || listaRepuestos.length === 0) return;

    void cargarHistorial(listaRepuestos);

  }, [cargando]);

  useEffect(() => {
    let activo = true;

    async function cargarIncidencias() {
      try {
        setCargandoIncidencias(true);
        const [datosIncidencias, datosMaquinas] = await Promise.all([
          obtenerIncidencias(),
          obtenerMaquinas(),
        ]);
        if (!activo) return;
        setIncidencias(datosIncidencias);
        setMaquinas(datosMaquinas);
      } catch (err) {
        if (!activo) return;
        setError(err instanceof Error ? err.message : "No se pudieron cargar las incidencias.");
      } finally {
        if (activo) setCargandoIncidencias(false);
      }
    }

    void cargarIncidencias();
    return () => { activo = false; };
  }, []);

  async function handleSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();

    if (guardando) return;

    setError("");
    setMensajeExito("");
    setMostrarBotonCompra(false);

    if (!incidenciaSeleccionada || !maquinaSeleccionada) {
      setError("Seleccioná una incidencia válida en reparación.");
      return;
    }

    if (!repuestoActual) {
      setError("Seleccioná un repuesto válido.");
      return;
    }

    if (!Number.isInteger(cantidad) || cantidad < 1) {
      setError(
        "RN-01: La cantidad debe ser un número entero mayor o igual a 1."
      );
      return;
    }

    if (!ordenTrabajo.trim() || !motivo.trim()) {
      setError(
        "Completá la máquina, la orden de trabajo y el motivo."
      );
      return;
    }

    if (cantidad > disponibleLibre) {
      setError(
        `Stock disponible libre insuficiente (RN-01/RN-05). ` +
        `Físico: ${repuestoActual.disponible} · Reservado: ${cantidadReservada} · ` +
        `Libre: ${disponibleLibre} ${repuestoActual.unidad}. ` +
        `Solicitado: ${cantidad}.`
      );
      setMostrarBotonCompra(true);
      return;
    }

    setGuardando(true);

    try {
      const resultado = await registrarConsumoStock(
        repuestoActual.id,
        {
          incidencia_id: incidenciaSeleccionada.id,
          cantidad,
          maquina: maquinaSeleccionada.nombre,
          orden_trabajo: ordenTrabajo.trim(),
          motivo: motivo.trim(),
        }
      );

      const nuevoStock = resultado.stock_actual;
      const avisoUmbral = resultado.alerta_umbral_emitida
        ? " Se emitió automáticamente la alerta de umbral mínimo (RN-02)."
        : "";

      setMensajeExito(
        `✓ RN-01: Se descontaron ${cantidad} ` +
        `${repuestoActual.unidad} de ${repuestoActual.nombre} ` +
        `para ${maquina}. Stock físico restante: ` +
        `${nuevoStock} ${repuestoActual.unidad} ` +
        `(libre: ${resultado.stock_disponible_libre}). ` +
        `Movimiento #${resultado.movimiento.id}.${avisoUmbral}`
      );

      try {
        const repuestosActualizados = await cargarRepuestos();
        await cargarHistorial(repuestosActualizados);
      } catch (errorActualizacion) {
        console.warn(
          "Consumo guardado, pero falló la actualización de datos:",
          errorActualizacion
        );

        setListaRepuestos((anteriores) =>
          anteriores.map((r) =>
            r.id === repuestoActual.id
              ? {
                  ...r,
                  disponible: nuevoStock,
                  reservado: resultado.stock_reservado,
                  disponible_libre: resultado.stock_disponible_libre,
                  estado:
                    resultado.stock_disponible_libre === 0
                      ? "Agotado"
                      : resultado.stock_disponible_libre <= r.minimo
                      ? "Stock Bajo"
                      : "Disponible",
                }
              : r
          )
        );
      }

      setCantidad(1);
    } catch (err) {
      const mensaje =
        err instanceof Error
          ? err.message
          : "No se pudo registrar el consumo.";

      setError(
        `No se pudo confirmar el consumo: ${mensaje}. ` +
        "Verificá el stock antes de reintentar."
      );

      try {
        await cargarRepuestos();
      } catch {
      }
    } finally {
      setGuardando(false);
    }
  }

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
        <h1>Registrar repuestos en reparación</h1>
      </header>

      <form className="incidencia-form" onSubmit={handleSubmit}>
        <div className="subpantalla-encabezado">
          <p className="subpantalla-descripcion">
            Descontá del stock físico las partes utilizadas (≥ 1).
            Los consumos se registran en PostgreSQL y quedan
            disponibles en la trazabilidad del repuesto.
          </p>
        </div>

        {error && (
          <div className="alerta-error" role="alert">
            <p>⚠️ {error}</p>

            {mostrarBotonCompra &&
              onGenerarPedidoCompra &&
              repuestoActual && (
                <button
                  type="button"
                  className="btn-accion btn-cotizar mt-xs"
                  onClick={() =>
                    onGenerarPedidoCompra(repuestoActual)
                  }
                >
                  Reportar Faltante y Generar Pedido de Compra →
                </button>
              )}
          </div>
        )}

        {mensajeExito && (
          <div className="alerta-exito" role="status">
            <strong>{mensajeExito}</strong>
          </div>
        )}

        {cargando && (
          <p className="no-items-msg">Cargando repuestos...</p>
        )}

        <div className="campo">
          <label htmlFor="incidencia-consumo">Incidencia asociada</label>
          <select
            id="incidencia-consumo"
            className="input-formulario"
            value={incidenciaId ?? ""}
            onChange={(e) => {
              setIncidenciaId(e.target.value ? Number(e.target.value) : null);
              setError("");
              setMensajeExito("");
            }}
            disabled={cargandoIncidencias || guardando}
            required
          >
            <option value="">Seleccionar incidencia...</option>
            {incidenciasDisponibles.map((inc) => {
              const maquinaIncidencia = maquinas.find((m) => m.id === inc.maquina_id);
              return (
                <option key={inc.id} value={inc.id}>
                  {inc.codigo} - {maquinaIncidencia?.nombre ?? "Máquina desconocida"}
                </option>
              );
            })}
          </select>
          {!cargandoIncidencias && incidenciasDisponibles.length === 0 && (
            <small>No hay incidencias en reparación disponibles.</small>
          )}
        </div>

        <div className="campo">
          <label htmlFor="maquina-consumo">Máquina o equipo reparado</label>
          <input
            id="maquina-consumo"
            type="text"
            className="input-formulario"
            value={maquina}
            readOnly
          />
        </div>

        <div className="campo">
          <label htmlFor="repuesto-usado">
            Repuesto utilizado
          </label>

          <select
            id="repuesto-usado"
            className="input-formulario"
            value={repuestoId ?? ""}
            disabled={cargando || guardando}
            onChange={(e) => {
              setRepuestoId(Number(e.target.value));
              setError("");
              setMensajeExito("");
              setMostrarBotonCompra(false);
            }}
          >
            {listaRepuestos.length === 0 && (
              <option value="">
                No hay repuestos disponibles
              </option>
            )}

            {listaRepuestos.map((r) => (
              <option key={r.id} value={r.id}>
                {r.codigo} - {r.nombre}
                {" "}
                (Stock Físico: {r.disponible} {r.unidad})
              </option>
            ))}
          </select>
        </div>

        {repuestoActual && (
          <div className="repuesto-uso-resumen">
            <div>
              <span>Ubicación: </span>
              <strong>{repuestoActual.ubicacion}</strong>
            </div>

            <div>
              <span>Stock Físico: </span>
              <strong>
                {repuestoActual.disponible} {repuestoActual.unidad}
              </strong>
            </div>

            <div>
              <span>Reservado (RN-05): </span>
              <strong>
                {cantidadReservada} {repuestoActual.unidad}
                {reservasActivasRepuesto.length > 0
                  ? ` (${reservasActivasRepuesto.length} activas)`
                  : ""}
              </strong>
            </div>

            <div>
              <span>Disponible Libre: </span>
              <strong>
                {disponibleLibre} {repuestoActual.unidad}
              </strong>
            </div>

            <div>
              <span>Umbral Mínimo: </span>
              <strong>
                {repuestoActual.minimo} {repuestoActual.unidad}
              </strong>
            </div>
          </div>
        )}

        {repuestoActual && cantidadReservada > 0 && disponibleLibre === 0 && (
          <div className="tablero-bloque mt-sm">
            <p className="subpantalla-descripcion">
              Todo el stock físico de este repuesto está reservado para mantenimiento preventivo (RN-05).
              Solicitá al Encargado su liberación antes de consumirlo en otra incidencia.
            </p>
          </div>
        )}

        <div className="campo">
          <label htmlFor="cantidad-usada">
            Cantidad consumida
          </label>

          <input
            id="cantidad-usada"
            type="number"
            min={1}
            step={1}
            className="input-formulario"
            value={cantidad}
            onChange={(e) =>
              setCantidad(Number(e.target.value))
            }
            disabled={guardando || cargando}
            required
          />
        </div>

        <div className="campo">
          <label htmlFor="orden-trabajo">
            N° Orden de Trabajo / Reparación
          </label>

          <input
            id="orden-trabajo"
            type="text"
            className="input-formulario"
            value={ordenTrabajo}
            onChange={(e) =>
              setOrdenTrabajo(e.target.value)
            }
            disabled={guardando}
            maxLength={100}
            required
          />
        </div>

        <div className="campo">
          <label htmlFor="motivo-reparacion">
            Motivo o detalle de la reparación
          </label>

          <textarea
            id="motivo-reparacion"
            value={motivo}
            onChange={(e) => setMotivo(e.target.value)}
            placeholder="Describí brevemente la falla resuelta..."
            disabled={guardando}
            maxLength={300}
            required
          />
        </div>

        <button
          type="submit"
          className="boton-enviar"
          disabled={
            guardando ||
            cargando ||
            !repuestoActual ||
            !incidenciaSeleccionada ||
            !maquinaSeleccionada ||
            cargandoIncidencias ||
            disponibleLibre <= 0
          }
        >
          {guardando
            ? "Registrando consumo..."
            : "Descontar repuestos del stock físico"}
        </button>
      </form>

      <div className="historial-usos-seccion">
        <h3 className="historial-usos-titulo">
          Usos registrados recientemente
        </h3>

        {cargandoHistorial && (
          <p className="no-items-msg">
            Cargando historial...
          </p>
        )}

        {errorHistorial && (
          <p className="alerta-error" role="alert">
            {errorHistorial}
          </p>
        )}

        {!cargandoHistorial &&
          !errorHistorial &&
          historialUsos.length === 0 && (
            <p className="no-items-msg">
              Todavía no hay consumos registrados.
            </p>
          )}

        <div className="historial-usos-lista">
          {historialUsos.map((item) => (
            <div key={item.id} className="uso-card">
              <div className="uso-card-header">
                <strong>{item.maquina}</strong>
                <span>{formatearFecha(item.fecha)}</span>
              </div>

              <div className="uso-card-consumo">
                Consumo:{" "}
                <strong>
                  {item.cantidad} {item.unidad}
                </strong>{" "}
                de {item.repuestoNombre} ({item.codigo})
              </div>

              {item.incidenciaId !== null && (
                <small className="uso-card-motivo">Incidencia: INC-{String(item.incidenciaId).padStart(4, "0")}</small>
              )}

              {item.ordenTrabajo && (
                <small className="uso-card-motivo">
                  Orden: {item.ordenTrabajo}
                </small>
              )}

              <small className="uso-card-motivo">
                {item.motivo}
              </small>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

