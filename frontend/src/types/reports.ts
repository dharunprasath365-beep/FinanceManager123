export interface DashboardStats {
  as_of: string;
  customers: { total: number; active: number; archived: number; kyc_verified: number };
  groups: { total: number; active_members: number };
  schemes: { total: number; active: number };
  loans: {
    active: number; closed: number; total_principal: string; total_interest: string; total_payable: string;
    amount_paid: string; outstanding: string; advance_balance: string;
  };
  collections: { total_collected: string; total_advances: string; payment_count: number; transaction_count: number };
  overdue: { count: number; amount: string };
}

export interface ReportTable {
  headers: string[];
  rows: (string | number)[][];
  total: number;
  [k: string]: unknown;
}
