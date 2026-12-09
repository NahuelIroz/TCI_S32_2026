import { apiGet, apiPatch, apiPost } from "./api";

export type EstadoReservaAPI = "Activa" | "Liberada" | "Consumida";

export interface ReservaAPI {
  id: number;
  codigo: string;
  repuesto_id: number;
  tarea_id?: number | null;
  repuesto_codigo: string;
  repuesto_nombre: string;
  unidad: string;
  cantidad: number;
  maquina: string;
  fecha_programada: string;
  motivo: string;
  solicitante: string;
  estado: EstadoReservaAPI;
  motivo_liberacion: string | null;
  autorizado_por: string | null;
  fecha_liberacion: string | null;
  ejecutado_por: string | null;
  fecha_ejecucion: string | null;
  fecha_creacion: string;
}

export interface ReservaCreateDTO {
  repuesto_id: number;
  tarea_id?: number | null;
  cantidad: number;
  maquina: string;
  fecha_programada: string;
  motivo: string;
}

export interface ReservaEjecutarResponse {
  reserva: ReservaAPI;
  movimiento_id: number;
  stock_anterior: number;
  stock_actual: number;
  stock_disponible_libre: number;
  alerta_umbral_emitida: boolean;
}

export async function obtenerReservas(
  estado?: EstadoReservaAPI,
  repuestoId?: number
): Promise<ReservaAPI[]> {
  const params = new URLSearchParams();
  if (estado) params.append("estado", estado);
  if (repuestoId) params.append("repuesto_id", String(repuestoId));
  const query = params.toString() ? `?${params.toString()}` : "";
  return apiGet<ReservaAPI[]>(`/api/v1/reservas${query}`);
}

export async function crearReserva(
  datos: ReservaCreateDTO
): Promise<ReservaAPI> {
  return apiPost<ReservaAPI, ReservaCreateDTO>("/api/v1/reservas", datos);
}

export async function liberarReserva(
  reservaId: number,
  motivo_liberacion: string
): Promise<ReservaAPI> {
  return apiPatch<ReservaAPI, { motivo_liberacion: string }>(
    `/api/v1/reservas/${reservaId}/liberar`,
    { motivo_liberacion }
  );
}

export async function ejecutarReservaPreventivo(
  reservaId: number,
  orden_trabajo = "",
  observaciones = ""
): Promise<ReservaEjecutarResponse> {
  return apiPost<
    ReservaEjecutarResponse,
    { orden_trabajo: string; observaciones: string }
  >(`/api/v1/reservas/${reservaId}/ejecutar`, { orden_trabajo, observaciones });
}
