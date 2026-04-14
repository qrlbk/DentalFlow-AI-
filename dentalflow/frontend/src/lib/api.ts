/** Ensure tenant analytics and other `/api/v1/*` calls hit FastAPI (not 404 on `/analytics/...`). */
function normalizeApiBase(raw: string): string {
  const trimmed = raw.trim().replace(/\/+$/, "");
  if (!trimmed) return "http://localhost:8000/api/v1";
  return trimmed.endsWith("/api/v1") ? trimmed : `${trimmed}/api/v1`;
}

export const API_BASE = normalizeApiBase(process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1");

const AGENT_INGEST_URL = process.env.NEXT_PUBLIC_AGENT_INGEST_URL;

function agentLog(
  runId: string,
  hypothesisId: string,
  location: string,
  message: string,
  data: Record<string, unknown>
) {
  if (process.env.NODE_ENV === "production") return;
  try {
    if (!AGENT_INGEST_URL) return;
    fetch(`${AGENT_INGEST_URL}/ingest/51c6409b-6740-4708-a0e9-479bfbaef131`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ runId, hypothesisId, location, message, data, timestamp: Date.now() }),
    }).catch(() => {});
  } catch {
    // ignore
  }
}

async function refreshAndRetry(
  path: string,
  init: RequestInit,
  credentials: RequestCredentials
): Promise<Response> {
  agentLog("refresh", "H1", "api:refreshAndRetry", "refresh", { path });
  const refreshRes = await fetch(`${API_BASE}/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({}),
    credentials: "include",
  });
  if (!refreshRes.ok) {
    const { useAuthStore } = await import("@/stores/authStore");
    useAuthStore.getState().logout();
    const callbackUrl = typeof window !== "undefined" ? encodeURIComponent(window.location.pathname + window.location.search) : "";
    if (typeof window !== "undefined") {
      const seg = window.location.pathname.split("/").filter(Boolean)[0];
      const locales = ["ru", "en", "kk"] as const;
      const prefix = seg && locales.includes(seg as (typeof locales)[number]) ? `/${seg}` : "";
      window.location.href = `${prefix}/login?callbackUrl=${callbackUrl}`;
    }
    throw new Error("Session expired");
  }
  const retryHeaders = { ...(init.headers as Record<string, string>) };
  delete retryHeaders.Authorization;
  return fetch(`${API_BASE}${path}`, { ...init, headers: retryHeaders, credentials });
}

export async function api<T>(
  path: string,
  options: RequestInit & { token?: string; _retried?: boolean; public?: boolean } = {}
): Promise<T> {
  const { token, _retried, public: isPublic, ...init } = options;
  const credentials: RequestCredentials = isPublic ? "omit" : "include";
  agentLog("api", "H1", "api:call", path, { hasToken: !!token });
  const headers: HeadersInit = {
    "Content-Type": "application/json",
    ...(init.headers as Record<string, string>),
  };
  if (token) {
    (headers as Record<string, string>)["Authorization"] = `Bearer ${token}`;
  }
  let res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
    credentials,
  });
  if (res.status === 401 && !_retried && !isPublic) {
    res = await refreshAndRetry(path, { ...init, headers }, credentials);
  }
  if (!res.ok) {
    const err = await res.json().catch(() => ({})) as {
      detail?: string | unknown;
      code?: string;
    };
    let msg = res.statusText;
    if (typeof err.detail === "string") {
      msg = err.detail;
    } else if (Array.isArray(err.detail)) {
      msg = JSON.stringify(err.detail);
    }
    const e = new Error(msg);
    if (err.code) (e as Error & { code?: string }).code = err.code;
    throw e;
  }
  if (res.status === 204) {
    return undefined as T;
  }
  const text = await res.text();
  if (!text.trim()) {
    return undefined as T;
  }
  return JSON.parse(text) as T;
}

function withAuth(token: string | null) {
  return token ? { token } : {};
}

/** Matches GET /auth/me (auth router UserResponse). */
export interface AuthMeResponse {
  id: string;
  email: string;
  role: string;
  tenant_id: string | null;
  branch_id: string | null;
  is_active: boolean;
  ban_until: string | null;
  ban_reason: string | null;
}

export const authApi = {
  login: (email: string, password: string) =>
    api<{ access_token: string; refresh_token: string }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  register: (data: { clinic_name: string; admin_email: string; admin_password: string; admin_full_name: string }) =>
    api<{ access_token: string; refresh_token: string }>("/auth/register", {
      method: "POST",
      body: JSON.stringify(data),
    }),
  refresh: () =>
    api<{ access_token: string; refresh_token: string }>("/auth/refresh", {
      method: "POST",
      body: JSON.stringify({}),
      _retried: true,
    }),
  logout: () =>
    api<{ message: string }>("/auth/logout", {
      method: "POST",
      body: JSON.stringify({}),
      _retried: true,
    }),
  me: (token: string) => api<AuthMeResponse>("/auth/me", { ...withAuth(token) }),
  forgotPassword: (email: string) =>
    api<{ message: string }>("/auth/forgot-password", {
      method: "POST",
      body: JSON.stringify({ email }),
    }),
  resetPassword: (token: string, new_password: string) =>
    api<{ message: string }>("/auth/reset-password", {
      method: "POST",
      body: JSON.stringify({ token, new_password }),
    }),
};

// Conversations
export interface ConversationResponse {
  id: string;
  tenant_id: string;
  client_id: string;
  channel: string;
  assigned_user_id: string | null;
  status: string;
  ai_mode: boolean;
  priority: number;
  last_message_at: string | null;
  created_at: string;
}
export interface MessageResponse {
  id: string;
  conversation_id: string;
  sender_type: string;
  text: string;
  created_at: string;
}
export interface ConversationStatusUpdate {
  status: string;
  assigned_user_id?: string | null;
}

export const conversationsApi = {
  list: (token: string, params?: { status?: string; channel?: string; client_id?: string; branch_id?: string; search?: string; page?: number; size?: number }) => {
    const sp = new URLSearchParams();
    if (params?.status) sp.set("status", params.status);
    if (params?.channel) sp.set("channel", params.channel);
    if (params?.client_id) sp.set("client_id", params.client_id);
    if (params?.branch_id) sp.set("branch_id", params.branch_id);
    if (params?.search) sp.set("search", params.search);
    if (params?.page) sp.set("page", String(params.page));
    if (params?.size) sp.set("size", String(params.size ?? 20));
    return api<ConversationResponse[]>(`/conversations?${sp}`, withAuth(token));
  },
  get: (token: string, conversationId: string) =>
    api<ConversationResponse>(`/conversations/${conversationId}`, withAuth(token)),
  getMessages: (token: string, conversationId: string) =>
    api<MessageResponse[]>(`/conversations/${conversationId}/messages`, withAuth(token)),
  reply: (token: string, conversationId: string, text: string) =>
    api<MessageResponse>(`/conversations/${conversationId}/reply`, {
      method: "POST",
      body: JSON.stringify({ text }),
      ...withAuth(token),
    }),
  updateStatus: (token: string, conversationId: string, data: ConversationStatusUpdate) =>
    api<ConversationResponse>(`/conversations/${conversationId}`, {
      method: "PATCH",
      body: JSON.stringify(data),
      ...withAuth(token),
    }),
};

// Clients
export interface ClientResponse {
  id: string;
  tenant_id: string;
  full_name: string | null;
  phone: string | null;
  email: string | null;
  language: string | null;
  source_channel: string | null;
  status: string;
  preferred_branch_id: string | null;
  ai_summary: string | null;
  notes: string | null;
}
export interface Paginated<T> {
  items: T[];
  total: number;
  page: number;
  size: number;
  pages: number;
}

export const clientsApi = {
  list: (token: string, params?: { search?: string; page?: number; size?: number }) => {
    const sp = new URLSearchParams();
    if (params?.search) sp.set("search", params.search);
    if (params?.page) sp.set("page", String(params.page));
    if (params?.size) sp.set("size", String(params.size ?? 20));
    return api<Paginated<ClientResponse>>(`/clients?${sp}`, withAuth(token));
  },
  get: (token: string, clientId: string) =>
    api<ClientResponse>(`/clients/${clientId}`, withAuth(token)),
  update: (token: string, clientId: string, data: Partial<ClientResponse>) =>
    api<ClientResponse>(`/clients/${clientId}`, {
      method: "PATCH",
      body: JSON.stringify(data),
      ...withAuth(token),
    }),
};

// Appointments
export interface SlotResponse {
  start_at: string;
  end_at: string;
  doctor_id: string;
  branch_id: string;
}
export interface AppointmentResponse {
  id: string;
  tenant_id: string;
  client_id: string;
  doctor_id: string;
  branch_id: string;
  service_id: string;
  start_at: string;
  end_at: string;
  status: string;
  source: string | null;
  created_by: string | null;
  created_at: string;
}
export interface AppointmentCreate {
  client_id: string;
  doctor_id: string;
  branch_id: string;
  service_id: string;
  start_at: string;
  idempotency_key?: string | null;
  source?: string | null;
}

export interface AppointmentReschedule {
  start_at: string;
}

export interface AppointmentCancel {
  reason: string;
}

export const appointmentsApi = {
  list: (token: string, params?: { doctor_id?: string; branch_id?: string; client_id?: string; status?: string; from_date?: string; to_date?: string; page?: number; size?: number }) => {
    const sp = new URLSearchParams();
    if (params?.doctor_id) sp.set("doctor_id", params.doctor_id);
    if (params?.branch_id) sp.set("branch_id", params.branch_id);
    if (params?.client_id) sp.set("client_id", params.client_id);
    if (params?.status) sp.set("status", params.status);
    if (params?.from_date) sp.set("from_date", params.from_date);
    if (params?.to_date) sp.set("to_date", params.to_date);
    if (params?.page) sp.set("page", String(params.page));
    if (params?.size) sp.set("size", String(params.size ?? 20));
    return api<AppointmentResponse[]>(`/appointments?${sp}`, withAuth(token));
  },
  get: (token: string, appointmentId: string) =>
    api<AppointmentResponse>(`/appointments/${appointmentId}`, withAuth(token)),
  slots: (token: string, params?: { doctor_id?: string; branch_id?: string; service_id?: string; from_date?: string; to_date?: string }) => {
    const sp = new URLSearchParams();
    if (params?.doctor_id) sp.set("doctor_id", params.doctor_id);
    if (params?.branch_id) sp.set("branch_id", params.branch_id);
    if (params?.service_id) sp.set("service_id", params.service_id);
    if (params?.from_date) sp.set("from_date", params.from_date);
    if (params?.to_date) sp.set("to_date", params.to_date);
    return api<SlotResponse[]>(`/appointments/slots?${sp}`, withAuth(token));
  },
  create: (token: string, data: AppointmentCreate) =>
    api<AppointmentResponse>("/appointments", {
      method: "POST",
      body: JSON.stringify(data),
      ...withAuth(token),
    }),
  cancel: (token: string, appointmentId: string, data: AppointmentCancel) =>
    api<AppointmentResponse>(`/appointments/${appointmentId}/cancel`, {
      method: "PATCH",
      body: JSON.stringify(data),
      ...withAuth(token),
    }),
  reschedule: (token: string, appointmentId: string, data: AppointmentReschedule) =>
    api<AppointmentResponse>(`/appointments/${appointmentId}/reschedule`, {
      method: "PATCH",
      body: JSON.stringify(data),
      ...withAuth(token),
    }),
  complete: (token: string, appointmentId: string) =>
    api<AppointmentResponse>(`/appointments/${appointmentId}/complete`, {
      method: "PATCH",
      ...withAuth(token),
    }),
  noShow: (token: string, appointmentId: string) =>
    api<AppointmentResponse>(`/appointments/${appointmentId}/no-show`, {
      method: "PATCH",
      ...withAuth(token),
    }),
};

// Tenant (clinics, branches, doctors, services)
export interface ClinicResponse {
  id: string;
  tenant_id: string;
  name: string;
  address: string | null;
  phone: string | null;
}
export interface BranchResponse {
  id: string;
  tenant_id: string;
  clinic_id: string;
  name: string;
  address: string | null;
  timezone: string;
  is_active: boolean;
}
export interface DoctorResponse {
  id: string;
  tenant_id: string;
  full_name: string;
  specialization: string | null;
  is_active: boolean;
}
export interface ServiceResponse {
  id: string;
  tenant_id: string;
  name: string;
  duration_minutes: number;
  price: number | null;
  is_active: boolean;
}

export interface WorkingHoursResponse {
  id: string;
  doctor_id: string | null;
  branch_id: string | null;
  day_of_week: number;
  start_time: string;
  end_time: string;
}

export interface WorkingHoursCreatePayload {
  doctor_id?: string | null;
  branch_id?: string | null;
  day_of_week: number;
  start_time: string;
  end_time: string;
}

// Booking scenarios
export interface ScenarioStepResponse {
  id: string;
  scenario_id: string;
  service_id: string;
  step_order: number;
}
export interface ScenarioResponse {
  id: string;
  tenant_id: string;
  name: string;
  sort_order: number;
  steps: ScenarioStepResponse[];
}
export interface ScenarioStepCreate {
  service_id: string;
  step_order: number;
}
export interface ScenarioCreatePayload {
  name: string;
  sort_order?: number;
  steps: ScenarioStepCreate[];
}
export interface ScenarioUpdatePayload {
  name?: string;
  sort_order?: number;
  steps?: ScenarioStepCreate[];
}

// Analytics
export interface DashboardResponse {
  total_leads: number;
  total_appointments: number;
  lead_to_appointment_conversion: number;
  appointment_confirmation_rate: number;
  no_show_rate: number;
  avg_first_response_time_seconds: number | null;
  lost_lead_rate: number;
  slot_offer_to_confirm_rate: number | null;
  ai_containment_rate: number | null;
  appointments_completed: number;
  appointments_no_show: number;
  visit_outcome_rate: number | null;
}

export const analyticsApi = {
  dashboard: (token: string, params?: { from_date?: string; to_date?: string; branch_id?: string }) => {
    const sp = new URLSearchParams();
    if (params?.from_date) sp.set("from_date", params.from_date);
    if (params?.to_date) sp.set("to_date", params.to_date);
    if (params?.branch_id) sp.set("branch_id", params.branch_id);
    return api<DashboardResponse>(`/analytics/dashboard?${sp}`, withAuth(token));
  },
};

export const adminAnalyticsApi = {
  dashboard: (
    token: string,
    params?: { from_date?: string; to_date?: string; tenant_id?: string }
  ) => {
    const sp = new URLSearchParams();
    if (params?.from_date) sp.set("from_date", params.from_date);
    if (params?.to_date) sp.set("to_date", params.to_date);
    if (params?.tenant_id) sp.set("tenant_id", params.tenant_id);
    return api<DashboardResponse>(`/admin/analytics/dashboard?${sp}`, withAuth(token));
  },
};

export interface TenantMeResponse {
  id: string;
  name: string;
  slug: string;
  plan: string;
  is_active: boolean;
  ai_appointments_mutations?: string | null;
}

export const tenantApi = {
  me: (token: string) => api<TenantMeResponse>("/tenants/me", withAuth(token)),
  patchSettings: (token: string, data: { ai_appointments_mutations?: string }) =>
    api<TenantMeResponse>("/tenants/me/settings", {
      method: "PATCH",
      body: JSON.stringify(data),
      ...withAuth(token),
    }),
  clinics: (token: string) => api<ClinicResponse[]>("/clinics", withAuth(token)),
  createClinic: (token: string, data: { name: string; address?: string; phone?: string }) =>
    api<ClinicResponse>("/clinics", { method: "POST", body: JSON.stringify(data), ...withAuth(token) }),
  deleteClinic: (token: string, clinicId: string) =>
    api<void>(`/clinics/${clinicId}`, { method: "DELETE", ...withAuth(token) }),
  branches: (token: string, clinicId?: string, pagination?: { skip?: number; limit?: number }) => {
    const sp = new URLSearchParams();
    if (clinicId) sp.set("clinic_id", clinicId);
    if (pagination?.skip != null) sp.set("skip", String(pagination.skip));
    if (pagination?.limit != null) sp.set("limit", String(pagination.limit));
    const q = sp.toString() ? `?${sp}` : "";
    return api<BranchResponse[]>(`/branches${q}`, withAuth(token));
  },
  createBranch: (token: string, data: { clinic_id: string; name: string; address?: string; timezone?: string }) =>
    api<BranchResponse>("/branches", { method: "POST", body: JSON.stringify(data), ...withAuth(token) }),
  deleteBranch: (token: string, branchId: string) =>
    api<void>(`/branches/${branchId}`, { method: "DELETE", ...withAuth(token) }),
  doctors: (token: string, pagination?: { skip?: number; limit?: number }) => {
    const sp = new URLSearchParams();
    if (pagination?.skip != null) sp.set("skip", String(pagination.skip));
    if (pagination?.limit != null) sp.set("limit", String(pagination.limit));
    const q = sp.toString() ? `?${sp}` : "";
    return api<DoctorResponse[]>(`/doctors${q}`, withAuth(token));
  },
  createDoctor: (token: string, data: { full_name: string; specialization?: string; branch_ids: string[]; is_active?: boolean }) =>
    api<DoctorResponse>("/doctors", { method: "POST", body: JSON.stringify(data), ...withAuth(token) }),
  deleteDoctor: (token: string, doctorId: string) =>
    api<void>(`/doctors/${doctorId}`, { method: "DELETE", ...withAuth(token) }),
  services: (token: string, pagination?: { skip?: number; limit?: number }) => {
    const sp = new URLSearchParams();
    if (pagination?.skip != null) sp.set("skip", String(pagination.skip));
    if (pagination?.limit != null) sp.set("limit", String(pagination.limit));
    const q = sp.toString() ? `?${sp}` : "";
    return api<ServiceResponse[]>(`/services${q}`, withAuth(token));
  },
  createService: (token: string, data: { name: string; duration_minutes: number; buffer_minutes?: number; price?: number }) =>
    api<ServiceResponse>("/services", { method: "POST", body: JSON.stringify(data), ...withAuth(token) }),
  deleteService: (token: string, serviceId: string) =>
    api<void>(`/services/${serviceId}`, { method: "DELETE", ...withAuth(token) }),
  serviceAvailability: (token: string, params?: { service_id?: string; doctor_id?: string; branch_id?: string }) => {
    const sp = new URLSearchParams();
    if (params?.service_id) sp.set("service_id", params.service_id);
    if (params?.doctor_id) sp.set("doctor_id", params.doctor_id);
    if (params?.branch_id) sp.set("branch_id", params.branch_id);
    const q = sp.toString() ? `?${sp}` : "";
    return api<{ service_id: string; doctor_id: string; branch_id: string }[]>(`/service-availability${q}`, withAuth(token));
  },
  addServiceAvailability: (token: string, data: { service_id: string; doctor_id: string; branch_id: string }) =>
    api<{ service_id: string; doctor_id: string; branch_id: string }>("/service-availability", {
      method: "POST",
      body: JSON.stringify(data),
      ...withAuth(token),
    }),
  removeServiceAvailability: (token: string, serviceId: string, doctorId: string, branchId: string) =>
    api(`/service-availability/${serviceId}/${doctorId}/${branchId}`, { method: "DELETE", ...withAuth(token) }),
  workingHours: (token: string, params?: { doctor_id?: string; branch_id?: string }) => {
    const sp = new URLSearchParams();
    if (params?.doctor_id) sp.set("doctor_id", params.doctor_id);
    if (params?.branch_id) sp.set("branch_id", params.branch_id);
    const q = sp.toString() ? `?${sp}` : "";
    return api<WorkingHoursResponse[]>(`/working-hours${q}`, withAuth(token));
  },
  createWorkingHours: (token: string, data: WorkingHoursCreatePayload) =>
    api<{ id: string }>("/working-hours", {
      method: "POST",
      body: JSON.stringify(data),
      ...withAuth(token),
    }),
  deleteWorkingHours: (token: string, id: string) =>
    api(`/working-hours/${id}`, { method: "DELETE", ...withAuth(token) }),
  scenarios: (token: string, pagination?: { skip?: number; limit?: number }) => {
    const sp = new URLSearchParams();
    if (pagination?.skip != null) sp.set("skip", String(pagination.skip));
    if (pagination?.limit != null) sp.set("limit", String(pagination.limit));
    const q = sp.toString() ? `?${sp}` : "";
    return api<ScenarioResponse[]>(`/scenarios${q}`, withAuth(token));
  },
  createScenario: (token: string, data: ScenarioCreatePayload) =>
    api<ScenarioResponse>("/scenarios", { method: "POST", body: JSON.stringify(data), ...withAuth(token) }),
  updateScenario: (token: string, scenarioId: string, data: ScenarioUpdatePayload) =>
    api<ScenarioResponse>(`/scenarios/${scenarioId}`, { method: "PATCH", body: JSON.stringify(data), ...withAuth(token) }),
  deleteScenario: (token: string, scenarioId: string) =>
    api(`/scenarios/${scenarioId}`, { method: "DELETE", ...withAuth(token) }),
};

// AI (test chat, classify, etc.)
export const aiApi = {
  chat: (token: string, messages: { role: string; content: string }[]) =>
    api<{ reply: string | null }>("/ai/chat", {
      method: "POST",
      body: JSON.stringify({ messages }),
      ...withAuth(token),
    }),
};

// Users (tenant team management)
export interface UserResponse {
  id: string;
  tenant_id: string | null;
  email: string;
  role: string;
  branch_id: string | null;
  is_active: boolean;
  ban_until: string | null;
  ban_reason: string | null;
}

export const usersApi = {
  list: (token: string, params?: { page?: number; size?: number }) => {
    const sp = new URLSearchParams();
    if (params?.page) sp.set("page", String(params.page));
    if (params?.size) sp.set("size", String(params.size ?? 20));
    return api<UserResponse[]>(`/users?${sp}`, withAuth(token));
  },
  create: (token: string, data: { email: string; password: string; role: string; branch_id?: string }) =>
    api<UserResponse>("/users", { method: "POST", body: JSON.stringify(data), ...withAuth(token) }),
  update: (token: string, userId: string, data: { role?: string; branch_id?: string | null; is_active?: boolean }) =>
    api<UserResponse>(`/users/${userId}`, { method: "PATCH", body: JSON.stringify(data), ...withAuth(token) }),
  deactivate: (token: string, userId: string) =>
    api(`/users/${userId}`, { method: "DELETE", ...withAuth(token) }),
};

// Admin (superadmin) management: cross-tenant users + bans
export const adminUsersApi = {
  list: (
    token: string,
    params?: { page?: number; size?: number; tenant_id?: string; email?: string; role?: string }
  ) => {
    const sp = new URLSearchParams();
    if (params?.page) sp.set("page", String(params.page));
    if (params?.size) sp.set("size", String(params.size));
    if (params?.tenant_id) sp.set("tenant_id", params.tenant_id);
    if (params?.email) sp.set("email", params.email);
    if (params?.role) sp.set("role", params.role);
    return api<UserResponse[]>(`/admin/users?${sp.toString()}`, withAuth(token));
  },
  ban: (token: string, userId: string, data: { ban_until: string | null; ban_reason: string }) =>
    api<UserResponse>(`/admin/users/${userId}/ban`, {
      method: "PATCH",
      body: JSON.stringify(data),
      ...withAuth(token),
    }),
  unban: (token: string, userId: string) =>
    api<UserResponse>(`/admin/users/${userId}/unban`, {
      method: "PATCH",
      ...withAuth(token),
    }),
  deactivate: (token: string, userId: string) =>
    api(`/admin/users/${userId}`, { method: "DELETE", ...withAuth(token) }),
};

// Audit logs
export interface AuditLogResponse {
  id: string;
  tenant_id: string | null;
  user_id: string | null;
  action: string;
  entity_type: string | null;
  entity_id: string | null;
  old_value: Record<string, unknown> | null;
  new_value: Record<string, unknown> | null;
  ip_address: string | null;
  created_at: string;
}

export const auditApi = {
  list: (token: string, params?: { entity_type?: string; action?: string; from_date?: string; to_date?: string; page?: number; size?: number }) => {
    const sp = new URLSearchParams();
    if (params?.entity_type) sp.set("entity_type", params.entity_type);
    if (params?.action) sp.set("action", params.action);
    if (params?.from_date) sp.set("from_date", params.from_date);
    if (params?.to_date) sp.set("to_date", params.to_date);
    if (params?.page) sp.set("page", String(params.page));
    if (params?.size) sp.set("size", String(params.size ?? 50));
    return api<AuditLogResponse[]>(`/admin/audit-logs?${sp}`, withAuth(token));
  },
};

// Conversations AI context
export interface AIContextResponse {
  intent: string | null;
  confidence: number | null;
  suggested_response: string | null;
  escalation_required: boolean | null;
  escalation_reason: string | null;
  extracted_entities?: {
    name?: string | null;
    phone?: string | null;
    service?: string | null;
    branch?: string | null;
    date?: string | null;
    time?: string | null;
    doctor?: string | null;
    urgency?: string | null;
    source?: string | null;
  } | null;
}

export const conversationAiApi = {
  getAiContext: (token: string, conversationId: string) =>
    api<AIContextResponse>(`/conversations/${conversationId}/ai-context`, withAuth(token)),
};

// Integrations
export type IntegrationStatus = "not_configured" | "pending" | "active" | "error" | "disabled";

export interface IntegrationDetail {
  id: string;
  tenant_id: string;
  provider: string;
  status: IntegrationStatus | string | null;
  last_sync_at: string | null;
  last_error: string | null;
  last_checked_at: string | null;
  last_inbound_at: string | null;
  last_outbound_at: string | null;
  webhook_status: string | null;
  webhook_verified_at: string | null;
  config: Record<string, unknown> | null;
  created_at: string;
}

export const integrationsApi = {
  list: (token: string) => api<IntegrationDetail[]>("/integrations", withAuth(token)),
  get: (token: string, provider: string) => api<IntegrationDetail>(`/integrations/${provider}`, withAuth(token)),
  update: (token: string, provider: string, config: Record<string, unknown>) =>
    api<IntegrationDetail>(`/integrations/${provider}`, {
      method: "PUT",
      body: JSON.stringify({ provider, config }),
      ...withAuth(token),
    }),
  test: (token: string, provider: string) =>
    api<{ ok: boolean; error?: string | null; status?: string }>(`/integrations/${provider}/test`, {
      method: "POST",
      ...withAuth(token),
    }),
  enable: (token: string, provider: string) =>
    api<IntegrationDetail>(`/integrations/${provider}/enable`, {
      method: "POST",
      ...withAuth(token),
    }),
  disable: (token: string, provider: string) =>
    api<IntegrationDetail>(`/integrations/${provider}/disable`, {
      method: "POST",
      ...withAuth(token),
    }),
};

// Widget (public, no auth)
export const widgetApi = {
  init: (tenantSlug: string) =>
    api<{ session_token: string; clinic_name: string; welcome_message: string }>("/widget/init", {
      method: "POST",
      body: JSON.stringify({ tenant_slug: tenantSlug }),
      public: true,
    }),
  sendMessage: (sessionToken: string, text: string) =>
    api<{ message_id: string; ai_response?: string | null; status: string }>("/widget/messages", {
      method: "POST",
      body: JSON.stringify({ session_token: sessionToken, text }),
      public: true,
    }),
  getMessages: (sessionToken: string) =>
    api<{ messages: { id: string; sender_type: string; text: string; created_at: string }[] }>(
      `/widget/messages?session_token=${encodeURIComponent(sessionToken)}`,
      { public: true }
    ),
  getStatus: (sessionToken: string) =>
    api<{ status: string; typing: boolean }>(`/widget/status?session_token=${encodeURIComponent(sessionToken)}`, {
      public: true,
    }),
  transcribe: async (sessionToken: string, blob: Blob, filename: string, language?: string | null) => {
    const form = new FormData();
    form.append("session_token", sessionToken);
    form.append("audio", blob, filename);
    if (language) form.append("language", language);
    const res = await fetch(`${API_BASE}/widget/transcribe`, { method: "POST", body: form, credentials: "omit" });
    if (!res.ok) {
      const err = (await res.json().catch(() => ({}))) as { detail?: string };
      const msg = typeof err.detail === "string" ? err.detail : res.statusText;
      throw new Error(msg);
    }
    return res.json() as Promise<{ text: string }>;
  },
};
