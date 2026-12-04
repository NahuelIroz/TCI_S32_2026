import { apiGet, apiPatch, apiPost } from "./api";
import type { Repuesto } from "../data/repuestos";

export async function obtenerRepuestos(): Promise<Repuesto[]> {
  return apiGet<Repuesto[]>("/api/v1/repuestos");
}

export async function obtenerRepuestoPorId(id: number): Promise<Repuesto> {
  return apiGet<Repuesto>(`/api/v1/repuestos/${id}`);
}

export async function buscarRepuestos(texto: string): Promise<Repuesto[]> {
  const parametro = encodeURIComponent(texto);
  return apiGet<Repuesto[]>(`/api/v1/repuestos?buscar=${parametro}`);
}

export async function obtenerRepuestoPorCodigo(
  codigo: string
): Promise<Repuesto> {
  const parametro = encodeURIComponent(codigo.trim());
  return apiGet<Repuesto>(`/api/v1/repuestos/codigo/${parametro}`);
}

export interface PedidoActivoResumenAPI {
  id: number;
  codigo_pedido: string;
  cantidad: number;
  unidad: string;
  estado: string;
  prioridad: string;
}

export interface NecesidadReposicionItemAPI {
  id: number;
  codigo: string;
  nombre: string;
  disponible: number;
  reservado: number;
  disponible_libre: number;
  minimo: number;
  deficit: number;
  reposicion_sugerida: number;
  unidad: string;
  ubicacion: string;
  estado: string;
  critico: boolean;
  pedido_activo: PedidoActivoResumenAPI | null;
}

export interface NecesidadesReposicionAPI {
  total_repuestos: number;
  total_criticos: number;
  pedidos_en_tramite: number;
  nivel_cobertura: number;
  criticos: NecesidadReposicionItemAPI[];
  normales: NecesidadReposicionItemAPI[];
}

export async function obtenerNecesidadesReposicion(): Promise<NecesidadesReposicionAPI> {
  return apiGet<NecesidadesReposicionAPI>("/api/v1/repuestos/necesidades");
}

export interface IngresoStockCreate {
  cantidad: number;
  remito: string;
  ubicacion: string;
  proveedor: string;
  tecnico_delegado: string;
  observaciones: string;
}

export interface MovimientoStockAPI {
  id: number;
  repuesto_id: number;
  tipo: "INGRESO" | "CONSUMO" | "AJUSTE";
  cantidad: number;
  motivo: string;
  fecha: string;
  remito: string | null;
  ubicacion: string | null;
  proveedor: string | null;
  tecnico_delegado: string | null;
  observaciones: string | null;
  incidencia_id?: number | null;
  maquina?: string | null;
  orden_trabajo?: string | null;
  tecnico?: string | null;
}

export interface IngresoStockResponse {
  movimiento: MovimientoStockAPI;
  stock_anterior: number;
  stock_actual: number;
}

export async function registrarIngresoStock(
  repuestoId: number,
  datos: IngresoStockCreate
): Promise<IngresoStockResponse> {
  return apiPost<IngresoStockResponse, IngresoStockCreate>(
    `/api/v1/repuestos/${repuestoId}/ingresos`,
    datos
  );
}

export async function obtenerMovimientosRepuesto(
  repuestoId: number
): Promise<MovimientoStockAPI[]> {
  return apiGet<MovimientoStockAPI[]>(
    `/api/v1/repuestos/${repuestoId}/movimientos`
  );
}

export interface ConsumoStockCreate {
  cantidad: number;
  maquina: string;
  incidencia_id: number;
  orden_trabajo: string;
  motivo: string;
}

export interface ConsumoStockResponse {
  movimiento: MovimientoStockAPI;
  stock_anterior: number;
  stock_actual: number;
  stock_reservado: number;
  stock_disponible_libre: number;
  alerta_umbral_emitida: boolean;
  notificacion_umbral_id: number | null;
}

export async function registrarConsumoStock(
  repuestoId: number,
  datos: ConsumoStockCreate
): Promise<ConsumoStockResponse> {
  return apiPost<ConsumoStockResponse, ConsumoStockCreate>(
    `/api/v1/repuestos/${repuestoId}/consumos`,
    datos
  );
}

export interface RepuestoGestion {
  id: number;
  codigo: string;
  nombre: string;
  disponible: number;
  reservado: number;
  disponible_libre: number;
  minimo: number;
  unidad: string;
  ubicacion: string;
  estado: string;
  activo: boolean;
}

export interface RepuestoGestionCreate {
  codigo: string;
  nombre: string;
  minimo: number;
  unidad: string;
  ubicacion: string;
}

export type RepuestoGestionUpdate = Partial<RepuestoGestionCreate>;

export function listarRepuestosGestion(): Promise<RepuestoGestion[]> {
  return apiGet<RepuestoGestion[]>("/api/v1/repuestos?incluir_inactivos=true");
}

export function crearRepuesto(
  datos: RepuestoGestionCreate
): Promise<RepuestoGestion> {
  return apiPost<RepuestoGestion, RepuestoGestionCreate>(
    "/api/v1/repuestos",
    datos
  );
}

export function editarRepuesto(
  id: number,
  datos: RepuestoGestionUpdate
): Promise<RepuestoGestion> {
  return apiPatch<RepuestoGestion, RepuestoGestionUpdate>(
    `/api/v1/repuestos/${id}`,
    datos
  );
}

export function cambiarActivoRepuesto(
  id: number,
  activo: boolean
): Promise<RepuestoGestion> {
  return apiPatch<RepuestoGestion>(
    `/api/v1/repuestos/${id}/${activo ? "reactivar" : "desactivar"}`
  );
}
