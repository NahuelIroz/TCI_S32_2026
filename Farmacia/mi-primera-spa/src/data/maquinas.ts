export type EstadoMaquina = "Operativa" | "En Mantenimiento" | "Detenida" | "Alerta";
export type CriticidadMaquina = "Crítica" | "Media" | "Baja";

export interface MaquinaPlanta {
  id: number;
  codigo: string;
  nombre: string;
  sector: string;
  estado: EstadoMaquina;
  criticidad: CriticidadMaquina;
  oee: number;
  temperatura: string;
  presion: string;
  horasOperacion: number;
  ultimaRevision: string;
  proximoMantenimiento: string;
  responsable: string;
}
