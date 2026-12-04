import { useEffect, useRef, useState } from "react";
import type { ChangeEvent } from "react";
import { Html5Qrcode } from "html5-qrcode";
import {
  resolverCodigoScanner,
  type ScannerResultadoAPI,
} from "../services/scannerService";
import "./styles.css";

interface EscanearQRProps {
  onBack?: () => void;
}

const CODIGOS_EJEMPLO = [
  "SKU-6204-2R",
  "SKU-VLV-420",
  "MAQ-001",
  "SKU-INEXISTENTE",
];

export default function EscanearQR({ onBack }: EscanearQRProps) {
  const scannerRef = useRef<Html5Qrcode | null>(null);
  const [escaneando, setEscaneando] = useState(false);
  const [resultado, setResultado] = useState("");
  const [error, setError] = useState("");
  const [consulta, setConsulta] = useState<ScannerResultadoAPI | null>(null);
  const [cargandoConsulta, setCargandoConsulta] = useState(false);

  const esContextoSeguro =
    typeof window === "undefined" ? true : window.isSecureContext;

  useEffect(() => {
    if (!escaneando) return;

    let cancelado = false;
    let scanner: Html5Qrcode | null = null;
    let iniciando = false;

    async function iniciarEscaner() {
      if (!esContextoSeguro || !navigator.mediaDevices?.getUserMedia) {
        setError(
          "La cámara en vivo requiere contexto seguro (HTTPS o localhost). Usá 'Escanear desde foto' en móvil HTTP o iniciá la app con HTTPS."
        );
        setEscaneando(false);
        return;
      }

      try {
        scanner = new Html5Qrcode("lector-qr");
        scannerRef.current = scanner;
        iniciando = true;

        await scanner.start(
          { facingMode: "environment" },
          {
            fps: 10,
            qrbox: { width: 250, height: 250 },
            aspectRatio: 1,
          },
          async (textoLeido) => {
            if (cancelado) return;

            try {
              if (scanner?.isScanning) {
                await scanner.stop();
              }
            } catch (e) {
              console.error("Error al detener el escáner:", e);
            }

            setResultado(textoLeido);
            setError("");
            setEscaneando(false);
          },
          () => {}
        );

        iniciando = false;

        if (cancelado && scanner.isScanning) {
          await scanner.stop();
        }
      } catch (e) {
        console.error("Error al iniciar el escáner:", e);
        iniciando = false;
        if (!cancelado) {
          setError(
            "No se pudo acceder a la cámara. Revisá los permisos del navegador, usá 'Escanear desde foto' o probá con los códigos de ejemplo."
          );
          setEscaneando(false);
        }
      }
    }

    void iniciarEscaner();

    return () => {
      cancelado = true;

      const detener = async () => {
        if (!scanner) return;

        try {
          if (scanner.isScanning) {
            await scanner.stop();
          } else if (!iniciando) {
            scanner.clear();
          }
        } catch (e) {
          console.error("Error al limpiar el escáner:", e);
        }

        if (scannerRef.current === scanner) {
          scannerRef.current = null;
        }
      };

      void detener();
    };
  }, [escaneando, esContextoSeguro]);

  function limpiarResultado() {
    setResultado("");
    setError("");
    setConsulta(null);
  }

  async function manejarFotoQR(e: ChangeEvent<HTMLInputElement>) {
    const archivo = e.target.files?.[0];
    e.target.value = "";
    if (!archivo) return;

    limpiarResultado();
    setEscaneando(false);

    try {
      const lectorArchivo = new Html5Qrcode("lector-qr-archivo");
      const textoLeido = await lectorArchivo.scanFile(archivo, false);
      lectorArchivo.clear();
      setResultado(textoLeido);
    } catch {
      setError(
        "No se pudo detectar un código QR legible en la imagen seleccionada."
      );
    }
  }

  useEffect(() => {
    if (!resultado) {
      setConsulta(null);
      return;
    }

    let activo = true;

    async function buscarEnBackend() {
      try {
        setCargandoConsulta(true);
        const respuesta = await resolverCodigoScanner(resultado);
        if (!activo) return;
        setConsulta(respuesta);
      } catch (err) {
        if (!activo) return;
        setConsulta(null);
        setError(
          err instanceof Error
            ? err.message
            : "No se pudo consultar el código en el servidor."
        );
      } finally {
        if (activo) {
          setCargandoConsulta(false);
        }
      }
    }

    void buscarEnBackend();

    return () => {
      activo = false;
    };
  }, [resultado]);

  const repuestoEncontrado = consulta?.repuesto ?? null;
  const maquinaEncontrada = consulta?.maquina ?? null;

  return (
    <div className="pagina-qr-wrapper">
      <header className="qr-topbar">
        {onBack && (
          <button
            type="button"
            className="qr-boton-volver"
            onClick={onBack}
            aria-label="Volver al panel"
          >
            ← Volver
          </button>
        )}
        <span className="qr-topbar-titulo">Mantenimiento · Lector QR</span>
      </header>

      <main className="pagina-qr">
        <section className="qr-encabezado">
          <h1>Escanear código QR</h1>
          <p>
            Escaneá el código de un repuesto o máquina para identificarlo en el
            sistema y conocer su disponibilidad real.
          </p>
        </section>

        <section className="qr-tarjeta">
          <h2>Ubicá el código QR dentro del recuadro de la cámara.</h2>

          {!esContextoSeguro && (
            <div className="qr-error" role="status">
              <span className="qr-error-icon">🔒</span>
              <p>
                Estás accediendo por HTTP en red local. Para usar la cámara en
                vivo desde un teléfono necesitás HTTPS (<code>VITE_HTTPS=true</code>),
                o podés usar el botón <strong>Escanear desde foto</strong>.
              </p>
            </div>
          )}

          <div id="lector-qr-archivo" style={{ display: "none" }} />

          <div className={`qr-visor ${escaneando ? "activo" : ""}`}>
            {escaneando ? (
              <>
                <div id="lector-qr" />
                <div className="qr-laser" />
                <span className="qr-corner qr-corner-tl" />
                <span className="qr-corner qr-corner-tr" />
                <span className="qr-corner qr-corner-bl" />
                <span className="qr-corner qr-corner-br" />
              </>
            ) : (
              <div className="qr-placeholder">
                <span className="qr-placeholder-icon">▦</span>
                <p>La cámara aparecerá acá</p>
                <small>
                  Presioná "Activar cámara" o "Escanear desde foto" para comenzar
                </small>
              </div>
            )}
          </div>

          <div className="qr-controles">
            {!escaneando && (
              <>
                <button
                  type="button"
                  className="qr-boton qr-boton-principal"
                  onClick={() => {
                    limpiarResultado();
                    setEscaneando(true);
                  }}
                >
                  Activar cámara
                </button>

                <label
                  className="qr-boton qr-boton-secundario"
                  style={{ cursor: "pointer", display: "inline-flex", alignItems: "center", justifyContent: "center" }}
                >
                  Escanear desde foto
                  <input
                    type="file"
                    accept="image/*"
                    capture="environment"
                    onChange={(e) => void manejarFotoQR(e)}
                    hidden
                  />
                </label>
              </>
            )}

            {escaneando && (
              <button
                type="button"
                className="qr-boton qr-boton-secundario"
                onClick={() => setEscaneando(false)}
              >
                ✕ Cancelar escaneo
              </button>
            )}
          </div>

          {error && (
            <div className="qr-error" role="alert">
              <span className="qr-error-icon">⚠️</span>
              <p>{error}</p>
            </div>
          )}

          {!escaneando && !resultado && (
            <div className="qr-simulador">
              <span className="qr-simulador-titulo">
                ¿Sin cámara web disponible? Probá un código de ejemplo:
              </span>
              <div className="qr-simulador-chips">
                {CODIGOS_EJEMPLO.map((cod) => (
                  <button
                    key={cod}
                    type="button"
                    className="qr-chip"
                    onClick={() => {
                      setError("");
                      setResultado(cod);
                    }}
                  >
                    {cod}
                  </button>
                ))}
              </div>
            </div>
          )}

          {resultado && (
            <div className="qr-resultado" aria-live="polite">
              <div className="qr-resultado-header">
                <span className="qr-check-icon">✓</span>
                <h3>¡Código detectado con éxito!</h3>
              </div>

              {cargandoConsulta ? (
                <div
                  className="qr-raw-card"
                  style={{ textAlign: "center", padding: "1.5rem" }}
                >
                  <p className="qr-raw-titulo">
                    Consultando base de datos en tiempo real...
                  </p>
                  <code className="qr-codigo-texto">{resultado}</code>
                </div>
              ) : repuestoEncontrado ? (
                <div className="qr-repuesto-card">
                  <div className="qr-repuesto-top">
                    <span
                      className={`qr-estado-badge ${repuestoEncontrado.estado
                        .toLowerCase()
                        .replace(/\s+/g, "-")}`}
                    >
                      {repuestoEncontrado.estado}
                    </span>
                    <span className="qr-repuesto-sku">
                      {repuestoEncontrado.codigo}
                    </span>
                  </div>

                  <h4 className="qr-repuesto-nombre">
                    {repuestoEncontrado.nombre}
                  </h4>

                  <div className="qr-repuesto-grid">
                    <div className="qr-repuesto-item">
                      <span className="qr-item-label">Stock físico</span>
                      <strong className="qr-item-valor valor-stock">
                        {repuestoEncontrado.disponible}{" "}
                        {repuestoEncontrado.unidad}
                      </strong>
                    </div>
                    <div className="qr-repuesto-item">
                      <span className="qr-item-label">Disponible libre</span>
                      <strong className="qr-item-valor">
                        {repuestoEncontrado.disponible_libre ??
                          repuestoEncontrado.disponible}{" "}
                        {repuestoEncontrado.unidad}
                        {(repuestoEncontrado.reservado ?? 0) > 0
                          ? ` (${repuestoEncontrado.reservado} res.)`
                          : ""}
                      </strong>
                    </div>
                    <div className="qr-repuesto-item">
                      <span className="qr-item-label">Stock mínimo</span>
                      <strong className="qr-item-valor">
                        {repuestoEncontrado.minimo} {repuestoEncontrado.unidad}
                      </strong>
                    </div>
                    <div className="qr-repuesto-item">
                      <span className="qr-item-label">Ubicación</span>
                      <strong className="qr-item-valor">
                        {repuestoEncontrado.ubicacion}
                      </strong>
                    </div>
                  </div>
                </div>
              ) : maquinaEncontrada ? (
                <div className="qr-repuesto-card">
                  <div className="qr-repuesto-top">
                    <span className="qr-estado-badge disponible">
                      {maquinaEncontrada.estado}
                    </span>
                    <span className="qr-repuesto-sku">
                      {maquinaEncontrada.codigo}
                    </span>
                  </div>

                  <h4 className="qr-repuesto-nombre">
                    {maquinaEncontrada.nombre}
                  </h4>

                  <div className="qr-repuesto-grid">
                    <div className="qr-repuesto-item">
                      <span className="qr-item-label">Tipo</span>
                      <strong className="qr-item-valor">
                        {maquinaEncontrada.tipo}
                      </strong>
                    </div>
                    <div className="qr-repuesto-item">
                      <span className="qr-item-label">Sector</span>
                      <strong className="qr-item-valor">
                        {maquinaEncontrada.sector}
                      </strong>
                    </div>
                  </div>
                </div>
              ) : (
                <div className="qr-raw-card">
                  <p className="qr-raw-titulo">Contenido del QR:</p>
                  <code className="qr-codigo-texto">{resultado}</code>
                  <p className="qr-raw-nota">
                    {consulta?.mensaje ||
                      "No se encontró un repuesto o máquina en la base de datos con este código."}
                  </p>
                </div>
              )}

              <button
                type="button"
                className="qr-boton qr-boton-principal qr-boton-nuevo"
                onClick={limpiarResultado}
              >
                Escanear otro código
              </button>
            </div>
          )}
        </section>

        <p className="qr-pie">
          Sistema de gestión de farmacia · Lectura de códigos QR
        </p>
      </main>
    </div>
  );
}
