const API_URL = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, "") || "http://127.0.0.1:8000";
const RUDRA_TOKEN_KEY = "rd_rudra_token";

function rudraApiUrl(): string {
  const configured = (import.meta.env.VITE_RUDRA_API_URL as string | undefined)?.replace(/\/$/, "");
  if (configured) return configured;
  if (typeof window !== "undefined" && window.location.hostname.endsWith("rupeedial.com")) {
    return `${window.location.origin}/rudra-api`;
  }
  return "http://127.0.0.1:8010";
}

const RUDRA_API_URL = rudraApiUrl();

export const CRM_API_URL = API_URL;
const TOKEN_KEY = "rd_crm_token";
const USER_KEY = "rd_crm_user";

export type CrmUser = {
  email: string;
  full_name: string;
  role: string;
  id?: string;
  phone?: string | null;
  dsa_id?: string | null;
  created_at?: string | null;
  monthly_target_inr?: number | null;
  monthly_login_target_inr?: number | null;
};

export type CrmLead = {
  id: string;
  applicant_name: string;
  full_phone: string;
  masked_phone: string;
  email: string | null;
  city: string;
  state?: string | null;
  loan_amount: number;
  monthly_income: number | null;
  employment_type: string | null;
  company_name?: string | null;
  loan_type?: string;
  product_category: string;
  product_subtype: string | null;
  status: string;
  score: string;
  price: number;
  source: string | null;
  utm_source?: string | null;
  utm_medium?: string | null;
  utm_campaign?: string | null;
  is_marketplace: boolean;
  sale_available?: boolean;
  phone_verified?: boolean;
  product_details: Record<string, unknown>;
  quality_score?: number | null;
  lead_grade?: string;
  listing_type?: string;
  website_lead_id: string | null;
  raw_payload?: Record<string, unknown> | null;
  created_at: string;
  updated_at?: string;
};

type LoginResponse = {
  access_token: string;
  token_type: string;
  role: string;
  full_name: string;
  email: string;
};

function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function getCrmUser(): CrmUser | null {
  if (typeof window === "undefined") return null;
  const raw = localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as CrmUser;
  } catch {
    return null;
  }
}

export function clearCrmSession() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

