export type EstadoIncidencia =
  | "Reportada"
  | "En triage"
  | "En reparación"
  | "Resuelta"
  | "Cerrada"
  | "Rechazada";

export interface Incidencia {
  id: number;
  codigo: string;
  maquina: string;
  codigoMaquina: string;
  descripcion: string;
  fecha: string;
  estado: EstadoIncidencia;
  turno: string;
  tecnico: string;
  adjuntos: number;
}
