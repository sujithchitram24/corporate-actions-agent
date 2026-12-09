export type Status = "running" | "awaiting_approval" | "approved" | "rejected" | "needs_review";

export interface Entitlement {
  holder_id: number;
  name: string;
  shares_held: number;
  cash_amount: string;
  new_shares: number | null;
  fractional_shares: string;
  flags: string[];
}

export interface Run {
  run_id: string;
  status: Status;
  notice: Record<string, string | number | null> | null;
  security: { ticker: string; issuer_name: string; currency: string } | null;
  summary: { holders: number; total_shares: number; total_cash: string; total_new_shares: number; fractional_holders: number } | null;
  entitlements: Entitlement[];
  problems: string[];
  steps: string[];
  parse_attempts: number;
  reviewer: string | null;
  review_comment: string | null;
  communication: string | null;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, { headers: { "Content-Type": "application/json" }, ...init });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    const detail = typeof body.detail === "string" ? body.detail : `Request failed (${res.status})`;
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  createRun: (notice_text: string) => request<Run>("/api/runs", { method: "POST", body: JSON.stringify({ notice_text }) }),
  decide: (runId: string, approved: boolean, reviewer: string, comment: string) =>
    request<Run>(`/api/runs/${runId}/decision`, {
      method: "POST",
      body: JSON.stringify({ approved, reviewer, comment: comment || null }),
    }),
};
