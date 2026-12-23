export type UserGroup = "individual" | "institutional" | "internal";

export interface UserMe {
  user_id: string;
  firm_id: string;
  email: string;
  full_name: string;
  active_user_group: UserGroup;
  available_user_groups: UserGroup[];
  roles: string[];
  mfa_verified: boolean;
}

export interface HouseholdItem {
  id: string;
  firm_id: string;
  name: string;
  tier: string;
}

export interface PlanItem {
  id: string;
  firm_id: string;
  plan_name: string;
  plan_type: string;
  fiduciary_type: string;
}

export interface ApprovalItem {
  id: string;
  firm_id: string;
  workflow_type: string;
  target_type: string;
  target_id: string;
  household_id: string | null;
  plan_id: string | null;
  requester_id: string;
  required_steps: number;
  status: string;
  payload_snapshot: Record<string, unknown>;
  created_at: string;
}

export interface AuditEventItem {
  id: string;
  actor_id: string;
  actor_role: string;
  action: string;
  target_type: string;
  target_id: string;
  after_state: Record<string, unknown> | null;
  reason: string | null;
  created_at: string;
}

export interface JobItem {
  id: string;
  job_type: string;
  status: string;
  attempts: number;
  error_message: string | null;
  created_at: string;
}

const API_BASE =
  (import.meta as unknown as { env?: Record<string, string> }).env?.VITE_API_BASE_URL ??
  "http://127.0.0.1:8000";

function getCsrfToken(): string {
  const match = document.cookie.match(/(?:^|;\s*)nexgile_csrf=([^;]+)/);
  return match ? decodeURIComponent(match[1]) : "";
}

async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const method = (init.method ?? "GET").toUpperCase();
  const headers = new Headers(init.headers);
  if (!headers.has("Content-Type") && init.body) {
    headers.set("Content-Type", "application/json");
  }
  if (["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
    const csrf = getCsrfToken();
    if (csrf) headers.set("X-CSRF-Token", csrf);
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
    credentials: "include",
  });

  if (!res.ok) {
    const errBody = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(errBody.detail || `Request failed (${res.status})`);
  }
  return (await res.json()) as T;
}

export const api = {
  login: (firmSlug: string, oidcCode: string) =>
    apiFetch<UserMe>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ firm_slug: firmSlug, oidc_code: oidcCode }),
    }),
  getMe: () => apiFetch<UserMe>("/api/v1/auth/me"),
  logout: () => apiFetch<{ status: string }>("/api/v1/auth/logout", { method: "POST" }),
  switchWorkspace: (userGroup: UserGroup) =>
    apiFetch<UserMe>("/api/v1/auth/switch-workspace", {
      method: "POST",
      body: JSON.stringify({ user_group: userGroup }),
    }),
  listHouseholds: () => apiFetch<HouseholdItem[]>("/api/v1/households"),
  listPlans: () => apiFetch<PlanItem[]>("/api/v1/plans"),
  listApprovals: () => apiFetch<ApprovalItem[]>("/api/v1/approvals"),
  decideApproval: (approvalId: string, decision: "approved" | "rejected", reason: string) =>
    apiFetch<ApprovalItem>(`/api/v1/approvals/${approvalId}/decisions`, {
      method: "POST",
      body: JSON.stringify({ decision, reason }),
    }),
  listAuditEvents: () => apiFetch<AuditEventItem[]>("/api/v1/audit/events"),
  listJobs: () => apiFetch<JobItem[]>("/api/v1/jobs"),
  retryJob: (jobId: string) =>
    apiFetch<JobItem>(`/api/v1/jobs/${jobId}/retry`, { method: "POST" }),
};
