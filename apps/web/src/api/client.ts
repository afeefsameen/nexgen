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

export interface NetWorthPoint {
  as_of_date: string;
  assets_total: string;
  liabilities_total: string;
  net_worth: string;
}

export interface AccountItem {
  id: string;
  name: string;
  account_mask: string;
  account_type: string;
  account_category: string;
  market_value: string;
  currency: string;
  data_source: string;
  provider_status: string;
  as_of_at: string;
}

export interface HoldingItem {
  id: string;
  account_id: string;
  symbol: string;
  instrument_name: string;
  asset_class: string;
  quantity: string;
  market_price: string;
  market_value: string;
  cost_basis_total: string;
  unrealized_gain: string;
  as_of_at: string;
}

export interface TaxLotItem {
  id: string;
  holding_id: string;
  quantity: string;
  cost_basis_per_unit: string;
  acquired_date: string;
  term: string;
  as_of_at: string;
}

export interface GoalItem {
  id: string;
  goal_type: string;
  name: string;
  target_amount: string;
  funded_amount: string;
  target_date: string;
  priority: number;
}

export interface DocumentItem {
  id: string;
  title: string;
  category: string;
  household_id: string | null;
  plan_id: string | null;
}

export interface SearchItem {
  kind: string;
  id: string;
  title: string;
  subtitle: string;
}

export interface AdvisorWorkstationData {
  assigned_households: number;
  total_aum: string;
  rebalance_previews: {
    symbol: string;
    action: string;
    estimated_amount: string;
    tax_impact_note: string;
  }[];
  method_version: string;
}

export interface TaxSummaryData {
  tlh_opportunities: {
    symbol: string;
    unrealized_loss: string;
    replacement_symbol: string;
    wash_sale_clear: boolean;
    review_status: string;
  }[];
  estimated_rmd: string;
  estate_plan_status: string;
  daf_balance: string;
  review_status: string;
}

export interface FiduciaryComplianceData {
  plan_id: string;
  ips_status: string;
  form_5500_status: string;
  adp_acp_status: string;
  avg_expense_ratio_bps: number;
  review_status: string;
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
  (import.meta as unknown as { env?: Record<string, string> }).env?.VITE_API_BASE_URL ?? "";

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
  getNetWorthTimeline: () => apiFetch<NetWorthPoint[]>("/api/v1/portfolios/net-worth-timeline"),
  listAccounts: () => apiFetch<AccountItem[]>("/api/v1/accounts"),
  listHoldings: (accountId: string) =>
    apiFetch<HoldingItem[]>(`/api/v1/accounts/${accountId}/holdings`),
  listTaxLots: (holdingId: string) =>
    apiFetch<TaxLotItem[]>(`/api/v1/accounts/holdings/${holdingId}/tax-lots`),
  listGoals: () => apiFetch<GoalItem[]>("/api/v1/goals"),
  listDocuments: () => apiFetch<DocumentItem[]>("/api/v1/documents"),
  uploadDocument: (payload: {
    title: string;
    filename: string;
    category: string;
    content_text: string;
    household_id?: string | null;
  }) =>
    apiFetch<DocumentItem>("/api/v1/documents", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  search: (q: string) => apiFetch<SearchItem[]>(`/api/v1/search?q=${encodeURIComponent(q)}`),
  getAdvisorWorkstation: () => apiFetch<AdvisorWorkstationData>("/api/v1/advisor/workstation"),
  getTaxSummary: () => apiFetch<TaxSummaryData>("/api/v1/tax/summary"),
  getPlanFiduciaryCompliance: (planId: string) =>
    apiFetch<FiduciaryComplianceData>(`/api/v1/plans/${planId}/fiduciary-compliance`),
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

export function formatUSD(val: string | number): string {
  const num = typeof val === "string" ? Number(val) : val;
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  }).format(num);
}
