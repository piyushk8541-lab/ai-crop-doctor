/**
 * Relative-URL typed API client.
 * Browser requests ALWAYS target `/api/v1/...` (proxied by Next.js to FastAPI),
 * ensuring seamless behavior across local dev, Docker, and cloud preview hosts.
 */

import type {
  AdminOverview,
  AdvisoryRecord,
  AlertItem,
  AuthResponse,
  DashboardSummary,
  DetectionRecord,
  DistrictWeather,
  FieldPlot,
  HealthStatus,
  KnowledgeDocument,
  MonitorFieldResult,
  SampleImageItem,
  UserProfile,
} from "./types";

export const API_BASE = "/api/v1";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null
): Promise<T> {
  const headers = new Headers(options.headers || {});
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!(options.body instanceof FormData) && options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    cache: "no-store",
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const payload = await res.json();
      if (payload?.detail) {
        message = typeof payload.detail === "string" ? payload.detail : JSON.stringify(payload.detail);
      }
    } catch {
      // keep status text fallback
    }
    throw new ApiError(message, res.status);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getHealth: () => request<HealthStatus>("/health"),

  getSamples: () => request<{ items: SampleImageItem[] }>("/samples"),

  getDashboardSummary: (district: string) =>
    request<DashboardSummary>(`/dashboard/summary?district=${encodeURIComponent(district)}`),

  getWeather: (district: string) =>
    request<DistrictWeather>(`/weather/${encodeURIComponent(district)}`),

  detectDisease: (form: FormData, token?: string | null) =>
    request<DetectionRecord>("/detect-disease", { method: "POST", body: form }, token),

  monitorField: (form: FormData, token?: string | null) =>
    request<MonitorFieldResult>("/monitor-field", { method: "POST", body: form }, token),

  getDetectionHistory: (params?: {
    crop?: string;
    severity?: string;
    verification_status?: string;
    district?: string;
    search?: string;
    limit?: number;
    offset?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params?.crop && params.crop !== "all") qs.set("crop", params.crop);
    if (params?.severity && params.severity !== "all") qs.set("severity", params.severity);
    if (params?.verification_status && params.verification_status !== "all") {
      qs.set("verification_status", params.verification_status);
    }
    if (params?.district && params.district !== "all") qs.set("district", params.district);
    if (params?.search) qs.set("search", params.search);
    if (params?.limit) qs.set("limit", String(params.limit));
    if (params?.offset) qs.set("offset", String(params.offset));
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<{ total: number; limit: number; offset: number; items: DetectionRecord[] }>(
      `/detection-history${suffix}`
    );
  },

  getDetectionById: (id: number | string) =>
    request<DetectionRecord>(`/detection-history/${id}`),

  deleteDetection: (id: number, token?: string | null) =>
    request<{ deleted: boolean; id: number }>(`/detection-history/${id}`, { method: "DELETE" }, token),

  verifyDetection: (
    id: number,
    payload: {
      verification_status: string;
      verification_notes?: string;
      override_disease_name?: string;
      override_disease_name_hi?: string;
      override_severity?: string;
    },
    token: string
  ) =>
    request<DetectionRecord>(
      `/detection-history/${id}/verify`,
      { method: "PATCH", body: JSON.stringify(payload) },
      token
    ),

  askAdvisory: (
    payload: {
      question: string;
      language?: string;
      crop_hint?: string;
      district?: string;
      detection_id?: number;
    },
    token?: string | null
  ) =>
    request<AdvisoryRecord>(
      "/ask-advisory",
      { method: "POST", body: JSON.stringify(payload) },
      token
    ),

  getAdvisoryHistory: (limit = 20) =>
    request<{ total: number; items: AdvisoryRecord[] }>(`/advisory-history?limit=${limit}`),

  getAlerts: (params?: { district?: string; severity?: string; unread_only?: boolean }) => {
    const qs = new URLSearchParams();
    if (params?.district && params.district !== "all") qs.set("district", params.district);
    if (params?.severity && params.severity !== "all") qs.set("severity", params.severity);
    if (params?.unread_only) qs.set("unread_only", "true");
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<{ total: number; unread_count: number; items: AlertItem[] }>(`/alerts${suffix}`);
  },

  markAlertRead: (id: number) =>
    request<AlertItem>(`/alerts/${id}/read`, { method: "PATCH" }),

  getFields: (token?: string | null) =>
    request<FieldPlot[]>("/fields", {}, token),

  createField: (
    payload: { name: string; crop_type: string; area_hectares?: number; district: string },
    token: string
  ) =>
    request<FieldPlot>("/fields", { method: "POST", body: JSON.stringify(payload) }, token),

  login: (email: string, password: string) =>
    request<AuthResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),

  register: (payload: {
    name: string;
    email: string;
    password: string;
    phone?: string;
    district: string;
    language: string;
  }) =>
    request<AuthResponse>("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getMe: (token: string) => request<UserProfile>("/auth/me", {}, token),

  getAdminOverview: (token: string) => request<AdminOverview>("/admin/overview", {}, token),

  getKnowledgeDocs: (token: string) => request<KnowledgeDocument[]>("/admin/knowledge", {}, token),

  addKnowledgeDoc: (
    payload: {
      crop: string;
      crop_hi?: string;
      disease_key?: string;
      title_en: string;
      title_hi?: string;
      source: string;
      source_url?: string;
      source_type?: string;
      region?: string;
      keywords?: string[];
      content_en: string;
      content_hi: string;
    },
    token: string
  ) =>
    request<KnowledgeDocument>(
      "/admin/knowledge",
      { method: "POST", body: JSON.stringify(payload) },
      token
    ),

  deleteKnowledgeDoc: (id: number, token: string) =>
    request<{ deleted: boolean; id: number; chunks_indexed: number }>(
      `/admin/knowledge/${id}`,
      { method: "DELETE" },
      token
    ),
};
