/** Money is always a 2-decimal string; never a JS number/float. */

export type InterestMethod = "flat" | "reducing_balance";
export type AllocationPolicy = "oldest_first" | "current_first" | "future_allocate" | "manual";

export interface LoanScheme {
  id: string;
  scheme_id: string;
  name: string;
  description: string | null;
  interest_method: InterestMethod;
  weekly_interest_rate: string; // percent per week, 4dp string
  duration_weeks: number;
  min_amount: string | null;
  max_amount: string | null;
  allocation_policy: AllocationPolicy;
  late_fee_enabled: boolean;
  late_fee_amount: string | null;
  grace_period_days: number;
  status: "active" | "inactive";
  created_at: string;
}

export interface LoanSchemeCreate {
  name: string;
  description?: string | null;
  interest_method: InterestMethod;
  weekly_interest_rate: string;
  duration_weeks: number;
  min_amount?: string | null;
  max_amount?: string | null;
  allocation_policy: AllocationPolicy;
  late_fee_enabled: boolean;
  late_fee_amount?: string | null;
  grace_period_days: number;
}

export interface Loan {
  id: string;
  loan_id: string;
  customer_id: string;
  group_id: string | null;
  scheme_id: string;
  principal_amount: string;
  interest_method: InterestMethod;
  weekly_interest_rate: string;
  duration_weeks: number;
  allocation_policy: AllocationPolicy;
  total_interest: string;
  total_payable: string;
  amount_paid: string;
  outstanding_amount: string;
  advance_balance: string;
  disbursement_date: string;
  status: string;
  notes: string | null;
  created_at: string;
}

export interface LoanInstallment {
  id: string;
  loan_id: string;
  installment_number: number;
  due_date: string;
  principal_amount: string;
  interest_amount: string;
  total_amount: string;
  paid_amount: string;
  outstanding_amount: string;
  status: string;
}

export interface LoanSchedule {
  loan_id: string;
  duration_weeks: number;
  total_payable: string;
  installments: LoanInstallment[];
}

export interface LoanCreate {
  customer_id: string;
  scheme_id: string;
  principal_amount: string;
  group_id?: string | null;
  duration_weeks?: number | null;
  disbursement_date: string;
  notes?: string | null;
}

export interface LoanListResponse {
  items: Loan[];
  total: number;
  skip: number;
  limit: number;
}

export interface LoanSchemeListResponse {
  items: LoanScheme[];
  total: number;
}
