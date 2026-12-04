import { apiGet, apiPatch, apiPost } from "./api";

import type {
  IngresoStockCreate,
  IngresoStockResponse,
} from "./repuestosService";

export type PrioridadPedido = "normal" | "urgente";

export type EstadoPedido =
  | "Pendiente de aprobación"
  | "En cotización"
  | "Aprobado"
  | "Rechazado"
  | "Recibido";

export interface PedidoCompraAPI {
  id: number;
  codigo_pedido: string;
  repuesto_id: number;
  codigo: string;
  repuesto_nombre: string;
  unidad: string;
  cantidad: number;
  prioridad: PrioridadPedido;
  justificacion: string;
  estado: EstadoPedido;
  fecha: string;
  solicitante: string;
  monto_estimado: number;
  proveedor: string;
  notificacion_leida: boolean;
}

export interface PedidoCompraCreate {
  repuesto_id: number;
  cantidad: number;
  prioridad: PrioridadPedido;
  justificacion: string;
  monto_estimado: number;
  proveedor: string;
}

export async function obtenerPedidosCompra(): Promise<PedidoCompraAPI[]> {
  return apiGet<PedidoCompraAPI[]>("/api/v1/pedidos-compra");
}

export async function obtenerPedidoCompraPorId(
  id: number
): Promise<PedidoCompraAPI> {
  return apiGet<PedidoCompraAPI>(`/api/v1/pedidos-compra/${id}`);
}

export async function crearPedidoCompra(
  datos: PedidoCompraCreate
): Promise<PedidoCompraAPI> {
  return apiPost<PedidoCompraAPI, PedidoCompraCreate>(
    "/api/v1/pedidos-compra",
    datos
  );
}

export async function actualizarEstadoPedido(
  pedidoId: number,
  estado: EstadoPedido
): Promise<PedidoCompraAPI> {
  return apiPatch<PedidoCompraAPI, { estado: EstadoPedido }>(
    `/api/v1/pedidos-compra/${pedidoId}/estado`,
    { estado }
  );
}

export interface CotizacionPedidoUpdate {
  proveedor: string;
  monto_estimado: number;
}

export async function actualizarCotizacionPedido(
  pedidoId: number,
  datos: CotizacionPedidoUpdate
): Promise<PedidoCompraAPI> {
  return apiPatch<PedidoCompraAPI, CotizacionPedidoUpdate>(
    `/api/v1/pedidos-compra/${pedidoId}/cotizacion`,
    datos
  );
}

export interface RecepcionCompraResponse extends IngresoStockResponse {
  pedido_compra_id: number;
  cantidad_solicitada: number;
  cantidad_recibida_acumulada: number;
  cantidad_pendiente: number;
  estado_pedido: EstadoPedido;
}

export async function registrarRecepcionCompra(
  pedidoId: number,
  datos: IngresoStockCreate
): Promise<RecepcionCompraResponse> {
  return apiPost<RecepcionCompraResponse, IngresoStockCreate>(
    `/api/v1/repuestos/pedidos-compra/${pedidoId}/recepciones`,
    datos
  );
}

export interface RecepcionCompraAPI {
  id: number;
  pedido_compra_id: number | null;
  repuesto_id: number;
  tipo: string;
  cantidad: number;
  motivo: string;
  fecha: string;
  remito: string | null;
  ubicacion: string | null;
  proveedor: string | null;
  tecnico_delegado: string | null;
  observaciones: string | null;
}

export async function obtenerRecepcionesCompra(
  pedidoId: number
): Promise<RecepcionCompraAPI[]> {
  return apiGet<RecepcionCompraAPI[]>(
    `/api/v1/repuestos/pedidos-compra/${pedidoId}/recepciones`
  );
}

export async function marcarNotificacionPedidoLeida(
  pedidoId: number,
  notificacion_leida = true
): Promise<PedidoCompraAPI> {
  return apiPatch<PedidoCompraAPI, { notificacion_leida: boolean }>(
    `/api/v1/pedidos-compra/${pedidoId}/notificacion-leida`,
    { notificacion_leida }
  );
}
