import { useEffect, useState } from "react";
import { api, pct, pretty, type Meta, type Sealed, type Verify } from "../api";
import { KindPill } from "../components/Prob";

function Analysis({ a }: { a: any }) {
  return (
    <div className="small" style={{ marginTop: 8 }}>
      <div>Right: {a.predicted_correctly.join(", ") || "none"} · Wrong: {a.predicted_incorrectly.join(", ") || "none"}</div>
      {a.unanswered_variables_at_seal_time?.length > 0 && <div className="muted">Unanswered at seal time: {a.unanswered_variables_at_seal_time.map((u: any) => pretty(u.key)).join(", ")}</div>}
      {a.behavioral_assumptions_inaccurate?.map((b: any, i: number) => <div key={i} className="muted">Behavioral assumption off: {b.character} ({b.profile.primary})</div>)}
      {a.relevant_historical_comparisons?.length > 0 && <div className="muted">Relevant history: {a.relevant_historical_comparisons.map((h: any) => h.title).join("; ")}</div>}
      {a.misleading_historical_comparisons?.length > 0 && <div className="muted">Misleading history: {a.misleading_historical_comparisons.map((h: any) => h.title).join("; ")}</div>}
    </div>
  );
}

function Row({ s, meta, reload }: { s: Sealed; meta: Meta; reload: () => void }) {
  const [v, setV] = useState<Verify | null>(null);
  const [actual, setActual] = useState("");
  const [analysis, setAnalysis] = useState<any>(null);
  const [err, setErr] = useState("");
  const options: { key: string; label: string }[] = s.kind === "forecast" ? (meta.categories[s.category]?.outcomes ?? []) : (s.payload.public?.options ?? []);
  const top = s.kind === "forecast" ? s.payload.prediction?.most_probable : null;

  useEffect(() => { if (s.outcome) api.analysis(s.id).then(setAnalysis).catch(() => {}); }, [s.id, s.outcome]);

  const record = async () => {
    try { await api.recordOutcome(s.id, actual); reload(); } catch (e: any) { setErr(e.message); }
  };
  return (
    <div className="card">
      <div className="between"><h3>#{s.id} {s.title}</h3><span className={`pill ${s.status === "resolved" ? "higher" : s.status === "open" ? "moderate" : "low"}`}>{pretty(s.status)}</span></div>
      <div className="small muted">{s.kind} · {s.category} · sealed {s.sealed_at} · verify by {s.expires_at}{s.blind ? " · blind" : ""}</div>
      {s.hidden ? <p className="small">🔒 Prediction hidden until you record your decision.</p> : top && (
        <p className="small">Predicted: <b>{top.label}</b> {pct(top.probability)} <KindPill kind={top.probability_kind} /></p>
      )}
      {!s.hidden && s.kind === "self" && s.payload.prediction && (
        <p className="small">Predicted: <b>{s.payload.prediction.label}</b> {pct(s.payload.prediction.probability)} <KindPill kind={s.payload.prediction.probability_kind} /></p>
      )}
      <div className="hash">sha256 {s.hash}</div>
      {s.outcome ? (
        <p className="small">Actual: <b>{pretty(s.outcome.actual_key)}</b> (recorded {s.outcome.recorded_at})
          {top && <span className={top.key === s.outcome.actual_key ? "ok" : "bad"}> · {top.key === s.outcome.actual_key ? "correct" : "incorrect"}</span>}</p>
      ) : (
        <div className="row">
          <select value={actual} onChange={e => setActual(e.target.value)} style={{ maxWidth: 280 }}>
            <option value="">What actually happened?</option>
            {options.map(o => <option key={o.key} value={o.key}>{o.label}</option>)}
          </select>
          <button className="btn small" disabled={!actual} onClick={record}>Record outcome</button>
        </div>
      )}
      <div className="row">
        <button className="btn ghost small" onClick={() => api.verify(s.id).then(setV)}>Verify seal</button>
        {v && <span className={`small ${v.valid ? "ok" : "bad"}`}>{v.verdict}</span>}
      </div>
      {analysis && <Analysis a={analysis} />}
      {err && <p className="err">{err}</p>}
    </div>
  );
}

export default function SealedScreen({ meta }: { meta: Meta }) {
  const [list, setList] = useState<Sealed[]>([]);
  const [chain, setChain] = useState<{ records: number; valid: boolean } | null>(null);
  const load = () => { api.sealed().then(setList); api.chain().then(setChain); };
  useEffect(() => { load(); }, []);
  return (
    <div>
      <div className="card">
        <h2>Sealed predictions</h2>
        <p className="muted small">Each record is SHA-256 hashed with a random 256-bit nonce, its timestamp, and the previous record's hash.
          Records cannot be edited or deleted, so wrong predictions stay visible.</p>
        {chain && <p className={`small ${chain.valid ? "ok" : "bad"}`}>Hash chain over {chain.records} record(s): {chain.valid ? "intact" : "BROKEN"}</p>}
      </div>
      {list.length === 0 && <p className="muted">Nothing sealed yet. Seal a prediction from the Predict or Predict Yourself screens.</p>}
      {list.map(s => <Row key={s.id} s={s} meta={meta} reload={load} />)}
    </div>
  );
}
