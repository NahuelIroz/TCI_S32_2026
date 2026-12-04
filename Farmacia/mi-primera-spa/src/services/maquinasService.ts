import { apiGet, apiPatch, apiPost } from "./api";

export interface MaquinaAPI {
  id: number;
  codigo: string;
  nombre: string;
  tipo: string;
  sector: string;
  estado: string;
}

export async function obtenerMaquinas(): Promise<MaquinaAPI[]> {
  return apiGet<MaquinaAPI[]>("/api/v1/maquinas");
}

export async function obtenerMaquinaPorId(id: number): Promise<MaquinaAPI> {
  return apiGet<MaquinaAPI>(`/api/v1/maquinas/${id}`);
}

export interface MaquinaGestion extends MaquinaAPI {
  activo: boolean;
  criticidad: string;
  oee: number;
  temperatura: string;
  presion: string;
  horas_operacion: number;
  ultima_revision: string;
  proximo_mantenimiento: string;
  responsable: string;
}

export type MaquinaGestionCreate = Omit<MaquinaGestion, "id" | "activo">;

export interface RepuestoBOMAPI {
  id: number;
  codigo: string;
  nombre: string;
  disponible: number;
  minimo_sugerido: number;
  unidad: string;
  ubicacion_sugerida: string;
}

export interface MaquinaAltaBOMAPI {
  maquina: MaquinaGestion;
  repuestos_generados: RepuestoBOMAPI[];
}

export async function listarMaquinasActivas(): Promise<MaquinaGestion[]> {
  return apiGet<MaquinaGestion[]>("/api/v1/maquinas");
}

export async function crearMaquinaConBOM(
  datos: MaquinaGestionCreate
): Promise<MaquinaAltaBOMAPI> {
  return apiPost<MaquinaAltaBOMAPI, MaquinaGestionCreate>(
    "/api/v1/maquinas/alta-bom",
    datos
  );
}

export async function listarMaquinasGestion(): Promise<MaquinaGestion[]> {
  return apiGet<MaquinaGestion[]>("/api/v1/maquinas?incluir_inactivas=true");
}

export async function crearMaquina(
  datos: MaquinaGestionCreate
): Promise<MaquinaGestion> {
  return apiPost<MaquinaGestion, MaquinaGestionCreate>("/api/v1/maquinas", datos);
}

export async function editarMaquina(
  id: number,
  datos: MaquinaGestionCreate
): Promise<MaquinaGestion> {
  return apiPatch<MaquinaGestion, MaquinaGestionCreate>(
    `/api/v1/maquinas/${id}`,
    datos
  );
}

export async function cambiarActivoMaquina(
  id: number,
  activo: boolean
): Promise<MaquinaGestion> {
  return apiPatch<MaquinaGestion, { activo: boolean }>(
    `/api/v1/maquinas/${id}/activo`,
    { activo }
  );
}