/** Website sign-in hands the CRM a token in the URL hash. It never hits the server. */
export function takeAuthHandoff(): void {
  if (typeof window === "undefined") return;
  const token = new URLSearchParams(window.location.hash.replace(/^#/, "")).get("access_token");
  if (!token || token.length < 20) return;
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.removeItem(USER_KEY);
  window.history.replaceState(null, "", window.location.pathname + window.location.search);
}

export function rememberCrmUser(user: CrmUser): void {
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (!headers.has("Content-Type") && init.body && !(init.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const res = await fetch(`${API_URL}${path}`, { ...init, headers });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body?.detail === "string") detail = body.detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export type CommunityPost = {
  id: string;
  author_name: string;
  author_role: string;
  topic: string;
  body: string;
  like_count: number;
  liked: boolean;
  created_at: string;
};

export async function listCommunityPosts(): Promise<CommunityPost[]> {
  return request("/api/public/community/posts");
}

export async function createCommunityPost(body: string, topic = ""): Promise<CommunityPost> {
  return request("/api/public/community/posts", { method: "POST", body: JSON.stringify({ body, topic }) });
}

export async function toggleCommunityLike(id: string): Promise<{ liked: boolean; like_count: number }> {
  return request(`/api/public/community/posts/${id}/like`, { method: "POST" });
}

async function ensureRudraToken(): Promise<string> {
  if (typeof window !== "undefined") {
    const stored = localStorage.getItem(RUDRA_TOKEN_KEY);
    if (stored) return stored;
  }
  const email = (import.meta.env.VITE_RUDRA_EMAIL as string | undefined) || "admin@rudra.local";
  const password = (import.meta.env.VITE_RUDRA_PASSWORD as string | undefined) || "Rudra@12345";
  const res = await fetch(`${RUDRA_API_URL}/api/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) throw new Error("RUDRA standalone login failed");
  const body = (await res.json()) as { token: string };
  if (typeof window !== "undefined") localStorage.setItem(RUDRA_TOKEN_KEY, body.token);
  return body.token;
}

async function rudraRequest<T>(path: string, init: RequestInit = {}, retried = false): Promise<T> {
  const headers = new Headers(init.headers);
  if (!headers.has("Content-Type") && init.body && !(init.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  headers.set("Authorization", `Bearer ${await ensureRudraToken()}`);
  const res = await fetch(`${RUDRA_API_URL}${path}`, { ...init, headers });
  if (res.status === 401 && typeof window !== "undefined") {
    localStorage.removeItem(RUDRA_TOKEN_KEY);
    if (!retried) return rudraRequest<T>(path, init, true);
  }
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body?.detail === "string") detail = body.detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

async function rudraRequestBlob(path: string): Promise<Blob> {
  const headers = new Headers();
  headers.set("Authorization", `Bearer ${await ensureRudraToken()}`);
  const res = await fetch(`${RUDRA_API_URL}${path}`, { headers });
  if (!res.ok) throw new Error(`Request failed (${res.status})`);
  return res.blob();
}

export async function requestBlob(path: string): Promise<Blob> {
  const headers = new Headers();
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const res = await fetch(`${API_URL}${path}`, { headers });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body?.detail === "string") detail = body.detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  return res.blob();
}

export async function crmLogin(email: string, password: string): Promise<CrmUser> {
  const data = await request<LoginResponse>("/api/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  localStorage.setItem(TOKEN_KEY, data.access_token);
  const user: CrmUser = { email: data.email, full_name: data.full_name, role: data.role };
  localStorage.setItem(USER_KEY, JSON.stringify(user));
  return user;
}

/** Ping Docker CRM API — used by Website Leads connect panel */
/** Production only proxies /api/* to the API, so /health there returns the web app's HTML. */
export async function crmHealth(): Promise<boolean> {
  for (const path of ["/api/health", "/health"]) {
    try {
      const res = await fetch(`${API_URL}${path}`, { method: "GET" });
      if (!res.ok || !(res.headers.get("content-type") || "").includes("json")) continue;
      const body = (await res.json()) as { status?: string };
      if (body?.status === "ok") return true;
    } catch {
      /* try the next path */
    }
  }
  return false;
}

export async function crmMe(): Promise<CrmUser> {
  const user = await request<CrmUser>("/api/auth/me");
  if (typeof window !== "undefined") {
    localStorage.setItem(USER_KEY, JSON.stringify(user));
  }
  return user;
}

export async function updateCrmProfile(body: {
  full_name?: string;
  phone?: string;
}): Promise<CrmUser> {
  const user = await request<CrmUser>("/api/auth/me", {
    method: "PATCH",
    body: JSON.stringify(body),
  });
  if (typeof window !== "undefined") {
    localStorage.setItem(USER_KEY, JSON.stringify(user));
  }
  return user;
}

export async function listCrmLeads(params?: {
  q?: string;
  source?: string;
  limit?: number;
  board?: boolean;
}): Promise<{ items: CrmLead[]; total: number }> {
  const qs = new URLSearchParams();
  if (params?.q) qs.set("q", params.q);
  if (params?.source) qs.set("source", params.source);
  if (params?.limit) qs.set("limit", String(params.limit));
  if (params?.board) qs.set("board", "true");
  const suffix = qs.toString() ? `?${qs}` : "";
  return request(`/api/leads${suffix}`);
}

export async function purchaseCrmLead(leadId: string): Promise<{
  success: boolean;
  purchase_id: string;
  full_phone: string;
  pipeline_stage: string;
  message: string;
}> {
  return request(`/api/leads/${leadId}/purchase`, { method: "POST" });
}

export async function uploadCrmLeads(
  file: File,
  campaign: string,
  publish: boolean,
): Promise<{
  added: number;
  skipped: { row: number; reason: string }[];
  published: boolean;
  campaign: string;
  source: string;
}> {
  const body = new FormData();
  body.set("file", file);
  body.set("campaign", campaign);
  body.set("publish", publish ? "true" : "false");
  return request("/api/leads/upload", { method: "POST", body });
}

export async function deleteCrmLead(leadId: string): Promise<{ success: boolean; id: string }> {
  return request(`/api/leads/${encodeURIComponent(leadId)}`, { method: "DELETE" });
}

export async function createCrmLead(body: {
  applicant_name: string;
  full_phone: string;
  city?: string;
  email?: string | null;
  loan_amount?: number;
  monthly_income?: number | null;
  employment_type?: string | null;
  company_name?: string | null;
  product_category?: string;
  product_subtype?: string | null;
  loan_type?: string;
  source?: string | null;
  score?: string;
  price?: number;
  is_marketplace?: boolean;
  sale_available?: boolean;
  product_details?: Record<string, unknown>;
}): Promise<CrmLead> {
  return request("/api/leads", { method: "POST", body: JSON.stringify(body) });
}

export type CrmPurchase = {
  id: string;
  lead_id: string;
  price_paid: number;
  pipeline_stage: string;
  notes: { at: string; text: string; by?: string; kind?: string; code?: string; url?: string }[];
  next_followup_at: string | null;
  converted: boolean;
  deal_value: number | null;
  caller_required?: boolean;
  partner_name?: string;
  created_at: string;
  updated_at?: string;
  lead: CrmLead | null;
};

export async function listReservedLeads(): Promise<{
  items: {
    id: string;
    applicant_name: string;
    masked_phone: string;
    city: string;
    product_category: string;
    price: number;
    created_at: string;
  }[];
  total: number;
  profile_visits: number;
}> {
  return request("/api/reserved-leads");
}

export async function listBankSubmissions(): Promise<{
  items: CrmPurchase[];
  total: number;
  stages: string[];
}> {
  return request("/api/bank-submissions");
}

export type MyCaller = {
  id: string;
  full_name: string;
  email: string;
  phone: string;
  gender: string;
  base_location: string;
  is_active: boolean;
  created_at: string;
  employee_code: string;
  issued_password: string;
};

export async function listMyCallers(): Promise<{ items: MyCaller[] }> {
  return request("/api/users/my-callers");
}

export async function createMyCaller(body: { full_name: string; email: string; phone?: string; base_location?: string; gender?: string }): Promise<{
  email: string;
  full_name: string;
  temporary_password: string;
  emailed?: boolean;
}> {
  return request("/api/users/my-callers", { method: "POST", body: JSON.stringify(body) });
}

export async function updateMyCaller(id: string, body: { full_name: string; phone: string; base_location: string; gender: string; is_active: boolean }): Promise<MyCaller> {
  return request(`/api/users/my-callers/${id}`, { method: "PATCH", body: JSON.stringify(body) });
}

export async function resetMyCallerPassword(id: string): Promise<{ email: string; emailed: boolean; issued_password: string }> {
  return request(`/api/users/my-callers/${id}/reset-password`, { method: "POST" });
}

export async function getCallQueue(): Promise<{
  items: {
    id: string;
    partner: string;
    applicant: string;
    city: string;
    product: string;
    stage: string;
    partner_has_caller: boolean;
    assigned_caller_id: string;
    assigned_caller: string;
  }[];
  callers: { id: string; name: string }[];
}> {
  return request("/api/call-queue");
}

export type CallFloorCaller = {
  id: string;
  name: string;
  email: string;
  given: number;
  not_called: number;
  connected: number;
  interested: number;
  callback: number;
  not_reachable: number;
  not_interested: number;
  wrong_number: number;
  leads: { id: string; applicant: string; city: string; phone: string; partner: string; result: string; at: string }[];
};

export async function getCallFloor(): Promise<{ items: CallFloorCaller[] }> {
  return request("/api/call-floor");
}

export async function assignCall(purchaseId: string, callerUserId: string | null): Promise<{ ok: boolean }> {
  return request(`/api/call-queue/${purchaseId}`, {
    method: "POST",
    body: JSON.stringify({ caller_user_id: callerUserId }),
  });
}

export async function telephonyStatus(): Promise<{ configured: boolean; mode: "provider" | "handset" }> {
  return request("/api/telephony/status");
}

export async function clickToCall(purchaseId: string): Promise<{ placed: boolean }> {
  return request("/api/telephony/click", {
    method: "POST",
    body: JSON.stringify({ purchase_id: purchaseId }),
  });
}

export async function listMyLeads(): Promise<{
  items: CrmPurchase[];
  total: number;
  stages: string[];
}> {
  return request("/api/my-leads");
}

export async function patchMyLead(
  purchaseId: string,
  body: {
    pipeline_stage?: string;
    notes_text?: string;
    disposition?: string;
    next_followup_at?: string | null;
    clear_followup?: boolean;
    converted?: boolean;
    deal_value?: number | null;
    lead?: Partial<CrmLead> & { product_details?: Record<string, unknown> };
  },
): Promise<CrmPurchase> {
  return request(`/api/my-leads/${purchaseId}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
}

export type CrmPartnerApplication = {
  id: string;
  website_lead_id: string;
  ref_code: string | null;
  dsa_type: string | null;
  full_name: string;
  phone: string;
  email: string;
  city: string;
  state: string | null;
  status: "pending" | "under_review" | "approved" | "rejected" | string;
  generated_dsa_id: string | null;
  rejection_reason: string | null;
  internal_notes: string | null;
  documents: Record<string, unknown>;
  user_id: string | null;
  reviewed_at: string | null;
  created_at: string;
  updated_at: string;
};

export type CrmCareer = {
  id: string;
  website_lead_id: string;
  full_name: string;
  phone: string;
  email: string;
  position: string;
  experience: string;
  city: string;
  message: string;
  current_role: string;
  notice_period: string;
  expected_salary: string;
  source: string;
  work_mode: string;
  resume_url: string;
  status: string;
  created_at: string;
};

export async function listCrmCareers(): Promise<{ items: CrmCareer[]; total: number }> {
  return request("/api/careers");
}

export async function setCrmCareerStatus(id: string, status: string): Promise<CrmCareer> {
  return request(`/api/careers/${id}`, { method: "PATCH", body: JSON.stringify({ status }) });
}

export async function listCrmPartners(status?: string): Promise<{ items: CrmPartnerApplication[]; total: number }> {
  const qs = status && status !== "all" ? `?status=${encodeURIComponent(status)}` : "";
  return request(`/api/partners${qs}`);
}

export async function approveCrmPartner(
  id: string,
  notes?: string,
): Promise<{
  success: boolean;
  dsa_id: string;
  application_id: string;
  user_id: string;
  email: string;
  temporary_password: string;
  reset_email_sent?: boolean;
  message: string;
}> {
  return request(`/api/partners/${id}/approve`, {
    method: "POST",
    body: JSON.stringify({ notes: notes || null }),
  });
}

export async function rejectCrmPartner(id: string, reason: string): Promise<{ success: boolean }> {
  return request(`/api/partners/${id}/reject`, {
    method: "POST",
    body: JSON.stringify({ reason }),
  });
}

/** Admin can import an existing Hostinger row into CRM (one-time sync). */
export async function importCrmPartner(payload: {
  website_lead_id: string;
  ref_code?: string;
  dsa_type?: string;
  full_name: string;
  phone: string;
  email: string;
  city: string;
  documents?: Record<string, string>;
}): Promise<{ success: boolean; id: string; website_lead_id: string }> {
  const key = (import.meta.env.VITE_PUBLIC_API_KEY as string | undefined) || "rupeedial-website-key-change-me";
  const res = await fetch(`${API_URL}/api/public/partners`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-API-Key": key,
    },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    let detail = `Import failed (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body?.detail === "string") detail = body.detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  return res.json();
}

export async function listLeaderboard(): Promise<{
  items: {
    name: string;
    dsa_id: string;
    role: string;
    sales_title: string;
    purchases: number;
    conversions: number;
    disbursed_value: number;
  }[];
}> {
  return request("/api/leaderboard");
}

export async function createEmployee(body: {
  full_name: string;
  email: string;
  role: "coordinator" | "caller";
  department?: string | null;
}): Promise<{ email: string; full_name: string; role: string; temporary_password: string; emailed?: boolean }> {
  return request("/api/users", { method: "POST", body: JSON.stringify(body) });
}

export async function listCrmUsers(): Promise<{
  items: {
    id: string;
    email: string;
    full_name: string;
    role: string;
    phone: string | null;
    dsa_id: string | null;
    is_active: boolean;
    kyc_verified?: boolean;
    rm2_name?: string | null;
    rm2_status?: string;
    sales_grade?: string | null;
    sales_title?: string | null;
    reports_to_user_id?: string | null;
    reports_to_name?: string | null;
    monthly_target_inr?: number | null;
    monthly_login_target_inr?: number | null;
    finance_level?: string | null;
    department?: string | null;
    created_at: string | null;
    agreement_percent?: number | null;
    employee_code?: string;
    gender?: string;
    base_location?: string;
    office?: string;
    issued_password?: string;
    under_partner?: string;
  }[];
  total: number;
  pending_partners: number;
}> {
  return request("/api/users");
}

export async function listSalesGrades(): Promise<{ items: { code: string; title: string }[] }> {
  return request("/api/users/grades");
}

export type DeskPerson = {
  id: string;
  full_name: string;
  email: string;
  phone: string | null;
  department: string | null;
  sales_grade: string | null;
  sales_title: string | null;
  finance_level: string | null;
  reports_to_name: string | null;
  joined_at: string | null;
  employee_code: string;
  hr_profile: Record<string, string>;
};

export async function saveHrProfile(body: Record<string, string>): Promise<Record<string, string>> {
  return request("/api/users/me/hr-profile", { method: "PUT", body: JSON.stringify(body) });
}

export type DeskNode = DeskPerson & { children: DeskNode[] };

export async function getMyDesk(): Promise<{ me: DeskPerson; chain: DeskPerson[]; team: DeskNode[] }> {
  return request("/api/users/me/desk");
}

export async function listMyDownline(): Promise<{
  items: {
    id: string;
    email: string;
    full_name: string;
    role: string;
    phone: string | null;
    is_active: boolean;
    sales_grade?: string | null;
    sales_title?: string | null;
    reports_to_user_id?: string | null;
    reports_to_name?: string | null;
  }[];
  total: number;
}> {
  return request("/api/users/downline");
}

export async function setUserTargets(
  userId: string,
  body: { monthly_target_inr?: number | null; monthly_login_target_inr?: number | null },
): Promise<void> {
  return request(`/api/users/${userId}/targets`, { method: "PUT", body: JSON.stringify(body) });
}

export async function setUserDesignation(
  userId: string,
  body: { sales_grade: string | null; reports_to_user_id: string | null },
): Promise<void> {
  return request(`/api/users/${userId}/designation`, { method: "PUT", body: JSON.stringify(body) });
}

export async function updateCrmUser(
  userId: string,
  body: {
    full_name: string;
    phone: string;
    department?: string | null;
    is_active: boolean;
    role?: string | null;
    gender?: string;
    base_location?: string;
    office?: string;
    agreement_percent?: number | null;
  },
): Promise<{
  id: string;
  email: string;
  full_name: string;
  role: string;
  phone: string | null;
  is_active: boolean;
  department?: string | null;
  finance_level?: string | null;
}> {
  return request(`/api/users/${userId}`, { method: "PATCH", body: JSON.stringify(body) });
}

export async function resetCrmUserPassword(userId: string): Promise<{
  success: boolean;
  email: string;
  temporary_password: string;
  emailed?: boolean;
}> {
  return request(`/api/users/${userId}/reset-password`, { method: "POST", body: "{}" });
}

export type BillingEntitlements = {
  plan_id: string | null;
  plan_name?: string | null;
  plan_cycle: string | null;
  plan_status: string;
  plan_started_at: string | null;
  plan_ends_at: string | null;
  wallet_balance: number;
  seat_limit: number;
  modules: Record<string, boolean>;
  has_active_plan: boolean;
};

export type BillingMe = {
  entitlements: BillingEntitlements;
  seats_used: number;
  team: {
    id: string;
    email: string;
    full_name: string;
    role: string;
    phone?: string | null;
    is_owner: boolean;
    is_active: boolean;
    rm2_name?: string | null;
    rm2_status?: string;
  }[];
  available_plans: {
    id: string;
    name: string;
    seats: number;
    lead_credits_monthly: number;
    modules: Record<string, boolean>;
    price: { monthly: number; quarterly: number; yearly: number };
  }[];
};

export async function getBillingMe(): Promise<BillingMe> {
  return request("/api/billing/me");
}

export type BillingPaymentRow = {
  id: string;
  user_id: string;
  partner_name: string;
  email: string;
  description: string;
  amount: number;
  status: string;
  provider: string;
  created_at: string | null;
  paid_at: string | null;
};

export async function listMyBillingPayments(): Promise<BillingPaymentRow[]> {
  return request("/api/billing/payments");
}

export async function listAdminBillingPayments(): Promise<BillingPaymentRow[]> {
  return request("/api/billing/admin/payments");
}

export async function getRazorpayStatus(): Promise<{ enabled: boolean }> {
  return request("/api/billing/razorpay/status");
}

export async function createRazorpayOrder(planId: string, cycle: "monthly" | "quarterly" | "yearly"): Promise<{
  ready: boolean;
  payment_id: string;
  order_id: string;
  key_id: string;
  amount: number;
  currency: string;
}> {
  return request("/api/billing/razorpay/order", {
    method: "POST",
    body: JSON.stringify({ plan_id: planId, cycle }),
  });
}

export async function confirmRazorpayPayment(body: {
  payment_id: string;
  razorpay_order_id: string;
  razorpay_payment_id: string;
  razorpay_signature: string;
}): Promise<{ success: boolean; message: string }> {
  return request("/api/billing/razorpay/confirm", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function activateBillingPlan(
  planId: string,
  cycle: "monthly" | "quarterly" | "yearly" = "monthly",
): Promise<{ success: boolean; message: string; entitlements: BillingEntitlements }> {
  return request("/api/billing/activate", {
    method: "POST",
    body: JSON.stringify({ plan_id: planId, cycle }),
  });
}

export async function cancelBillingPlan(): Promise<{
  success: boolean;
  message: string;
  entitlements: BillingEntitlements;
}> {
  return request("/api/billing/cancel", { method: "POST", body: "{}" });
}

export async function inviteBillingSeat(body: {
  email: string;
  full_name: string;
  role?: string;
}): Promise<{
  success: boolean;
  email: string;
  temporary_password: string;
  role: string;
  message: string;
}> {
  return request("/api/billing/team/invite", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export type PartnerProfile = {
  id?: string | null;
  firm_name: string;
  slug: string;
  tagline?: string | null;
  bio?: string | null;
  city: string;
  state?: string | null;
  phone?: string | null;
  email?: string | null;
  logo_url?: string | null;
  cover_url?: string | null;
  products: string[];
  theme: Record<string, string | boolean>;
  published: boolean;
  directory_featured: boolean;
  public_url?: string | null;
  can_publish: boolean;
  can_feature: boolean;
};

export type VisitingCardData = {
  id?: string | null;
  full_name: string;
  designation?: string | null;
  company_name?: string | null;
  phone?: string | null;
  email?: string | null;
  whatsapp?: string | null;
  website?: string | null;
  city?: string | null;
  photo_url?: string | null;
  logo_url?: string | null;
  products: string[];
  theme: Record<string, string>;
  qr_target_url?: string | null;
};

export async function getPartnerProfile(): Promise<PartnerProfile> {
  return request("/api/partner/profile");
}

export async function savePartnerProfile(
  body: Partial<PartnerProfile>,
): Promise<PartnerProfile> {
  return request("/api/partner/profile", {
    method: "PUT",
    body: JSON.stringify(body),
  });
}

export async function getVisitingCard(): Promise<VisitingCardData> {
  return request("/api/partner/visiting-card");
}

export async function saveVisitingCard(
  body: Partial<VisitingCardData>,
): Promise<VisitingCardData> {
  return request("/api/partner/visiting-card", {
    method: "PUT",
    body: JSON.stringify(body),
  });
}

export type PayoutBank = {
  account_holder: string;
  account_number: string;
  ifsc: string;
  bank_name: string;
  pan: string;
  gstin?: string;
  gst_treatment?: string;
  gst_supply?: string;
  complete?: boolean;
};

export type PayoutSummary = {
  earned: number;
  paid_out: number;
  pending: number;
  available: number;
  payout_min: number;
  bank: PayoutBank;
  can_request: boolean;
  kyc_verified?: boolean;
  policy: string;
};

export type PayoutRequest = {
  id: string;
  user_id: string;
  amount: number;
  status: string;
  bank_snapshot: Record<string, unknown>;
  note?: string | null;
  rejection_reason?: string | null;
  utr?: string | null;
  stage?: string | null;
  stage_label?: string | null;
  queried_stage?: string | null;
  gst_amount?: number | null;
  tds_amount?: number | null;
  net_payable?: number | null;
  created_at?: string | null;
  reviewed_at?: string | null;
  user_email?: string | null;
  user_name?: string | null;
};

export async function getPayoutSummary(): Promise<PayoutSummary> {
  return request("/api/payouts/summary");
}

export async function getPayoutBank(): Promise<PayoutBank> {
  return request("/api/payouts/bank");
}

export async function savePayoutBank(body: Omit<PayoutBank, "complete">): Promise<PayoutBank> {
  return request("/api/payouts/bank", { method: "PUT", body: JSON.stringify(body) });
}

export async function listMyPayoutRequests(): Promise<PayoutRequest[]> {
  return request("/api/payouts/requests");
}

export async function createPayoutRequest(amount: number, note?: string): Promise<PayoutRequest> {
  return request("/api/payouts/requests", {
    method: "POST",
    body: JSON.stringify({ amount, note: note || null }),
  });
}

export async function listAdminPayoutRequests(status?: string): Promise<PayoutRequest[]> {
  const qs = status && status !== "all" ? `?status=${encodeURIComponent(status)}` : "";
  return request(`/api/payouts/admin/requests${qs}`);
}

export type InvoiceCase = {
  purchase_id: string;
  lead_id?: string | null;
  applicant_name: string;
  product: string;
  city: string;
  disbursed: number;
  commission: number;
  invoiced: boolean;
  lender_percent?: number;
  lender_payout?: number;
  agreement_percent?: number;
};

export type InvoiceCentre = {
  rate: number;
  expected: number;
  pending: number;
  invoice_raised: number;
  approved: number;
  processing: number;
  paid: number;
  rejected: number;
  cases: InvoiceCase[];
  requests: PayoutRequest[];
};

export async function getInvoiceCentre(): Promise<InvoiceCentre> {
  return request("/api/payouts/centre");
}

export async function raiseInvoice(purchaseId?: string): Promise<PayoutRequest> {
  const query = purchaseId ? `?purchase_id=${encodeURIComponent(purchaseId)}` : "";
  return request(`/api/payouts/invoices${query}`, { method: "POST" });
}

export async function adminPayoutAction(
  id: string,
  action: "approve" | "reject" | "paid" | "processing" | "query",
  extra?: { utr?: string; rejection_reason?: string },
): Promise<PayoutRequest> {
  return request(`/api/payouts/admin/requests/${id}`, {
    method: "POST",
    body: JSON.stringify({ action, ...extra }),
  });
}

export type NetworkConnector = {
  id: string;
  name: string;
  email: string;
  phone: string;
  code: string;
  status: string;
  business: number;
};

export type NetworkReward = {
  level: number;
  label: string;
  share_percent: number;
  connectors: number;
  business: number;
  reward: number;
};

export type NetworkLevel = { level?: number; label: string; share_percent: number };

export type NetworkMe = {
  levels: NetworkLevel[];
  connectors: NetworkConnector[];
  connector_count: number;
  active_count: number;
  business: number;
  revenue: number;
  performance: number;
  rewards: NetworkReward[];
};

export type CustomerApplication = {
  id: string;
  reference: string;
  product: string;
  city: string;
  amount: number;
  income: number;
  lender: string;
  rate: number | null;
  emi: number | null;
  status: string;
  documents: string[];
  sanction: number | null;
  disbursement: number | null;
  created_at: string | null;
  recommended: string[];
};

export async function askRupeeDial(question: string): Promise<{ answer: string; note: string }> {
  return request("/api/assistant/ask", { method: "POST", body: JSON.stringify({ question }) });
}

export async function getCustomerHome(): Promise<{ applications: CustomerApplication[]; advisor: string; support_path: string }> {
  return request("/api/customer/home");
}

export async function getMyNetwork(): Promise<NetworkMe> {
  return request("/api/network/me");
}

export async function inviteNetworkPartner(body: {
  full_name: string;
  phone?: string;
  email?: string;
}): Promise<{ id: string; code: string; name: string; status: string }> {
  return request("/api/network/invites", { method: "POST", body: JSON.stringify(body) });
}

export async function getNetworkSettings(): Promise<{ levels: NetworkLevel[] }> {
  return request("/api/network/settings");
}

export async function saveNetworkSettings(levels: NetworkLevel[]): Promise<{ levels: NetworkLevel[] }> {
  return request("/api/network/settings", { method: "PUT", body: JSON.stringify({ levels }) });
}

export async function adminSetKyc(userId: string, verified = true): Promise<{ success: boolean }> {
  return request("/api/admin/trust/kyc", {
    method: "POST",
    body: JSON.stringify({ user_id: userId, verified }),
  });
}

export async function adminSuspendProfile(
  ownerUserId: string,
  suspended = true,
  reason?: string,
): Promise<{ success: boolean; slug: string; suspended: boolean }> {
  return request("/api/admin/trust/suspend-profile", {
    method: "POST",
    body: JSON.stringify({ owner_user_id: ownerUserId, suspended, reason: reason || null }),
  });
}

export async function adminDeadNumberCredit(body: {
  purchase_id: string;
  credit_wallet?: boolean;
  reopen_lead?: boolean;
  reason: string;
}): Promise<{ success: boolean; credited: number; wallet_balance: number }> {
  return request("/api/admin/trust/dead-number-credit", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export type AuditEvent = {
  id: string;
  actor_user_id: string | null;
  action: string;
  entity_type: string | null;
  entity_id: string | null;
  detail: Record<string, unknown>;
  created_at: string | null;
};

export async function listAuditEvents(action?: string): Promise<AuditEvent[]> {
  const qs = action ? `?action=${encodeURIComponent(action)}` : "";
  return request(`/api/admin/trust/audit${qs}`);
}

export type PipelineRow = {
  id: string;
  name: string;
  phone: string;
  city: string;
  product: string;
  source: string | null;
  source_label: string;
  campaign: string;
  stage: string;
  consent: boolean;
  allocated_to: string;
  marketplace: boolean;
};

export type PipelineView = {
  total: number;
  sources: { key: string; label: string; count: number }[];
  stages: { key: string; count: number }[];
  oneflo: string;
  rows: PipelineRow[];
};

export async function getPipeline(source?: string, stage?: string): Promise<PipelineView> {
  const params = new URLSearchParams();
  if (source) params.set("source", source);
  if (stage) params.set("stage", stage);
  const qs = params.toString();
  return request(`/api/admin/pipeline${qs ? `?${qs}` : ""}`);
}

export async function importPipeline(body: {
  source: string;
  campaign: string;
  consent: boolean;
  rows: { name: string; phone: string; city: string; product: string }[];
}): Promise<{ created: number; duplicates: number; results: { name: string; status: string; reason?: string }[] }> {
  return request("/api/admin/pipeline/import", { method: "POST", body: JSON.stringify(body) });
}

export async function advancePipeline(
  leadId: string,
  body: { step: string; campaign?: string; assignee_email?: string; note?: string },
): Promise<PipelineRow> {
  return request(`/api/admin/pipeline/${leadId}`, { method: "POST", body: JSON.stringify(body) });
}

export async function getCommissionRule(): Promise<{ rate_percent: number }> {
  return request("/api/admin/commission");
}

export async function saveCommissionRule(ratePercent: number): Promise<{ rate_percent: number }> {
  return request("/api/admin/commission", { method: "PUT", body: JSON.stringify({ rate_percent: ratePercent }) });
}

export type BusinessOption = {
  facility: string;
  label: string;
  amount: number;
  rate_min: number;
  rate_max: number;
  rate_unit: string;
  tenure_months: number;
  emi: number;
  note: string;
  recommended: boolean;
};

export type BusinessAssessment = {
  engine: string;
  summary: {
    facility: string;
    facility_label: string;
    requested_amount: number;
    eligible_amount: number;
    verdict: "within" | "partial" | "not_eligible";
    headline: string;
  };
  risk: { score: number; grade: string; chance: string; flags: { type: "good" | "warn" | "bad"; text: string }[] };
  ratios: {
    turnover: number;
    estimated_profit: number;
    profit_is_estimate: boolean;
    cash_accrual: number;
    existing_emi_annual: number;
    dscr: number | null;
    loan_to_turnover: number | null;
    enterprise_size: string;
    cibil_used: number;
  };
  options: BusinessOption[];
  schemes: { key: string; name: string; eligible: boolean; detail: string }[];
  lenders: {
    name: string;
    kind: string;
    amount: number;
    rate_min: number;
    rate_max: number;
    chance: string;
    preferred: boolean;
    cgtmse: boolean;
  }[];
  unmatched_lenders: { name: string; reason: string }[];
  documents: { key: string; label: string }[];
  assumptions: string[];
};

export type BusinessSection = Record<string, string | number | boolean | string[] | null | undefined>;

export type BusinessCaseData = {
  case_id: string;
  stage: string;
  completed?: string[];
  quick: BusinessSection;
  data: BusinessSection;
  financials: BusinessSection;
  documents: Record<string, { status: string; note?: string }>;
  selected_lenders: string[];
  applied_to: { lender: string; status: string; ref?: string; at?: string }[];
  notes: { at: string; by: string; text: string }[];
  history: { at: string; by: string; action: string }[];
  assessment: BusinessAssessment;
  updated_by?: string;
};

export type BusinessCase = {
  id: string;
  case_id: string;
  applicant_name: string;
  company_name: string | null;
  full_phone: string;
  email: string | null;
  city: string;
  state: string | null;
  loan_amount: number;
  status: string;
  score: string;
  is_marketplace: boolean;
  created_at: string | null;
  updated_at: string | null;
  business: BusinessCaseData;
};

export type BusinessCaseSummary = {
  id: string;
  case_id: string;
  applicant_name: string;
  company_name: string | null;
  full_phone: string;
  city: string;
  facility: string | null;
  required_amount: number | null;
  eligible_amount: number | null;
  grade: string | null;
  stage: string;
  status: string;
  created_at: string | null;
};

export async function listBusinessCases(params?: { q?: string; stage?: string }): Promise<{
  items: BusinessCaseSummary[];
  total: number;
}> {
  const qs = new URLSearchParams();
  if (params?.q) qs.set("q", params.q);
  if (params?.stage) qs.set("stage", params.stage);
  return request(`/api/business/cases${qs.toString() ? `?${qs}` : ""}`);
}

export async function getBusinessCase(ref: string): Promise<BusinessCase> {
  return request(`/api/business/cases/${encodeURIComponent(ref)}`);
}

export async function patchBusinessCase(
  ref: string,
  body: {
    quick?: BusinessSection;
    data?: BusinessSection;
    financials?: BusinessSection;
    documents?: Record<string, { status: string; note?: string }>;
    stage?: string;
    selected_lenders?: string[];
    applied_to?: BusinessCaseData["applied_to"];
    note?: string;
    is_marketplace?: boolean;
  },
): Promise<BusinessCase> {
  return request(`/api/business/cases/${encodeURIComponent(ref)}`, { method: "PATCH", body: JSON.stringify(body) });
}

export async function changePassword(currentPassword: string, newPassword: string): Promise<{ ok: boolean }> {
  return request("/api/auth/change-password", {
    method: "POST",
    body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
  });
}

export async function forgotPassword(email: string): Promise<{ message: string }> {
  return request("/api/auth/forgot-password", { method: "POST", body: JSON.stringify({ email }) });
}

export async function resetPasswordWithToken(token: string, newPassword: string): Promise<{ message: string }> {
  return request("/api/auth/reset-password", {
    method: "POST",
    body: JSON.stringify({ token, new_password: newPassword }),
  });
}

export async function sendSmtpTest(): Promise<{ message: string }> {
  return request("/api/auth/smtp-test", { method: "POST" });
}

export type CrmCertificate = {
  id: string;
  course_slug: string;
  course_title: string;
  badge: string | null;
  score_percent: number;
  points: number;
  certificate_no: string;
  issued_at: string | null;
  full_name: string;
};

export type CrmQuiz = {
  slug: string;
  title: string;
  badge: string;
  points: number;
  pass_percent: number;
  questions: { index: number; question: string; options: string[] }[];
  attempt_token: string;
  certificate: CrmCertificate | null;
};

export type CrmQuizResult = {
  correct: number;
  total: number;
  score_percent: number;
  passed: boolean;
  pass_percent: number;
  points_awarded: number;
  certificate: CrmCertificate | null;
  review: { question: string; options: string[]; correct_index: number; your_index: number | null; explanation: string }[];
};

export async function getQuiz(slug: string): Promise<CrmQuiz> {
  return request(`/api/learn/quizzes/${encodeURIComponent(slug)}`);
}

export async function submitQuiz(slug: string, answers: number[], attemptToken: string): Promise<CrmQuizResult> {
  return request(`/api/learn/quizzes/${encodeURIComponent(slug)}/submit`, {
    method: "POST",
    body: JSON.stringify({ answers, attempt_token: attemptToken }),
  });
}

export async function listCertificates(): Promise<{
  items: CrmCertificate[];
  total_points: number;
  available: { slug: string; title: string; badge: string; points: number }[];
}> {
  return request("/api/learn/certificates");
}

export type AdminOverview = {
  kpis: {
    total_leads: number;
    verified_leads: number;
    marketplace_sales: number;
    lead_revenue: number;
    conversions: number;
    disbursed_value: number;
    active_partners: number;
    team_members: number;
    pending_partner_applications: number;
    pending_payout_amount: number;
  };
  roles: Record<string, number>;
  by_product: { name: string; value: number }[];
  daily: { day: string; leads: number; sales: number }[];
  top_performers: { name: string; conversions: number; revenue: number; purchases: number }[];
};

export async function getAdminOverview(): Promise<AdminOverview> {
  return request("/api/admin/overview");
}

export type AdminSubscription = {
  user_id: string;
  full_name: string;
  email: string;
  role: string;
  plan_id: string | null;
  plan_name: string | null;
  plan_cycle: string | null;
  plan_status: string;
  plan_started_at: string | null;
  plan_ends_at: string | null;
  amount: number;
  wallet_balance: number;
  seats_used: number;
};

export async function getAdminSubscriptions(): Promise<{
  items: AdminSubscription[];
  active_count: number;
  active_value: number;
  plans: { id: string; name: string }[];
}> {
  return request("/api/billing/admin/subscriptions");
}

export async function adminActivatePlan(
  userId: string,
  planId: string,
  cycle: "monthly" | "quarterly" | "yearly",
): Promise<{ message: string }> {
  return request("/api/billing/admin/activate", {
    method: "POST",
    body: JSON.stringify({ user_id: userId, plan_id: planId, cycle }),
  });
}

export async function adminCreditWallet(
  userId: string,
  amount: number,
  note: string,
): Promise<{ message: string; wallet_balance: number; paid?: number; bonus?: number; credited?: number }> {
  return request("/api/billing/admin/wallet-credit", {
    method: "POST",
    body: JSON.stringify({ user_id: userId, amount, note }),
  });
}

export async function adminCancelPlan(userId: string): Promise<{ message: string }> {
  return request("/api/billing/admin/cancel", { method: "POST", body: JSON.stringify({ user_id: userId }) });
}

export type LoanCaseFile = {
  id: string;
  deal_no: string;
  stage: string;
  stage_label: string;
  status_label: string;
  flag: string;
  loan_type: string;
  lead_source: string;
  partner_code: string;
  partner_name: string;
  client_name: string;
  client_phone: string;
  project_name: string;
  expected_sanction_on: string;
  client_access: string;
  loan_amount: number;
  sanctioned_amount: number;
  receivable_percent: number;
  payable_percent: number;
  loyalty_name: string;
  loyalty_amount: number;
  bank_name: string;
  lender_id?: string;
  product_id?: string;
  branch_id?: string;
  contact_id?: string;
  scheme_id?: string;
  bank_rm: string;
  bank_rm_phone: string;
  application_no?: string;
  lan?: string;
  roi?: number;
  tenure_months?: number;
  disbursements?: { date: string; amount: number; reference: string }[];
  bonus_name?: string;
  bonus_amount?: number;
  bonus_partner_percent?: number;
  bankers?: { name: string; email: string; designation: string; phone: string }[];
  customer?: Record<string, string>;
  stakeholders?: { name: string; share_percent: number }[];
  partner_invoice?: {
    number: string;
    status: string;
    status_label: string;
    share?: number | null;
    net_payable?: number | null;
    utr?: string;
  } | null;
  submitted_by: string;
  pod_pending: boolean;
  pod_remarks: string;
  counted: boolean;
  invoice_amount: number;
  collected_amount: number;
  payout_status: string;
  payout_note: string;
  sanction_letter_name?: string;
  bank_confirmation_name?: string;
  submitted_on?: string;
  base_amount: number;
  receivable_amount: number;
  payable_amount: number;
  agent_amount: number;
  net_revenue: number;
  invoice_percent: number;
  collection_percent: number;
  snapshot_status?: "open" | "frozen" | "legacy";
  snapshot_version?: number;
  snapshot_at?: string;
  snapshot_receivable?: number;
  snapshot_payable?: number;
};

export async function getStageCounts(): Promise<{
  total: number;
  stages: Record<string, number>;
  money: Record<string, number>;
}> {
  return request("/api/cases/stage-counts");
}

export type CaseEvent = { at: string; action: string; actor: string; detail: string; ref: string };

export async function getCaseTimeline(id: string): Promise<{ items: CaseEvent[] }> {
  return request(`/api/cases/${id}/timeline`);
}

export type BusinessScope = "self" | "team" | "combined";

export type BusinessMetrics = {
  cases: number;
  submitted: number;
  logged_in: number;
  sanctioned: number;
  disbursed: number;
  disbursed_amount: number;
  collected: number;
  collected_amount: number;
  pending: number;
  revenue: number;
  conversion: number;
};

export type BusinessSummary = {
  scope: BusinessScope;
  has_team: boolean;
  self: BusinessMetrics;
  team: BusinessMetrics;
  combined: BusinessMetrics;
};

export type TeamMember = BusinessMetrics & { id: string; name: string; role: string; reports_to: string; direct: boolean };

export async function listCaseFiles(
  chip = "all",
  dateFrom = "",
  dateTo = "",
  opts: { scope?: BusinessScope; member?: string; loanType?: string } = {},
): Promise<{
  business?: BusinessSummary | null;
  revenue: number;
  disbursed_revenue: number;
  confirmed_count: number;
  counts?: Record<string, number>;
  items: LoanCaseFile[];
}> {
  const query = new URLSearchParams({ chip, date_from: dateFrom, date_to: dateTo });
  if (opts.scope) query.set("scope", opts.scope);
  if (opts.member) query.set("member", opts.member);
  if (opts.loanType) query.set("loan_type", opts.loanType);
  return request(`/api/cases?${query.toString()}`);
}

export async function getBusinessTeam(dateFrom = "", dateTo = ""): Promise<{ has_team: boolean; organisation: boolean; members: TeamMember[] }> {
  const query = new URLSearchParams({ date_from: dateFrom, date_to: dateTo });
  return request(`/api/cases/business-team?${query.toString()}`);
}

export async function createCaseFile(body: Partial<LoanCaseFile>): Promise<LoanCaseFile> {
  return request("/api/cases", { method: "POST", body: JSON.stringify(body) });
}

export type FinanceRow = {
  deal_no: string;
  partner_name: string;
  bank_name: string;
  loan_type: string;
  base_amount: number;
  receivable_amount: number;
  payable_amount: number;
  bonus_amount: number;
  bonus_name?: string;
  collected_amount: number;
  outstanding: number;
  counted: boolean;
  invoice_number: string;
  invoice_status: string;
};

export async function getFinanceReport(): Promise<{ receivable: number; collected: number; outstanding: number; bonus: number; rows: FinanceRow[] }> {
  return request("/api/cases/finance-report");
}

export type LenderDumpRow = {
  row: number;
  status: string;
  deal_no: string;
  matched_by: string;
  amount: number;
  application_no?: string;
  lan?: string;
};

export async function previewLenderDump(file: File, mapping: Record<string, string> = {}): Promise<{ ready: number; headers?: string[]; rows: LenderDumpRow[] }> {
  const body = new FormData();
  body.append("file", file);
  body.append("mapping", JSON.stringify(mapping));
  return request("/api/cases/lender-dump/preview", { method: "POST", body });
}

export async function applyLenderDump(file: File, mapping: Record<string, string> = {}, lender = ""): Promise<{ applied: number; skipped: number; batch_id?: string; status?: string; ready?: number }> {
  const body = new FormData();
  body.append("file", file);
  body.append("mapping", JSON.stringify(mapping));
  body.append("lender", lender);
  return request("/api/cases/lender-dump/apply", { method: "POST", body });
}

export async function approveLenderDump(id: string): Promise<{ id: string; status: string }> {
  return request(`/api/cases/lender-dump/${id}/approve`, { method: "POST" });
}

export async function rejectLenderDump(id: string): Promise<{ id: string; status: string }> {
  return request(`/api/cases/lender-dump/${id}/reject`, { method: "POST" });
}

export async function applyApprovedDump(id: string): Promise<{ applied: number; skipped: number; status: string }> {
  return request(`/api/cases/lender-dump/${id}/apply-approved`, { method: "POST" });
}

export async function listDumpTemplates(): Promise<{ items: { id: string; name: string; lender_name: string; mapping: Record<string, string> }[] }> {
  return request("/api/cases/dump-templates");
}

export async function saveDumpTemplate(name: string, lenderName: string, mapping: Record<string, string>): Promise<{ id: string }> {
  return request("/api/cases/dump-templates", { method: "POST", body: JSON.stringify({ name, lender_name: lenderName, mapping }) });
}

export async function listDumpHistory(): Promise<{ items: { id: string; filename: string; lender: string; dump_amount: number; rows: number; status: string; created_by?: string }[] }> {
  return request("/api/cases/lender-dump/history");
}

export async function saveCaseFile(id: string, body: Partial<LoanCaseFile>): Promise<LoanCaseFile> {
  return request(`/api/cases/${id}`, { method: "PUT", body: JSON.stringify(body) });
}

export async function uploadCasePaper(id: string, kind: "sanction_letter" | "bank_confirmation", file: File): Promise<LoanCaseFile> {
  const body = new FormData();
  body.append("file", file);
  return request(`/api/cases/${id}/papers/${kind}`, { method: "POST", body });
}

export async function downloadCasePaper(id: string, kind: "sanction_letter" | "bank_confirmation"): Promise<Blob> {
  return requestBlob(`/api/cases/${id}/papers/${kind}`);
}

export type PayoutGridRow = {
  id: string;
  channel_name: string;
  product: string;
  effective_from: string;
  receivable_percent: number;
  payable_percent: number;
  note: string;
  status: string;
  created_by_name: string | null;
  approved_by_name: string | null;
  created_at: string | null;
};

export type PayoutQuote = {
  amount: number;
  effective_percent: number;
  gross_commission: number;
  dsa_payout: number;
  left_before_split: number;
  agent_share: number;
  company_net: number;
};

export type PayoutAdjustmentRow = {
  id: string;
  deal_no: string;
  kind: string;
  subvention_points: number;
  other_points: number;
  payable_percent: number | null;
  reason: string;
  before_receivable: number | null;
  before_payable: number | null;
  after_receivable: number | null;
  after_payable: number | null;
  status: string;
  created_by_name: string | null;
  approved_by_name: string | null;
};

export async function listPayoutGrids(): Promise<{ items: PayoutGridRow[] }> {
  return request("/api/admin/payout-grids");
}

export async function createPayoutGrid(body: {
  channel_name: string;
  product: string;
  effective_from: string;
  receivable_percent: number;
  payable_percent: number;
  note: string;
}): Promise<PayoutGridRow> {
  return request("/api/admin/payout-grids", { method: "POST", body: JSON.stringify(body) });
}

export async function decidePayoutGrid(id: string, approve: boolean): Promise<PayoutGridRow> {
  return request(`/api/admin/payout-grids/${id}/decide`, { method: "POST", body: JSON.stringify({ approve }) });
}

export async function quotePayout(body: {
  amount: number;
  receivable_percent: number;
  payable_percent: number;
  subvention_points: number;
  other_points: number;
}): Promise<PayoutQuote> {
  return request("/api/admin/payout-grids/quote", { method: "POST", body: JSON.stringify(body) });
}

export async function listPayoutAdjustments(): Promise<{ items: PayoutAdjustmentRow[] }> {
  return request("/api/admin/payout-grids/adjustments");
}

export async function createPayoutAdjustment(body: {
  deal_no: string;
  kind: string;
  subvention_points: number;
  other_points: number;
  payable_percent: number | null;
  reason: string;
}): Promise<PayoutAdjustmentRow> {
  return request("/api/admin/payout-grids/adjustments", { method: "POST", body: JSON.stringify(body) });
}

export async function decidePayoutAdjustment(id: string, approve: boolean): Promise<PayoutAdjustmentRow> {
  return request(`/api/admin/payout-grids/adjustments/${id}/decide`, {
    method: "POST",
    body: JSON.stringify({ approve }),
  });
}

export async function openSampleCase(): Promise<LoanCaseFile> {
  return request("/api/cases/sample", { method: "POST" });
}

export type InvoiceHistoryItem = {
  stage: string;
  stage_label: string;
  action: string;
  comment: string | null;
  actor_name: string | null;
  created_at: string | null;
};

export type InvoiceApprovalRow = {
  id: string;
  amount: number;
  status: string;
  bank_snapshot: Record<string, unknown>;
  note: string | null;
  rejection_reason: string | null;
  utr: string | null;
  created_at: string | null;
  user_email: string | null;
  user_name: string | null;
  stage: string;
  stage_label: string;
  queried_stage: string | null;
  gst_amount: number | null;
  tds_amount: number | null;
  net_payable: number | null;
  payment_mode: string | null;
  payment_bank: string | null;
  payment_date: string | null;
  paid_amount: number | null;
  can_act: boolean;
  partner_dsa_id: string | null;
  rm1_name: string | null;
  rm2_name: string | null;
  history: InvoiceHistoryItem[];
};

export type FinanceSetupUser = {
  id: string;
  full_name: string;
  email: string;
  role: string;
  finance_level: string | null;
  rm1_user_id: string | null;
  rm2_user_id: string | null;
};

export async function listInvoiceApprovals(query: {
  scope: "mine" | "all";
  stage?: string;
  date_from?: string;
  date_to?: string;
}): Promise<InvoiceApprovalRow[]> {
  const params = new URLSearchParams({ scope: query.scope });
  if (query.stage) params.set("stage", query.stage);
  if (query.date_from) params.set("date_from", query.date_from);
  if (query.date_to) params.set("date_to", query.date_to);
  return request(`/api/invoice-approvals?${params.toString()}`);
}

export async function invoiceApprovalAction(
  id: string,
  action: "approve" | "query" | "reject" | "processing",
  comment: string,
): Promise<InvoiceApprovalRow> {
  return request(`/api/invoice-approvals/${id}/action`, {
    method: "POST",
    body: JSON.stringify({ action, comment: comment || null }),
  });
}

export async function confirmInvoice(id: string, step: "lender" | "invoice"): Promise<InvoiceApprovalRow> {
  return request(`/api/invoice-approvals/${id}/confirm`, { method: "POST", body: JSON.stringify({ step }) });
}

export async function setInvoiceLenderPayout(id: string, purchaseId: string, lenderPercent: number): Promise<InvoiceApprovalRow> {
  return request(`/api/invoice-approvals/${id}/lender-payout`, {
    method: "POST",
    body: JSON.stringify({ purchase_id: purchaseId, lender_percent: lenderPercent }),
  });
}

export async function uploadInvoiceProof(id: string, file: File): Promise<InvoiceApprovalRow> {
  const body = new FormData();
  body.append("file", file);
  return request(`/api/invoice-approvals/${id}/proof`, { method: "POST", body });
}

export async function payInvoice(
  id: string,
  body: {
    payment_mode: string;
    payment_bank: string;
    transaction_id: string;
    payment_date: string;
    paid_amount?: number;
    remarks?: string;
  },
): Promise<InvoiceApprovalRow> {
  return request(`/api/invoice-approvals/${id}/pay`, { method: "POST", body: JSON.stringify(body) });
}

export async function downloadInvoiceExcel(query: { stage?: string; date_from?: string; date_to?: string }): Promise<Blob> {
  const params = new URLSearchParams();
  if (query.stage) params.set("stage", query.stage);
  if (query.date_from) params.set("date_from", query.date_from);
  if (query.date_to) params.set("date_to", query.date_to);
  const suffix = params.toString() ? `?${params.toString()}` : "";
  return requestBlob(`/api/invoice-approvals/export.xlsx${suffix}`);
}

export async function getFinanceSetup(): Promise<{ users: FinanceSetupUser[] }> {
  return request("/api/invoice-approvals/setup");
}

export async function saveFinanceSetup(
  userId: string,
  body: { finance_level?: string | null; rm1_user_id?: string | null; rm2_user_id?: string | null },
): Promise<{ ok: boolean }> {
  return request(`/api/invoice-approvals/setup/${userId}`, { method: "PUT", body: JSON.stringify(body) });
}

export type PerformanceCard = { label: string; value: number; money?: boolean };
export type PerformancePerson = {
  id: string;
  name: string;
  seat: string;
  agreement_percent?: number | null;
  disbursed_amount?: number;
  lender_payout?: number;
  partner_share?: number;
  company_revenue?: number;
  files?: number;
  plan_sales?: number;
  paid?: number;
  calls?: number;
  interested?: number;
  handed?: number;
  bank?: number;
  partners?: number;
};
export type PerformanceReport = {
  period: string;
  label: string;
  view: "company" | "unit" | "coordinator" | "caller" | "backend" | "partner";
  intro: string;
  reports_to: string;
  team_count: number;
  partner_count: number;
  cards: PerformanceCard[];
  team: PerformancePerson[];
  partners: PerformancePerson[];
};

export async function getPerformance(period: "month" | "quarter" | "year"): Promise<PerformanceReport> {
  return request(`/api/performance?period=${period}`);
}

export type RudraTask = {
  id: string;
  command_text: string;
  intent: string;
  agent_id: string;
  channel: string;
  status: string;
  requires_approval: boolean;
  approval_id: string | null;
  result: Record<string, unknown>;
  error: string | null;
};

export type RudraApproval = {
  id: string;
  task_id: string | null;
  action_type: string;
  title: string;
  status: string;
  reason: string | null;
};

export type RudraOverviewPayload = {
  phase: number;
  name: string;
  status: string;
  mode: string;
  paused: boolean;
  autonomous: boolean;
  simulation: boolean;
  live_business_data: boolean;
  external_actions_enabled: boolean;
  viewer: { role: string; name: string };
  modules: { id: string; title: string; path: string; status: string }[];
  channels: { id: string; title: string; owner: string; note: string; cases?: number; disbursed_amount?: number; leads?: number }[];
  metrics: {
    connected: boolean;
    note: string;
    total_leads?: number;
    qualified_leads?: number;
    qualified_basis?: string;
    calls_completed?: number;
    active_cases?: number;
    logins?: number;
    disbursements?: number;
    pending_documents?: number;
    commission_revenue?: number;
    dsa_payouts?: number;
    retained_revenue?: number;
  };
  approvals_pending: number;
  agents: { id: string; title: string; status: string; progress: number }[];
  activity: { id: string; action: string; created_at: string | null }[];
  tasks?: RudraTask[];
  engine?: { backend: string; redis: boolean; sync_fallback: boolean; queued: number };
  intelligence?: {
    mode: string;
    model_powered: boolean;
    local_ai_enabled: boolean;
    available: boolean;
    reason: string;
    download_attempted: boolean;
    paid_api: boolean;
  };
  recommendations?: { id: string; title: string; command: string; reason: string }[];
  exceptions?: { id: string; severity: string; title: string; count: number; note: string }[];
  handoffs?: { id: string; from_agent: string; to_agent: string; reason: string; created_at: string | null }[];
  schedules?: { id: string; name: string; command_text: string; enabled: boolean; next_run_at: string | null }[];
  finance?: { operating_expenses: number | null; campaign_expenses: number | null; payments_executed: boolean };
};

export async function getRudraOverview(): Promise<RudraOverviewPayload> {
  return rudraRequest("/api/rudra/overview");
}

export async function postRudraCommand(command: string): Promise<RudraTask> {
  return rudraRequest("/api/rudra/commands", { method: "POST", body: JSON.stringify({ command }) });
}

export async function getRudraTask(id: string): Promise<RudraTask> {
  return rudraRequest(`/api/rudra/tasks/${id}`);
}

export async function waitForRudraTask(task: RudraTask): Promise<RudraTask> {
  if (task.status !== "queued" && task.status !== "running") return task;
  for (let attempt = 0; attempt < 20; attempt += 1) {
    await new Promise((resolve) => window.setTimeout(resolve, 400));
    const next = await getRudraTask(task.id);
    if (next.status !== "queued" && next.status !== "running") return next;
  }
  return getRudraTask(task.id);
}

export async function getRudraApprovals(): Promise<{ approvals: RudraApproval[] }> {
  return rudraRequest("/api/rudra/approvals");
}

export async function decideRudraApproval(id: string, decision: string, reason: string): Promise<RudraApproval> {
  return rudraRequest(`/api/rudra/approvals/${id}`, { method: "POST", body: JSON.stringify({ decision, reason }) });
}

export type RudraProvider = {
  id: string;
  title: string;
  note: string;
  mode: string;
  live: boolean;
  connected: boolean;
  provider_called: boolean;
  credential_mask: string;
  approval_required: boolean;
  disabled: boolean;
};

export async function getRudraIntegrations(): Promise<{ meta: { live: boolean }; external_actions_enabled: boolean; live_ads: boolean; providers: RudraProvider[]; note: string }> {
  return rudraRequest("/api/rudra/integrations");
}

export async function configureRudraIntegration(provider: string, body: Record<string, unknown>): Promise<RudraProvider> {
  return rudraRequest(`/api/rudra/integrations/${provider}`, { method: "POST", body: JSON.stringify(body) });
}

export async function testRudraIntegration(provider: string): Promise<{ provider_called: boolean; message: string }> {
  return rudraRequest(`/api/rudra/integrations/${provider}/test`, { method: "POST" });
}

export async function disableRudraIntegration(provider: string): Promise<RudraProvider> {
  return rudraRequest(`/api/rudra/integrations/${provider}/disable`, { method: "POST" });
}

export async function getRudraSettings(): Promise<{ mode: string; paused: boolean }> {
  return rudraRequest("/api/rudra/settings");
}

export async function saveRudraSettings(body: { mode?: string; paused?: boolean }): Promise<{ mode: string; paused: boolean }> {
  return rudraRequest("/api/rudra/settings", { method: "POST", body: JSON.stringify(body) });
}

export async function getRudraFinance(): Promise<Record<string, unknown>> {
  return rudraRequest("/api/rudra/finance");
}

export async function getRudraLedger(): Promise<{
  expenses: { id: string; category: string; amount: number; status: string; spent_on: string; paid: boolean }[];
  pending: number;
  note: string;
  profitability: { snapshot: Record<string, unknown>; channels: { channel: string; profit: number }[] };
}> {
  return rudraRequest("/api/rudra/ledger");
}

export async function saveRudraExpense(body: Record<string, unknown>): Promise<{ id: string; status: string; paid: boolean }> {
  return rudraRequest("/api/rudra/ledger", { method: "POST", body: JSON.stringify(body) });
}

export async function reviewRudraExpense(id: string, decision: string): Promise<{ id: string; status: string; paid: boolean }> {
  return rudraRequest(`/api/rudra/ledger/${id}/review`, { method: "POST", body: JSON.stringify({ decision }) });
}

export async function getRudraForecast(): Promise<{
  expected_commission_revenue: number | null;
  warnings: string[];
  assumptions: string[];
  guaranteed: boolean;
}> {
  return rudraRequest("/api/rudra/forecast");
}

export async function getRudraPilot(): Promise<{
  name: string;
  start_on: string;
  end_on: string;
  comparison: { metric: string; target: number; actual: number }[];
  alerts: string[];
  note: string;
}> {
  return rudraRequest("/api/rudra/pilot");
}

export async function simulateRudraPilot(body: Record<string, unknown>): Promise<{ revenue: number; simulation: boolean; actual: boolean; note: string }> {
  return rudraRequest("/api/rudra/pilot/simulate", { method: "POST", body: JSON.stringify(body) });
}

export async function generateRudraReport(kind = "monthly_mis"): Promise<{ id: string; kind: string }> {
  return rudraRequest("/api/rudra/reports", { method: "POST", body: JSON.stringify({ kind }) });
}

export async function downloadRudraReport(kind: string, format: string): Promise<Blob> {
  return rudraRequestBlob(`/api/rudra/reports/export?kind=${encodeURIComponent(kind)}&format=${encodeURIComponent(format)}`);
}

export type RudraCampaignRow = {
  id: string;
  name: string;
  product: string;
  platform: string;
  status: string;
  budget: number;
  target_leads: number;
  target_cpl: number;
  creative_brief: string;
  campaign_ext_id: string;
  adset_id: string;
  ad_id: string;
  actual_spend: number | null;
  spend_source: string;
  raw_leads: number;
  qualified_leads: number;
  loan_logins: number;
  disbursements: number;
  commission_revenue: number;
  cost_per_lead: number | null;
  cost_per_qualified_lead: number | null;
  profitability: number | null;
  budget_utilization: number | null;
  impressions: number | null;
  clicks: number | null;
  data_origin?: Record<string, string>;
};

export type RudraMarketingPayload = {
  meta: { live: boolean; reason: string; provider_called: boolean };
  totals: Record<string, number | string | null>;
  facebook: Record<string, number | string | null>;
  instagram: Record<string, number | string | null>;
  products: { lap: Record<string, number | string | null>; used_car: Record<string, number | string | null> };
  funnel: { raw_leads: number; qualified_leads: number; loan_logins: number; disbursements: number };
  campaigns: RudraCampaignRow[];
  best: RudraCampaignRow[];
  worst: RudraCampaignRow[];
  geo: { city: string; state: string; leads: number }[];
  trends: { daily: { period: string; leads: number }[]; weekly: { period: string; leads: number }[]; monthly: { period: string; leads: number }[] };
  alerts: { id: string; severity: string; title: string; note: string }[];
  live_ads: boolean;
};

export async function getRudraCampaigns(): Promise<{ campaigns: RudraCampaignRow[]; meta: { live: boolean; reason: string }; live_ads: boolean }> {
  return rudraRequest("/api/rudra/campaigns");
}

export async function createRudraCampaign(body: Record<string, unknown>): Promise<RudraCampaignRow> {
  return rudraRequest("/api/rudra/campaigns", { method: "POST", body: JSON.stringify(body) });
}

export async function importRudraCampaignFile(campaignId: string, file: File): Promise<{ imported: number; duplicates: number; rejected: { row: string; reason: string }[] }> {
  const data = new FormData();
  data.append("file", file);
  return rudraRequest(`/api/rudra/campaigns/${campaignId}/import`, { method: "POST", body: data });
}

export async function addRudraCampaignExpense(campaignId: string, body: { amount: number; spent_on?: string; note?: string }): Promise<Record<string, unknown>> {
  return rudraRequest(`/api/rudra/campaigns/${campaignId}/expenses`, { method: "POST", body: JSON.stringify(body) });
}

export async function publishRudraCampaign(campaignId: string): Promise<{ published: boolean; note: string }> {
  return rudraRequest(`/api/rudra/campaigns/${campaignId}/publish`, { method: "POST" });
}

export async function getRudraMarketing(): Promise<RudraMarketingPayload> {
  return rudraRequest("/api/rudra/marketing");
}

export async function getRudraMetaHistory(): Promise<{ meta: { live: boolean; reason: string }; runs: { id: string; kind: string; status: string; created_at: string | null }[]; events: { id: string; platform: string; status: string; leadgen_id: string }[] }> {
  return rudraRequest("/api/rudra/meta/history");
}

export async function retryRudraMetaEvents(): Promise<{ retried: number; live: boolean }> {
  return rudraRequest("/api/rudra/meta/retry", { method: "POST" });
}

export type RudraDeskLead = {
  id: string;
  applicant_name: string;
  masked_phone: string;
  city: string;
  product: string;
  source: string | null;
  score: string;
  score_points: number;
  assigned_user_id: string | null;
  consent: boolean;
  opt_out: boolean;
  followup_at: string | null;
  age_days: number;
  missed_followup: boolean;
  converted: boolean;
};

export async function getRudraLeads(): Promise<{ leads: RudraDeskLead[]; alerts: { id: string; title: string }[]; scoring: string }> {
  return rudraRequest("/api/rudra/leads");
}

export async function createRudraLead(body: Record<string, unknown>): Promise<{ duplicate: boolean; lead: RudraDeskLead }> {
  return rudraRequest("/api/rudra/leads", { method: "POST", body: JSON.stringify(body) });
}

export async function importRudraLeads(file: File): Promise<{ created: number; duplicates: number; rejected: { row: string; reason: string }[] }> {
  const data = new FormData();
  data.append("file", file);
  return rudraRequest("/api/rudra/leads/import", { method: "POST", body: data });
}

export async function assignRudraLead(leadId: string, userId: string, reassign = false): Promise<RudraDeskLead> {
  return rudraRequest(`/api/rudra/leads/${leadId}/assign`, { method: "POST", body: JSON.stringify({ user_id: userId, reassign }) });
}

export async function followupRudraLead(leadId: string, followup_at: string): Promise<RudraDeskLead> {
  return rudraRequest(`/api/rudra/leads/${leadId}/followup`, { method: "POST", body: JSON.stringify({ followup_at }) });
}

export async function consentRudraLead(leadId: string, body: { consent: boolean; opt_out: boolean; reason?: string }): Promise<RudraDeskLead> {
  return rudraRequest(`/api/rudra/leads/${leadId}/consent`, { method: "POST", body: JSON.stringify(body) });
}

export type RudraKnowledgeArticle = {
  id: string;
  product: string;
  category: string;
  title: string;
  body: string;
  status: string;
  version: number;
  source_ref: string;
  expired: boolean;
};

export async function getRudraKnowledge(): Promise<{ articles: RudraKnowledgeArticle[]; expired_alerts: RudraKnowledgeArticle[] }> {
  return rudraRequest("/api/rudra/knowledge");
}

export async function saveRudraKnowledge(body: Record<string, unknown>): Promise<RudraKnowledgeArticle> {
  return rudraRequest("/api/rudra/knowledge", { method: "POST", body: JSON.stringify(body) });
}

export async function publishRudraKnowledge(id: string): Promise<RudraKnowledgeArticle> {
  return rudraRequest(`/api/rudra/knowledge/${id}/publish`, { method: "POST" });
}

export async function getRudraConversations(): Promise<{ conversations: { id: string; phone: string; summary: string; escalated: boolean; language: string }[]; memory: { phone: string; product_preference: string; requirements: string }[] }> {
  return rudraRequest("/api/rudra/conversations");
}

export async function postRudraChat(body: Record<string, unknown>): Promise<{ conversation_id: string; reply: string; engine: string; model_powered: boolean }> {
  return rudraRequest("/api/rudra/chat", { method: "POST", body: JSON.stringify(body) });
}

export async function getRudraTelecalling(): Promise<{
  queue: { id: string; applicant_name: string; masked_phone: string; product: string; score: string; assigned_user_id: string | null; consent: boolean; last_disposition: string; missed_callback: boolean }[];
  do_not_contact: { id: string; applicant_name: string; masked_phone: string }[];
  scripts: { id: string; product: string; title: string; body: string }[];
  callers: { id: string; name: string }[];
  alerts: { id: string; title: string }[];
  productivity: { id: string; name: string; assigned: number; dispositions: number; interested: number; conversion_percent: number }[];
  supervisor: { queue: number; do_not_contact: number; pending_callbacks: number; interested: number };
  adapter: { live: boolean; placed: boolean; reason: string };
  note: string;
}> {
  return rudraRequest("/api/rudra/telecalling");
}

export async function assignRudraCaller(leadId: string, callerUserId: string): Promise<Record<string, unknown>> {
  return rudraRequest(`/api/rudra/telecalling/${leadId}/assign`, { method: "POST", body: JSON.stringify({ caller_user_id: callerUserId }) });
}

export async function saveRudraDisposition(leadId: string, body: Record<string, unknown>): Promise<{ disposition: string; placed: boolean }> {
  return rudraRequest(`/api/rudra/telecalling/${leadId}/disposition`, { method: "POST", body: JSON.stringify(body) });
}

export async function mockRudraCall(leadId: string): Promise<{ session: string; placed: boolean }> {
  return rudraRequest(`/api/rudra/telecalling/${leadId}/mock`, { method: "POST" });
}

export async function getRudraWhatsApp(): Promise<{
  templates: { id: string; kind: string; product: string; title: string; body: string; status: string }[];
  drafts: { id: string; body: string; status: string; sent: boolean }[];
  queue: { id: string; body: string; status: string; sent: boolean }[];
  history: { id: string; body: string; status: string; copied: boolean; sent: boolean }[];
  adapter: { live: boolean; sent: boolean; reason: string };
  note: string;
}> {
  return rudraRequest("/api/rudra/whatsapp");
}

export async function draftRudraWhatsApp(body: Record<string, unknown>): Promise<{ id: string; status: string; sent: boolean }> {
  return rudraRequest("/api/rudra/whatsapp/drafts", { method: "POST", body: JSON.stringify(body) });
}

export async function reviewRudraWhatsApp(id: string, decision: string): Promise<{ id: string; status: string; sent: boolean }> {
  return rudraRequest(`/api/rudra/whatsapp/messages/${id}/review`, { method: "POST", body: JSON.stringify({ decision }) });
}

export async function copyRudraWhatsApp(id: string): Promise<{ copy_text: string; sent: boolean; manual_only: boolean }> {
  return rudraRequest(`/api/rudra/whatsapp/messages/${id}/copy`, { method: "POST" });
}

export type RudraCalcPolicy = {
  product: string;
  max_foir: number;
  max_ltv: number;
  default_rate: number;
  default_tenure: number;
  min_income: number;
  max_vehicle_age: number;
  notes: string;
  label: string;
};

export async function getRudraCalculators(): Promise<{ policies: RudraCalcPolicy[]; runs: { id: string; kind: string; product: string; outputs: Record<string, unknown> }[]; disclaimer: string }> {
  return rudraRequest("/api/rudra/calculators");
}

export async function runRudraCalculator(body: Record<string, unknown>): Promise<Record<string, unknown>> {
  return rudraRequest("/api/rudra/calculators", { method: "POST", body: JSON.stringify(body) });
}

export async function saveRudraCalcPolicy(product: string, body: Record<string, unknown>): Promise<RudraCalcPolicy> {
  return rudraRequest(`/api/rudra/calculators/policies/${product}`, { method: "PATCH", body: JSON.stringify(body) });
}

export type RudraDocJob = {
  id: string;
  product: string;
  doc_slug: string;
  file_name: string;
  status: string;
  ocr_status: string;
  extracted_fields: { pan?: string[]; aadhaar?: string[]; authenticity_verified?: boolean };
  expires_on: string | null;
  duplicate_of: string | null;
  expiry_soon: boolean;
};

export async function getRudraDocuments(product = "lap"): Promise<{
  jobs: RudraDocJob[];
  review_queue: RudraDocJob[];
  expiry_reminders: RudraDocJob[];
  checklist: { slug: string; label: string }[];
  completeness: { missing: { slug: string; label: string }[]; complete: boolean };
  ocr_available: boolean;
  note: string;
}> {
  return rudraRequest(`/api/rudra/documents?product=${encodeURIComponent(product)}`);
}

export async function uploadRudraDocument(file: File, product: string, docSlug: string): Promise<RudraDocJob> {
  const data = new FormData();
  data.append("file", file);
  data.append("product", product);
  data.append("doc_slug", docSlug);
  return rudraRequest("/api/rudra/documents", { method: "POST", body: data });
}

export async function reviewRudraDocument(id: string, status: string, notes = ""): Promise<RudraDocJob> {
  return rudraRequest(`/api/rudra/documents/${id}/review`, { method: "POST", body: JSON.stringify({ status, notes }) });
}

export type RudraLenderPolicy = {
  id: string;
  lender_name: string;
  product: string;
  min_amount: number;
  max_amount: number;
  max_ltv: number;
  max_foir: number;
  status: string;
  source_ref: string;
};

export async function getRudraLenders(): Promise<{
  policies: RudraLenderPolicy[];
  lender_master: { id: string; name: string }[];
  analytics: { lenders: { lender: string; cases: number; approval_ratio: number | null }[]; published_policies: number; note: string };
  note: string;
}> {
  return rudraRequest("/api/rudra/lenders");
}

export async function saveRudraLenderPolicy(body: Record<string, unknown>): Promise<RudraLenderPolicy> {
  return rudraRequest("/api/rudra/lenders", { method: "POST", body: JSON.stringify(body) });
}

export async function publishRudraLenderPolicy(id: string): Promise<RudraLenderPolicy> {
  return rudraRequest(`/api/rudra/lenders/${id}/publish`, { method: "POST" });
}

export async function matchRudraLenders(body: Record<string, unknown>): Promise<{
  matches: { lender_name: string; reasons: string[]; mismatches: string[] }[];
  mismatches: { lender_name: string; reasons: string[]; mismatches: string[] }[];
  disclaimer: string;
  foir_percent: number | null;
  ltv_percent: number | null;
  published_policies: number;
}> {
  return rudraRequest("/api/rudra/lenders/match", { method: "POST", body: JSON.stringify(body) });
}

export async function getRudraDirect(): Promise<{
  files: { id: string; applicant_name: string; masked_phone: string; stage: string; next_stage: string | null; consent: boolean; exception: boolean }[];
  open_leads: { id: string; applicant_name: string; masked_phone: string; started: boolean }[];
  alerts: { id: string; title: string }[];
  analytics: { files: number; disbursed: number; revenue_recorded: number; conversion_percent: number };
  note: string;
}> {
  return rudraRequest("/api/rudra/direct");
}

export async function startRudraDirect(leadId: string): Promise<{ id: string; stage: string }> {
  return rudraRequest("/api/rudra/direct", { method: "POST", body: JSON.stringify({ lead_id: leadId }) });
}

export async function advanceRudraDirect(fileId: string, body: Record<string, unknown> = {}): Promise<{ id: string; stage: string }> {
  return rudraRequest(`/api/rudra/direct/${fileId}/advance`, { method: "POST", body: JSON.stringify(body) });
}

export async function reviewRudraDirect(fileId: string, decision: string): Promise<{ id: string; human_review: string }> {
  return rudraRequest(`/api/rudra/direct/${fileId}/review`, { method: "POST", body: JSON.stringify({ decision }) });
}

export async function getRudraDsa(): Promise<{
  pending: number;
  approved: number;
  dsa_leads: number;
  dsa_cases: number;
  active_partners: number;
  inactive_partners: number;
  pending_payouts: number;
  outreach_enabled: boolean;
  note: string;
  enquiries: { id: string; full_name: string; status: string; checklist_done: number; checklist_total: number }[];
  performance: { name: string; cases: number; disbursed: number; active: boolean }[];
  commission: { estimated_payable: number; note: string };
}> {
  return rudraRequest("/api/rudra/dsa");
}

export async function getRudraOnboarding(): Promise<{
  queue: { id: string; full_name: string; status: string; checklist_done: number; ready_for_activation: boolean }[];
  note: string;
  activation_path: string;
}> {
  return rudraRequest("/api/rudra/onboarding");
}

export async function saveRudraPartnerOps(id: string, body: Record<string, unknown>): Promise<{ id: string; ready_for_activation: boolean }> {
  return rudraRequest(`/api/rudra/dsa/${id}`, { method: "PATCH", body: JSON.stringify(body) });
}

export async function requestRudraActivation(id: string): Promise<{ id: string; activation_requested: boolean }> {
  return rudraRequest(`/api/rudra/dsa/${id}/activation`, { method: "POST" });
}

export { API_URL };
