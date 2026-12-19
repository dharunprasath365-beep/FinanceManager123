/**
 * Single API client for all server communication.
 *
 * The browser only ever calls same-origin /api/v1 paths; Next.js rewrites them
 * to the private backend. The HttpOnly session cookie is sent automatically.
 * For mutating requests the readable CSRF cookie is echoed in a header where
 * the backend validates it against the hashed CSRF token stored in the session.
 */

import type { ApiErrorBody, HealthResponse } from "@/types/api";
import type {
  Customer,
  CustomerCreatePayload,
  CustomerListResponse,
  CustomerSummary,
} from "@/types/customers";
import type {
  ConsentRecord,
  DocumentRecord,
  FaceMatchResult,
  KycRecord,
  PhotoRecord,
} from "@/types/kyc";
import type { Group, GroupMemberList, GroupSummary } from "@/types/groups";
import type {
  Loan,
  LoanCreate,
  LoanListResponse,
  LoanSchedule,
  LoanScheme,
  LoanSchemeCreate,
  LoanSchemeListResponse,
} from "@/types/loans";
import type { Ledger, Transaction, CollectionCreate } from "@/types/transactions";
import type { DashboardStats, ReportTable } from "@/types/reports";

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public details: unknown = null,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export const API_BASE = "/api/v1";

function readCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const match = document.cookie.match(new RegExp(`(?:^|;\\s*)${name}=([^;]*)`));
  return match ? decodeURIComponent(match[1]) : null;
}

export function getCsrfToken(): string | null {
  return readCookie("fm_csrf");
}

type RequestOptions = Omit<RequestInit, "body"> & { body?: unknown };

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { body, headers, method = "GET", ...rest } = options;
  const isForm = body instanceof FormData;
  const methodUpper = method.toUpperCase();
  const csrfToken = !["GET", "HEAD", "OPTIONS"].includes(methodUpper) ? getCsrfToken() : null;

  const response = await fetch(`${API_BASE}${path}`, {
    ...rest,
    method,
    credentials: "include",
    headers: {
      ...(body !== undefined && !isForm ? { "Content-Type": "application/json" } : {}),
      ...(csrfToken ? { "X-CSRF-Token": csrfToken } : {}),
      ...headers,
    },
    body: body === undefined ? undefined : isForm ? body : JSON.stringify(body),
  });

  if (!response.ok) {
    let code = "http_error";
    let message = `Request failed (${response.status})`;
    let details: unknown = null;
    try {
      const payload = (await response.json()) as ApiErrorBody;
      if (payload?.error) {
        code = payload.error.code ?? code;
        message = payload.error.message ?? message;
        details = payload.error.details ?? null;
      }
    } catch {
      // Non-JSON error response: keep the generic message.
    }
    throw new ApiError(response.status, code, message, details);
  }

  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export interface AdminUser {
  id: string;
  username: string;
  email: string;
  full_name: string;
  is_active: boolean;
  last_login_at: string | null;
}

export interface LoginPayload {
  username: string;
  password: string;
}

export interface FirstAdminRegistrationPayload {
  username: string;
  email: string;
  full_name: string;
  password: string;
}

export interface LoginResult {
  admin: AdminUser;
  csrf_token: string;
  expires_at: string;
}

export const systemApi = {
  health: () => apiRequest<HealthResponse>("/health"),
};

export const authApi = {
  me: () => apiRequest<AdminUser>("/auth/me"),
  registrationStatus: () =>
    apiRequest<{ available: boolean }>("/auth/registration-status"),
  registerFirstAdmin: (payload: FirstAdminRegistrationPayload) =>
    apiRequest<AdminUser>("/auth/register", { method: "POST", body: payload }),
  login: (payload: LoginPayload) =>
    apiRequest<LoginResult>("/auth/login", { method: "POST", body: payload }),
  logout: () => apiRequest<void>("/auth/logout", { method: "POST" }),
  changePassword: (current_password: string, new_password: string) =>
    apiRequest<void>("/auth/change-password", {
      method: "POST",
      body: { current_password, new_password },
    }),
};

