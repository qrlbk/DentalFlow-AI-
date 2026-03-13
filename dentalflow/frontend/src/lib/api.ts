const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export async function api<T>(
  path: string,
  options: RequestInit & { token?: string } = {}
): Promise<T> {
  const { token, ...init } = options;
  const headers: HeadersInit = {
    "Content-Type": "application/json",
    ...(init.headers as Record<string, string>),
  };
  if (token) {
    (headers as Record<string, string>)["Authorization"] = `Bearer ${token}`;
  }
  const res = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error((err as { detail?: string }).detail || res.statusText);
  }
  return res.json();
}

function withAuth(token: string | null) {
  if (!token) throw new Error("Not authenticated");
  return { token };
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
  me: (token: string) => api<{ id: string; email: string; role: string }>("/auth/me", { token }),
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
  list: (token: string, params?: { status?: string; channel?: string; client_id?: string; page?: number; size?: number }) => {
    const sp = new URLSearchParams();
    if (params?.status) sp.set("status", params.status);
    if (params?.channel) sp.set("channel", params.channel);
    if (params?.client_id) sp.set("client_id", params.client_id);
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
  cancel: (token: string, appointmentId: string) =>
    api<AppointmentResponse>(`/appointments/${appointmentId}/cancel`, {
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

// Analytics
export interface DashboardResponse {
  total_leads: number;
  total_appointments: number;
  lead_to_appointment_conversion: number;
  appointment_confirmation_rate: number;
  no_show_rate: number;
  avg_first_response_time_seconds: number | null;
  lost_lead_rate: number;
}

export const analyticsApi = {
  dashboard: (token: string, params?: { from_date?: string; to_date?: string }) => {
    const sp = new URLSearchParams();
    if (params?.from_date) sp.set("from_date", params.from_date);
    if (params?.to_date) sp.set("to_date", params.to_date);
    return api<DashboardResponse>(`/analytics/dashboard?${sp}`, withAuth(token));
  },
};

export interface TenantMeResponse {
  id: string;
  name: string;
  slug: string;
  plan: string;
  is_active: boolean;
}

export const tenantApi = {
  me: (token: string) => api<TenantMeResponse>("/tenants/me", withAuth(token)),
  clinics: (token: string) => api<ClinicResponse[]>("/clinics", withAuth(token)),
  createClinic: (token: string, data: { name: string; address?: string; phone?: string }) =>
    api<ClinicResponse>("/clinics", { method: "POST", body: JSON.stringify(data), ...withAuth(token) }),
  branches: (token: string, clinicId?: string) => {
    const q = clinicId ? `?clinic_id=${clinicId}` : "";
    return api<BranchResponse[]>(`/branches${q}`, withAuth(token));
  },
  createBranch: (token: string, data: { clinic_id: string; name: string; address?: string; timezone?: string }) =>
    api<BranchResponse>("/branches", { method: "POST", body: JSON.stringify(data), ...withAuth(token) }),
  doctors: (token: string) => api<DoctorResponse[]>("/doctors", withAuth(token)),
  createDoctor: (token: string, data: { full_name: string; specialization?: string; branch_ids: string[]; is_active?: boolean }) =>
    api<DoctorResponse>("/doctors", { method: "POST", body: JSON.stringify(data), ...withAuth(token) }),
  services: (token: string) => api<ServiceResponse[]>("/services", withAuth(token)),
  createService: (token: string, data: { name: string; duration_minutes: number; buffer_minutes?: number; price?: number }) =>
    api<ServiceResponse>("/services", { method: "POST", body: JSON.stringify(data), ...withAuth(token) }),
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

// Widget (public, no auth)
export const widgetApi = {
  init: (tenantSlug: string) =>
    api<{ session_token: string; clinic_name: string; welcome_message: string }>("/widget/init", {
      method: "POST",
      body: JSON.stringify({ tenant_slug: tenantSlug }),
    }),
  sendMessage: (sessionToken: string, text: string) =>
    api<{ message_id: string; ai_response?: string | null; status: string }>("/widget/messages", {
      method: "POST",
      body: JSON.stringify({ session_token: sessionToken, text }),
    }),
  getMessages: (sessionToken: string) =>
    api<{ messages: { id: string; sender_type: string; text: string; created_at: string }[] }>(
      `/widget/messages?session_token=${encodeURIComponent(sessionToken)}`
    ),
  getStatus: (sessionToken: string) =>
    api<{ status: string; typing: boolean }>(`/widget/status?session_token=${encodeURIComponent(sessionToken)}`),
};
