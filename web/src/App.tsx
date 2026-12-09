import { useState } from "react";
import { api, type Run } from "./api";
import RunView from "./RunView";
import { SAMPLES } from "./samples";

export default function App() {
  const [text, setText] = useState(SAMPLES["Cash dividend"]);
  const [run, setRun] = useState<Run | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit() {
    setLoading(true);
    setError(null);
    try {
      setRun(await api.createRun(text));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  async function decide(approved: boolean, reviewer: string, comment: string) {
    if (!run) return;
    try {
      setRun(await api.decide(run.run_id, approved, reviewer, comment));
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <main>
      <h1>Corporate Actions Agent</h1>
      <p className="lede">Paste a corporate-action notice. The agent extracts it, checks it against the shareholder registry, computes entitlements and waits for your approval.</p>
      <div className="samples">
        {Object.keys(SAMPLES).map((name) => (
          <button key={name} className="secondary" onClick={() => setText(SAMPLES[name])}>{name}</button>
        ))}
      </div>
      <label htmlFor="notice">Notice text</label>
      <textarea id="notice" rows={6} value={text} onChange={(e) => setText(e.target.value)} />
      <button onClick={submit} disabled={loading || text.trim().length < 20}>{loading ? "Running…" : "Run agent"}</button>
      {error && <p role="alert" className="error">{error}</p>}
      {run && <RunView key={run.run_id + run.status} run={run} onDecide={decide} />}
    </main>
  );
}
