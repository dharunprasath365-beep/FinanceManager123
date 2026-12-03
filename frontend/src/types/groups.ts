import type { Customer } from "@/types/customers";

export interface Group {
  id: string;
  group_id: string;
  name: string;
  created_date: string;
  status: "active" | "inactive";
  capacity_min: number;
  capacity_max: number;
  notes: string | null;
  created_at: string;
}

export interface GroupMember {
  id: string;
  group_id: string;
  customer_id: string;
  joined_at: string;
  left_at: string | null;
  is_active: boolean;
  notes: string | null;
}

export interface GroupMemberList {
  items: GroupMember[];
  total: number;
  customers: Record<string, Customer>;
}

export interface GroupSummary {
  group_id: string;
  name: string;
  active_members: number;
  historical_members: number;
  capacity_max: number;
  active_loan_count: number | null;
  outstanding_amount: string | null;
}