export const customersApi = {
  list: (params: { search?: string; status?: string; skip?: number; limit?: number } = {}) => {
    const query = new URLSearchParams();
    Object.entries(params).forEach(([key, value]) => {
      if (value !== undefined && value !== "") query.set(key, String(value));
    });
    return apiRequest<CustomerListResponse>(`/customers?${query.toString()}`);
  },
  get: (id: string) => apiRequest<Customer>(`/customers/${id}`),
  summary: (id: string) => apiRequest<CustomerSummary>(`/customers/${id}/summary`),
  create: (payload: CustomerCreatePayload) =>
    apiRequest<Customer>("/customers", { method: "POST", body: payload }),
  update: (id: string, payload: Partial<CustomerCreatePayload>) =>
    apiRequest<Customer>(`/customers/${id}`, { method: "PATCH", body: payload }),
  archive: (id: string, reason?: string) =>
    apiRequest<Customer>(`/customers/${id}/archive${reason ? `?reason=${encodeURIComponent(reason)}` : ""}`, {
      method: "POST",
    }),
};

export const documentsApi = {
  list: (customerId: string) =>
    apiRequest<DocumentRecord[]>(`/customers/${customerId}/documents`),
  upload: (customerId: string, payload: {
    document_type: string;
    document_number_last4?: string;
    front: File;
    back?: File | null;
  }) => {
    const form = new FormData();
    form.set("document_type", payload.document_type);
    if (payload.document_number_last4) form.set("document_number_last4", payload.document_number_last4);
    form.set("front", payload.front);
    if (payload.back) form.set("back", payload.back);
    return apiRequest<DocumentRecord>(`/customers/${customerId}/documents`, {
      method: "POST",
      body: form,
    });
  },
  contentUrl: (customerId: string, documentId: string, side: "front" | "back" = "front") =>
    `${API_BASE}/customers/${customerId}/documents/${documentId}/content?side=${side}`,
};

export const photosApi = {
  list: (customerId: string) => apiRequest<PhotoRecord[]>(`/customers/${customerId}/photos`),
  upload: (customerId: string, payload: { file: File; capturedAt: string; consentId?: string }) => {
    const form = new FormData();
    form.set("captured_at", payload.capturedAt);
    if (payload.consentId) form.set("consent_id", payload.consentId);
    form.set("photo", payload.file);
    return apiRequest<PhotoRecord>(`/customers/${customerId}/photos`, { method: "POST", body: form });
  },
  contentUrl: (customerId: string, photoId: string) =>
    `${API_BASE}/customers/${customerId}/photos/${photoId}/content`,
};

export const kycApi = {
  consents: (customerId: string) =>
    apiRequest<ConsentRecord[]>(`/customers/${customerId}/kyc/consents`),
  current: (customerId: string) => apiRequest<KycRecord | null>(`/customers/${customerId}/kyc`),
  attempts: (customerId: string) =>
    apiRequest<{ items: KycRecord[]; total: number }>(`/customers/${customerId}/kyc/attempts`),
  consent: (customerId: string, consent_type: "photo_capture" | "face_comparison", confirmed: boolean) =>
    apiRequest<ConsentRecord>(`/customers/${customerId}/kyc/consent`, {
      method: "POST",
      body: { consent_type, confirmed },
    }),
  submit: (customerId: string, document_id: string, photo_id: string) =>
    apiRequest<KycRecord>(`/customers/${customerId}/kyc/submit`, {
      method: "POST",
      body: { document_id, photo_id },
    }),
  match: (verificationId: string) =>
    apiRequest<FaceMatchResult>(`/kyc/${verificationId}/match`, { method: "POST" }),
  decide: (verificationId: string, decision: string, reason?: string) =>
    apiRequest<KycRecord>(`/kyc/${verificationId}/decision`, {
      method: "POST",
      body: { decision, reason },
    }),
};

