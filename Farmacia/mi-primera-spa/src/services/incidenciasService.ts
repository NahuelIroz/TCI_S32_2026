import { API_URL, apiGet, apiPatch, apiPost, apiPostFormData } from "./api";

export type EstadoIncidenciaAPI =
  | "REPORTADA"
  | "EN_TRIAGE"
  | "EN_REPARACION"
  | "RESUELTA"
  | "CERRADA"
  | "RECHAZADA";

export interface IncidenciaAPI {
  id: number;
  codigo: string;
  maquina_id: number;
  usuario_reportante_id: number;
  descripcion: string;
  turno: "Mañana" | "Tarde" | "Noche";
  prioridad: "BAJA" | "MEDIA" | "ALTA" | "CRITICA";
  estado: EstadoIncidenciaAPI;
  fecha_reporte: string;
}

export async function obtenerIncidencias(): Promise<IncidenciaAPI[]> {
  return apiGet<IncidenciaAPI[]>("/api/v1/incidencias");
}

export interface IncidenciaDetalleAPI {
  id: number;
  codigo: string;
  maquina_id: number;
  codigo_maquina: string;
  maquina: string;
  usuario_reportante_id: number;
  tecnico: string;
  descripcion: string;
  turno: "Mañana" | "Tarde" | "Noche";
  prioridad: "BAJA" | "MEDIA" | "ALTA" | "CRITICA";
  estado: EstadoIncidenciaAPI;
  fecha_reporte: string;
  adjuntos: number;
}

export async function obtenerIncidenciasDetalladas(
  estado?: string,
  maquinaId?: number
): Promise<IncidenciaDetalleAPI[]> {
  const params = new URLSearchParams();
  if (estado) params.append("estado", estado);
  if (maquinaId) params.append("maquina_id", maquinaId.toString());
  const query = params.toString() ? `?${params.toString()}` : "";
  return apiGet<IncidenciaDetalleAPI[]>(`/api/v1/incidencias/detalles${query}`);
}

export interface CrearIncidenciaDTO {
  maquina_codigo: string;
  descripcion: string;
  turno: "Mañana" | "Tarde" | "Noche";
  prioridad: "BAJA" | "MEDIA" | "ALTA" | "CRITICA";
}

export async function crearIncidencia(
  datos: CrearIncidenciaDTO
): Promise<IncidenciaAPI> {
  return apiPost<IncidenciaAPI, CrearIncidenciaDTO>("/api/v1/incidencias", datos);
}

export async function obtenerIncidenciaPorId(
  id: number
): Promise<IncidenciaAPI> {
  return apiGet<IncidenciaAPI>(`/api/v1/incidencias/${id}`);
}

export async function cambiarEstadoIncidencia(
  id: number,
  nuevoEstado: EstadoIncidenciaAPI
): Promise<IncidenciaAPI> {
  return apiPatch<IncidenciaAPI, { estado: EstadoIncidenciaAPI }>(
    `/api/v1/incidencias/${id}/estado`,
    { estado: nuevoEstado }
  );
}

export interface FotoIncidenciaAPI {
  id: number;
  incidencia_id: number;
  nombre_archivo: string;
  fecha_subida: string;
  url: string;
}

export async function subirFotosIncidencia(
  incidenciaId: number,
  fotos: File[]
): Promise<FotoIncidenciaAPI[]> {
  const formData = new FormData();
  fotos.forEach((foto) => {
    formData.append("archivos", foto);
  });
  return apiPostFormData<FotoIncidenciaAPI[]>(
    `/api/v1/incidencias/${incidenciaId}/fotos`,
    formData
  );
}

export async function obtenerFotosIncidencia(
  incidenciaId: number
): Promise<FotoIncidenciaAPI[]> {
  return apiGet<FotoIncidenciaAPI[]>(
    `/api/v1/incidencias/${incidenciaId}/fotos`
  );
}

export function urlFotoIncidencia(ruta: string): string {
  if (ruta.startsWith("http://") || ruta.startsWith("https://")) {
    return ruta;
  }
  const rutaNormalizada = `/${ruta.replace(/^\//, "")}`;
  return API_URL ? `${API_URL}${rutaNormalizada}` : rutaNormalizada;
}
