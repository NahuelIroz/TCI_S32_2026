export type EstadoStock =
  | "Disponible"
  | "Stock Bajo"
  | "Agotado";

export interface Repuesto {
  id: number;
  codigo: string;
  nombre: string;
  disponible: number;
  reservado?: number;
  disponible_libre?: number;
  minimo: number;
  unidad: string;
  estado: EstadoStock;
  ubicacion: string;
}
