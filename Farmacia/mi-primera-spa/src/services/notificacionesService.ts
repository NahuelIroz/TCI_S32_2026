import { apiGet, apiPatch } from "./api";

export type TipoNotificacionCorreo =
  | "incidente"
  | "cambio_parte"
  | "solicitud_compra"
  | "informe_resolucion"
  | "alerta_umbral"
  | "liberacion_reserva";

export interface NotificacionAPI {
  id: number;
  codigo: string;
  tipo: TipoNotificacionCorreo;
  asunto: string;
  destinatarios: string[];
  cuerpo: string;
  leido: boolean;
  repuesto_id: number | null;
  incidencia_id: number | null;
  pedido_compra_id: number | null;
  reserva_id: number | null;
  fecha: string;
}

export async function obtenerNotificaciones(
  tipo?: TipoNotificacionCorreo,
  soloNoLeidas = false
): Promise<NotificacionAPI[]> {
  const params = new URLSearchParams();
  if (tipo) params.append("tipo", tipo);
  if (soloNoLeidas) params.append("solo_no_leidas", "true");
  const query = params.toString() ? `?${params.toString()}` : "";
  return apiGet<NotificacionAPI[]>(`/api/v1/notificaciones${query}`);
}

export async function marcarNotificacionComoLeida(
  id: number
): Promise<NotificacionAPI> {
  return apiPatch<NotificacionAPI>(`/api/v1/notificaciones/${id}/leer`);
}
