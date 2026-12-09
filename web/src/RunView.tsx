import { useState } from "react";
import type { Run } from "./api";

const STATUS_LABEL: Record<Run["status"], string> = {
  running: "Running",
  awaiting_approval: "Awaiting approval",
  approved: "Approved",
  rejected: "Rejected",
  needs_review: "Needs manual review",
};

interface Props {
  run: Run;
  onDecide: (approved: boolean, reviewer: string, comment: string) => Promise<void>;
}

export default function RunView({ run, onDecide }: Props) {
  const [reviewer, setReviewer] = useState("");
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);
  const canDecide = run.status === "awaiting_approval" && reviewer.trim().length > 0 && !busy;

  async function decide(approved: boolean) {
    setBusy(true);
    try {
      await onDecide(approved, reviewer.trim(), comment.trim());
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-label="Agent result">
      <p>
        Status: <span className={`badge ${run.status}`} data-testid="status">{STATUS_LABEL[run.status]}</span>
      </p>
      <ol className="steps" aria-label="Agent steps">
        {run.steps.map((s, i) => (
          <li key={`${s}-${i}`}>{s.replaceAll("_", " ")}</li>
        ))}
      </ol>

      {run.problems.length > 0 && (
        <div role="alert" className="problems">
          <strong>Checks flagged:</strong>
          <ul>
            {run.problems.map((p) => (
              <li key={p}>{p}</li>
            ))}
          </ul>
        </div>
      )}

      {run.notice && (
        <table className="fields" aria-label="Extracted fields">
          <tbody>
            {Object.entries(run.notice)
              .filter(([, v]) => v !== null)
              .map(([k, v]) => (
                <tr key={k}>
                  <th>{k.replaceAll("_", " ")}</th>
                  <td>{String(v)}</td>
                </tr>
              ))}
          </tbody>
        </table>
      )}

      {run.summary && (
        <p data-testid="summary">
          {run.summary.holders} holders · {run.summary.total_shares.toLocaleString()} shares
          {Number(run.summary.total_cash) > 0 && <> · total cash {Number(run.summary.total_cash).toLocaleString(undefined, { minimumFractionDigits: 2 })}</>}
          {run.summary.total_new_shares > 0 && <> · {run.summary.total_new_shares.toLocaleString()} new shares</>}
          {run.summary.fractional_holders > 0 && <> · {run.summary.fractional_holders} with fractional shares</>}
        </p>
      )}

      {run.entitlements.length > 0 && (
        <details>
          <summary>Entitlements ({run.entitlements.length})</summary>
          <table className="ents">
            <thead>
              <tr><th>Holder</th><th>Shares</th><th>Cash</th><th>New shares</th><th>Flags</th></tr>
            </thead>
            <tbody>
              {run.entitlements.map((e) => (
                <tr key={e.holder_id}>
                  <td>{e.name}</td><td>{e.shares_held}</td><td>{e.cash_amount}</td>
                  <td>{e.new_shares ?? "–"}</td><td>{e.flags.join(", ")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      )}

      {run.status === "awaiting_approval" && (
        <fieldset className="review">
          <legend>Human review</legend>
          <label>
            Reviewer name
            <input value={reviewer} onChange={(e) => setReviewer(e.target.value)} />
          </label>
          <label>
            Comment (optional)
            <input value={comment} onChange={(e) => setComment(e.target.value)} />
          </label>
          <button disabled={!canDecide} onClick={() => decide(true)}>Approve</button>
          <button disabled={!canDecide} onClick={() => decide(false)} className="secondary">Reject</button>
        </fieldset>
      )}

      {run.communication && (
        <div>
          <h3>Holder notice draft</h3>
          <pre data-testid="communication">{run.communication}</pre>
        </div>
      )}
    </section>
  );
}
