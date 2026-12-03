export interface Transaction {
  id: string;
  transaction_id: string;
  customer_id: string;
  loan_id: string | null;
  group_id: string | null;
  type: string;
  amount: string;
  payment_date: string;
  reference: string | null;
  notes: string | null;
  created_at: string;
}

export interface Ledger {
  customer_id: string | null;
  loan_id: string | null;
  items: Transaction[];
  total: number;
  total_collected: string;
  advance_balance?: string | null;
  amount_paid?: string | null;
  outstanding_amount?: string | null;
}

export interface CollectionCreate {
  amount: string;
  payment_date: string;
  reference?: string | null;
  notes?: string | null;
  allocation_policy?: string | null;
  allocations?: { installment_id: string; amount: string }[];
}
