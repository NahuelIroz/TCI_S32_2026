import { apiGet } from "./api";
import type { Repuesto } from "../data/repuestos";
import type { MaquinaAPI } from "./maquinasService";

export interface ScannerResultadoAPI {
  codigo: string;
  encontrado: boolean;
  tipo: "REPUESTO" | "MAQUINA" | "DESCONOCIDO";
  mensaje: string;
  repuesto: Repuesto | null;
  maquina: MaquinaAPI | null;
}

export async function resolverCodigoScanner(
  codigo: string
): Promise<ScannerResultadoAPI> {
  const parametro = encodeURIComponent(codigo.trim());
  return apiGet<ScannerResultadoAPI>(`/api/v1/scanner/${parametro}`);
}