export const groupsApi = {
  list: (search = "") =>
    apiRequest<{ items: Group[]; total: number }>(`/groups?search=${encodeURIComponent(search)}`),
  get: (id: string) => apiRequest<Group>(`/groups/${id}`),
  summary: (id: string) => apiRequest<GroupSummary>(`/groups/${id}/summary`),
  create: (payload: {
    name: string;
    created_date: string;
    capacity_min: number;
    capacity_max: number;
    notes?: string | null;
  }) => apiRequest<Group>("/groups", { method: "POST", body: payload }),
  members: (id: string, activeOnly = true) =>
    apiRequest<GroupMemberList>(`/groups/${id}/members?active_only=${activeOnly}`),
  addMember: (id: string, customer_id: string) =>
    apiRequest<unknown>(`/groups/${id}/members`, { method: "POST", body: { customer_id } }),
  removeMember: (id: string, customerId: string) =>
    apiRequest<unknown>(`/groups/${id}/members/${customerId}/remove`, { method: "POST" }),
};

export const loanSchemesApi = {
  list: (params: { search?: string; status?: string } = {}) => {
    const query = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => { if (v) query.set(k, String(v)); });
    return apiRequest<LoanSchemeListResponse>(`/loan-schemes?${query.toString()}`);
  },
  get: (id: string) => apiRequest<LoanScheme>(`/loan-schemes/${id}`),
  create: (payload: LoanSchemeCreate) => apiRequest<LoanScheme>("/loan-schemes", { method: "POST", body: payload }),
  update: (id: string, payload: Partial<LoanSchemeCreate> & { status?: string }) =>
    apiRequest<LoanScheme>(`/loan-schemes/${id}`, { method: "PATCH", body: payload }),
};

export const loansApi = {
  list: (params: { search?: string; customer_id?: string; group_id?: string; scheme_id?: string; status?: string; skip?: number; limit?: number } = {}) => {
    const query = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => { if (v !== undefined && v !== "") query.set(k, String(v)); });
    return apiRequest<LoanListResponse>(`/loans?${query.toString()}`);
  },
  get: (id: string) => apiRequest<Loan>(`/loans/${id}`),
  schedule: (id: string) => apiRequest<LoanSchedule>(`/loans/${id}/schedule`),
  create: (payload: LoanCreate) => apiRequest<Loan>("/loans", { method: "POST", body: payload }),
};

export const collectionsApi = {
  collect: (loanId: string, payload: CollectionCreate) =>
    apiRequest<Transaction>(`/loans/${loanId}/collections`, { method: "POST", body: payload }),
  advance: (loanId: string, payload: { amount: string; payment_date: string; reference?: string | null; notes?: string | null }) =>
    apiRequest<Transaction>(`/loans/${loanId}/advance`, { method: "POST", body: payload }),
  applyAdvance: (loanId: string, payment_date: string) =>
    apiRequest<Transaction>(`/loans/${loanId}/apply-advance`, { method: "POST", body: { payment_date } }),
  loanLedger: (loanId: string) => apiRequest<Ledger>(`/loans/${loanId}/ledger`),
  customerLedger: (customerId: string) => apiRequest<Ledger>(`/customers/${customerId}/ledger`),
  overdue: (loanId: string, as_of: string) => apiRequest<{ installment_number: number; due_date: string; outstanding_amount: string }[]>(`/loans/${loanId}/overdue?as_of=${as_of}`),
};

export const dashboardApi = {
  get: (as_of?: string) => apiRequest<DashboardStats>(`/dashboard${as_of ? `?as_of=${as_of}` : ""}`),
};

export const reportsApi = {
  loanPortfolio: () => apiRequest<ReportTable>("/reports/loan-portfolio"),
  collections: (start: string, end: string) => apiRequest<ReportTable>(`/reports/collections?start=${start}&end=${end}`),
  overdue: (as_of?: string) => apiRequest<ReportTable>(`/reports/overdue${as_of ? `?as_of=${as_of}` : ""}`),
  customerLoans: (customerId: string) => apiRequest<ReportTable>(`/reports/customers/${customerId}/loans`),
  exportUrl: (path: string, format: "pdf" | "excel", params: Record<string, string> = {}) => {
    const q = new URLSearchParams({ ...params, format });
    return `${API_BASE}${path}?${q.toString()}`;
  },
};

export const api = systemApi;
