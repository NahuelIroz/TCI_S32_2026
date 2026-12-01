import { useEffect, useState } from "react";
import {
  obtenerNecesidadesReposicion,
  type NecesidadesReposicionAPI,
} from "../services/repuestosService";
import "./styles.css";

interface NecesidadesReposicionProps {
  onBack?: () => void;
  onIrACompras?: () => void;
}

export default function NecesidadesReposicion({
  onBack,
  onIrACompras,
}: NecesidadesReposicionProps) {
  const [datos, setDatos] = useState<NecesidadesReposicionAPI | null>(null);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let activo = true;

    async function cargar() {
      try {
        setCargando(true);
        setError("");
        const respuesta = await obtenerNecesidadesReposicion();
        if (activo) {
          setDatos(respuesta);
        }
      } catch (err) {
        if (activo) {
          setError(
            err instanceof Error
              ? err.message
              : "No se pudieron consultar las necesidades de reposición."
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

  const criticos = datos?.criticos ?? [];
  const normales = datos?.normales ?? [];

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
        <h1>Necesidades de Reposición</h1>
      </header>

      <div className="gestion-compras-body">
        <div className="subpantalla-encabezado-con-accion">
          <div>
            <span className="badge-seccion verde">Vista derivada · Base de datos real</span>
            <p className="subpantalla-descripcion">
              Diagnóstico en tiempo real de cobertura de almacén (stock disponible libre = físico − reservado) y pedidos en trámite.
            </p>
          </div>
          {onIrACompras && (
            <button
              type="button"
              className="btn-nueva-incidencia"
              onClick={onIrACompras}
            >
              Ir a Gestión de Compras →
            </button>
          )}
        </div>

        {error && (
          <div className="alerta-error" role="alert">
            ⚠️ {error}
          </div>
        )}

        {cargando ? (
          <p className="no-items-msg">Calculando necesidades desde PostgreSQL...</p>
        ) : (
          <>
            <div className="kpi-grid">
              <div className="kpi-card">
                <span className="kpi-label">Repuestos Críticos</span>
                <strong className="kpi-value text-red">
                  {datos?.total_criticos ?? 0}
                </strong>
                <span className="kpi-desc">Disponible libre ≤ mínimo</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">Pedidos en Trámite</span>
                <strong className="kpi-value text-blue">
                  {datos?.pedidos_en_tramite ?? 0}
                </strong>
                <span className="kpi-desc">Pendientes, cotizando o aprobados</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">Nivel de Cobertura</span>
                <strong className="kpi-value text-amber">
                  {datos?.nivel_cobertura ?? 100}%
                </strong>
                <span className="kpi-desc">Catálogo con stock seguro</span>
              </div>
            </div>

            <h2 className="seccion-subtitulo">
              ⚠️ Repuestos que requieren reposición urgente
            </h2>

            <div className="pedidos-lista">
              {criticos.length === 0 ? (
                <p className="no-items-msg">
                  No hay repuestos en estado crítico actualmente.
                </p>
              ) : (
                criticos.map((rep) => (
                  <div key={rep.id} className="pedido-card border-alerta-critica">
                    <div className="pedido-header">
                      <div>
                        <span className="pedido-id">{rep.codigo}</span>
                        <span className="badge-prioridad badge-urgente">
                          {rep.disponible_libre === 0
                            ? "Sin disponible libre"
                            : "Stock Crítico"}
                        </span>
                      </div>
                      <div>
                        <span className="badge-estado-pedido badge-pendiente">
                          Déficit: -{rep.deficit} {rep.unidad}
                        </span>
                      </div>
                    </div>

                    <h3 className="pedido-titulo">{rep.nombre}</h3>

                    <div className="pedido-detalles-grid">
                      <div>
                        <span className="detalle-rotulo">Stock físico / reservado:</span>
                        <span className="detalle-valor">
                          {rep.disponible} / {rep.reservado} {rep.unidad}
                        </span>
                      </div>
                      <div>
                        <span className="detalle-rotulo">Disponible libre:</span>
                        <span className="detalle-valor text-red">
                          {rep.disponible_libre} {rep.unidad}
                        </span>
                      </div>
                      <div>
                        <span className="detalle-rotulo">Mínimo de seguridad:</span>
                        <span className="detalle-valor">
                          {rep.minimo} {rep.unidad}
                        </span>
                      </div>
                      <div>
                        <span className="detalle-rotulo">Compra sugerida:</span>
                        <span className="detalle-valor text-blue">
                          +{rep.reposicion_sugerida} {rep.unidad}
                        </span>
                      </div>
                    </div>

                    {rep.pedido_activo ? (
                      <div className="pedido-asociado-box">
                        <strong>Pedido en curso:</strong>{" "}
                        {rep.pedido_activo.codigo_pedido} (
                        {rep.pedido_activo.cantidad} {rep.pedido_activo.unidad}) ·
                        Estado: <em>{rep.pedido_activo.estado}</em>
                      </div>
                    ) : (
                      <div className="pedido-asociado-alerta">
                        ⚠️ No hay orden de compra activa para este faltante crítico.
                      </div>
                    )}
                  </div>
                ))
              )}
            </div>

            <h2 className="seccion-subtitulo mt-lg">
              ✓ Repuestos con inventario dentro de norma
            </h2>
            <div className="pedidos-lista">
              {normales.map((rep) => (
                <div key={rep.id} className="pedido-card">
                  <div className="pedido-header">
                    <div>
                      <span className="pedido-id">{rep.codigo}</span>
                    </div>
                    <div>
                      <span className="badge-estado-pedido badge-aprobado">
                        ✓ Libre: {rep.disponible_libre} {rep.unidad}
                      </span>
                    </div>
                  </div>
                  <h3 className="pedido-titulo">{rep.nombre}</h3>
                  <p className="pedido-justificacion">
                    <strong>Ubicación:</strong> {rep.ubicacion} ·{" "}
                    <strong>Físico:</strong> {rep.disponible} ·{" "}
                    <strong>Reservado:</strong> {rep.reservado} ·{" "}
                    <strong>Mínimo:</strong> {rep.minimo} {rep.unidad}
                  </p>
                </div>
              ))}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
