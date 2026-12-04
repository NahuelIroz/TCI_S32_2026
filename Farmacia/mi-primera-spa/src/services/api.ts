export const API_URL = (import.meta.env.VITE_API_URL ?? "").replace(/\/$/, "");

export function obtenerHeadersAuth(incluirJson = true): HeadersInit {
  const token = localStorage.getItem("token");
  const headers: Record<string, string> = {};
  if (incluirJson) {
    headers["Content-Type"] = "application/json";
  }
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  return headers;
}

async function manejarRespuesta<T>(
  response: Response,
  endpoint: string
): Promise<T> {
  if (!response.ok) {
    if (response.status === 401 && endpoint !== "/api/v1/auth/login") {
      localStorage.removeItem("token");
    }
    const error = await response.json().catch(() => null);
    throw new Error(
      error?.detail && typeof error.detail === "string"
        ? error.detail
        : `Error HTTP ${response.status}: ${response.statusText}`
    );
  }

  return response.json() as Promise<T>;
}

export async function apiGet<T>(endpoint: string): Promise<T> {
  const response = await fetch(`${API_URL}${endpoint}`, {
    headers: obtenerHeadersAuth(true),
  });
  return manejarRespuesta<T>(response, endpoint);
}

export async function apiPost<TRespuesta, TDatos>(
  endpoint: string,
  datos: TDatos
): Promise<TRespuesta> {
  const response = await fetch(`${API_URL}${endpoint}`, {
    method: "POST",
    headers: obtenerHeadersAuth(true),
    body: JSON.stringify(datos),
  });
  return manejarRespuesta<TRespuesta>(response, endpoint);
}

export async function apiPatch<TRespuesta, TDatos = unknown>(
  endpoint: string,
  datos?: TDatos
): Promise<TRespuesta> {
  const response = await fetch(`${API_URL}${endpoint}`, {
    method: "PATCH",
    headers: obtenerHeadersAuth(datos !== undefined),
    ...(datos !== undefined ? { body: JSON.stringify(datos) } : {}),
  });
  return manejarRespuesta<TRespuesta>(response, endpoint);
}

export async function apiPostFormData<TRespuesta>(
  endpoint: string,
  formData: FormData
): Promise<TRespuesta> {
  const response = await fetch(`${API_URL}${endpoint}`, {
    method: "POST",
    headers: obtenerHeadersAuth(false),
    body: formData,
  });
  return manejarRespuesta<TRespuesta>(response, endpoint);
}
