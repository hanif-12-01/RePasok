// Tipe kontrak API v1 yang dipakai antarmuka web.

export interface ApiErrorPayload {
  code: string;
  message: string;
  trace_id: string;
}

export type Role = "DISTRIBUTOR" | "STORE";

export interface Me {
  user_id: string;
  role: Role;
  store_id: string | null;
  distributor_id: string;
  csrf_token: string;
}

export interface StockItem {
  id: string;
  store_id: string;
  sku: string;
  available: number;
  capacity: number;
  daily_demand: number;
  unit: string;
  measured_at: string;
  revision: number;
  is_fresh: boolean;
}

export interface Slot {
  id: string;
  distributor_id?: string;
  route_id: string;
  service: string;
  eta_date: string;
  cutoff_at: string;
  cost_idr: number;
  revision: number;
}

/** Baris GET /slots; order_id null berarti slot masih kosong. */
export interface SlotListItem extends Slot {
  order_id: string | null;
}

export interface StoreItem {
  store_id: string;
}

export const ORDER_STATUSES =["ALLOCATED", "PAID", "LABELED", "LOADED"] as const;
export type OrderStatus = (typeof ORDER_STATUSES)[number];

export interface Order {
  id: string;
  store_id: string;
  sku: string;
  qty: number;
  unit: string;
  status: OrderStatus;
  revision: number;
  opt_in: boolean;
  earliest: string;
  latest: string;
  slot: Slot;
}

export interface ItemList<T> {
  items: T[];
}

export type AnalysisStatus =
  | "QUEUED"
  | "RUNNING"
  | "WAITING_INPUT"
  | "COMPLETED"
  | "CLOSED"
  | "INCOMPLETE"
  | "FAILED"
  | "CANCELLED";

export interface ToolLogEntry {
  seq: number;
  tool: string;
  result_code: string;
  occurred_at: string;
}

export interface AnalysisStatusPayload {
  job_id: string;
  order_id: string;
  status: AnalysisStatus;
  stage?: string | null;
  tools: ToolLogEntry[];
  reason_code?: string | null;
  proposal_id?: string | null;
  proposal_state?: string | null;
}
