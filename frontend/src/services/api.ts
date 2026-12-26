import type {
  Check, CheckInput, Dashboard, Device, DeviceInput, Finding, Incident, Metrics, Result, Role, Topology,
} from "../types";

const BASE = (import.meta.env.VITE_API_URL ?? "").replace(/\/$/, "");
const KEY = "faultlens-token";
let memoryToken = "";

export const token = {
  get(): string {
    try { return sessionStorage.getItem(KEY) ?? memoryToken; } catch { return memoryToken; }
  },
  set(value: string) {
    memoryToken = value;
    try { value ? sessionStorage.setItem(KEY, value) : sessionStorage.removeItem(KEY); } catch { /* memory only */ }
  },
};

export class ApiError extends Error {
  constructor(message: string, public status: number) { super(message); }
}

async function request<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(BASE + path, {
      method,
      headers: {
        Authorization: `Bearer ${token.get()}`,
        ...(body ? { "Content-Type": "application/json" } : {}),
      },
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError("Cannot reach the FaultLens API. Is the backend running on port 8000?", 0);
  }
  if (!response.ok) {
    const data = await response.json().catch(() => null);
    if (response.status === 401 && path !== "/api/session") window.dispatchEvent(new Event("faultlens:logout"));
    const fallback = response.status >= 500
      ? "The API is unavailable or returned an error. Check the backend terminal."
      : `Request failed (${response.status})`;
    throw new ApiError(typeof data?.detail === "string" ? data.detail : fallback, response.status);
  }
  return (response.status === 204 ? undefined : await response.json()) as T;
}

const query = (params: Record<string, string | number | boolean | undefined>) => {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => v !== undefined && v !== "" && search.set(k, String(v)));
  const text = search.toString();
  return text ? `?${text}` : "";
};

export const api = {
  session: () => request<{ role: Role }>("/api/session"),
  dashboard: (hours: number) => request<Dashboard>(`/api/dashboard${query({ hours })}`),
  devices: (filters: { search?: string; device_type?: string; is_active?: string } = {}) =>
    request<Device[]>(`/api/devices${query(filters)}`),
  device: (id: number) => request<Device>(`/api/devices/${id}`),
  createDevice: (data: DeviceInput) => request<Device>("/api/devices", "POST", data),
  updateDevice: (id: number, data: Partial<DeviceInput>) => request<Device>(`/api/devices/${id}`, "PATCH", data),
  deleteDevice: (id: number) => request<void>(`/api/devices/${id}`, "DELETE"),
  addCheck: (deviceId: number, data: CheckInput) => request<Check>(`/api/devices/${deviceId}/checks`, "POST", data),
  saveCheck: (id: number, data: CheckInput) => request<Check>(`/api/checks/${id}`, "PUT", data),
  deleteCheck: (id: number) => request<void>(`/api/checks/${id}`, "DELETE"),
  runAll: () => request<Result[]>("/api/monitoring/run", "POST"),
  runDevice: (id: number) => request<Result[]>(`/api/devices/${id}/run`, "POST"),
  results: (params: { device_id?: number; check_type?: string; status?: string; hours?: number; limit?: number }) =>
    request<Result[]>(`/api/results${query(params)}`),
  metrics: (params: { device_id?: number; hours?: number }) => request<Metrics>(`/api/metrics${query(params)}`),
  incidents: (params: { status?: string; device_id?: number } = {}) =>
    request<Incident[]>(`/api/incidents${query(params)}`),
  incident: (id: number) => request<{ incident: Incident; events: Result[] }>(`/api/incidents/${id}`),
  findings: (status?: string) => request<Finding[]>(`/api/diagnostics${query({ status })}`),
  diagnose: () => request<Finding[]>("/api/diagnostics/run", "POST"),
  topology: () => request<Topology>("/api/topology"),
  addDependency: (device_id: number, depends_on_id: number) =>
    request("/api/dependencies", "POST", { device_id, depends_on_id }),
  removeDependency: (device_id: number, depends_on_id: number) =>
    request<void>(`/api/dependencies/${device_id}/${depends_on_id}`, "DELETE"),
};
