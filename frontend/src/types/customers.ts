export interface Customer {
  id: string;
  customer_id: string;
  full_name: string;
  phone: string;
  alt_phone: string | null;
  address: string;
  city: string;
  state: string;
  pin_code: string;
  preferred_language: "en" | "ta";
  status: "active" | "inactive" | "archived";
  internal_notes: string | null;
  registered_at: string;
  archived_at: string | null;
  created_at: string;
}

export interface CustomerListResponse {
  items: Customer[];
  total: number;
  skip: number;
  limit: number;
}

export interface CustomerCreatePayload {
  full_name: string;
  phone: string;
  alt_phone?: string | null;
  address: string;
  city: string;
  state: string;
  pin_code: string;
  preferred_language: "en" | "ta";
  internal_notes?: string | null;
}

export interface CustomerSummary {
  customer_id: string;
  kyc_status: string;
  document_count: number;
  photo_count: number;
  active_loan_count: number | null;
  outstanding_amount: string | null;
}
