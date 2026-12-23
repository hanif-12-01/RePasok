// Tipe kontrak antarmuka awal — selaras dengan Draf Teknis 0.1 hlm. 6–9.

export type SwapClass = "PASS" | "FRAGILE" | "FAIL";

export type ProposalState =
  | "DRAFT"
  | "PENDING"
  | "READY"
  | "COMMITTED"
  | "REJECTED"
  | "EXPIRED"
  | "STALE";

export type DecisionChoice = "APPROVE" | "REJECT";

export interface ApiErrorPayload {
  code: string;
  message: string;
  trace_id: string;
}

export interface AnalysisStatusPayload {
  job_id: string;
  status: string;
  stage?: string | null;
  tools: Array<Record<string, unknown>>;
  reason_code?: string | null;
  proposal_id?: string | null;
}

export interface ProposalSummaryPayload {
  proposal_id: string;
  revision: number;
  state: ProposalState;
  expires_at?: string | null;
  my_impact: Record<string, unknown>;
}
