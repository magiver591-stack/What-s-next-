import { useEffect, useState } from "react";
import { api, pct, pretty, type Character, type Forecast, type ForecastReq, type Meta } from "../api";
import { Bar, KindPill, Prob } from "../components/Prob";

export function StageBuilder({ stages, vocab, onChange }: { stages: string[]; vocab: string[]; onChange: (s: string[]) => void }) {
  return (
    <div>
      <div className="seq" style={{ minHeight: 30 }}>
        {stages.length === 0 && <span className="muted small">Tap stages below, in the order they happened.</span>}
        {stages.map((s, i) => (
          <span key={i} className="row" style={{ gap: 4 }}>
            {i > 0 && <span className="arrow">→</span>}
            <span className="step" title="Remove" onClick={() => onChange(stages.filter((_, j) => j !== i))}>{pretty(s)} ✕</span>
          </span>
        ))}
      </div>
      <div className="chips" style={{ marginTop: 8 }}>
        {vocab.map(v => <button key={v} className="chip" onClick={() => onChange([...stages, v])}>+ {pretty(v)}</button>)}
      </div>
    </div>
  );
}

export default function Predict({ meta }: { meta: Meta }) {
  const [chars, setChars] = useState<Character[]>([]);
  const [form, setForm] = useState<ForecastReq>({
    question: "Will the camera company survive the shift to smartphones?", category: "business",
    stages: ["market_leadership", "disruptive_technology_emerges", "core_business_protected"],
    character_ids: [], known_variables: {}, horizon: "next_month",
  });
  const [res, setRes] = useState<Forecast | null>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [sealMsg, setSealMsg] = useState("");
  const [expires, setExpires] = useState("");
  const cat = meta.categories[form.category];

  useEffect(() => { api.characters().then(setChars).catch(() => {}); }, []);

  const run = async (f: ForecastReq = form) => {
    setBusy(true); setErr(""); setSealMsg("");
    try { setRes(await api.forecast(f)); } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };
  const update = (patch: Partial<ForecastReq>, rerun = false) => {
    const f = { ...form, ...patch };
    setForm(f);
    if (rerun) run(f);
  };
  const seal = async () => {
    try {
      const s = await api.seal({ ...form, title: form.question, expires_at: expires ? new Date(expires).toISOString() : undefined });
      setSealMsg(`Sealed #${s.id} at ${s.sealed_at} · SHA-256 ${s.hash.slice(0, 16)}… · verify by ${s.expires_at}`);
    } catch (e: any) { setErr(e.message); }
  };

  return (
    <div className="grid">
      <div>
        <div className="card">
          <h2>Situation</h2>
          <label className="f">What do you want to predict?</label>
          <textarea value={form.question} onChange={e => update({ question: e.target.value })} />
          <label className="f">Category</label>
          <select value={form.category} onChange={e => update({ category: e.target.value, stages: [], known_variables: {} })}>
            {Object.entries(meta.categories).map(([k, c]) => <option key={k} value={k}>{c.label}</option>)}
          </select>
          <label className="f">What has happened so far (ordered sequence)</label>
          <StageBuilder stages={form.stages} vocab={cat.stages} onChange={s => update({ stages: s })} />
          <label className="f">People involved (behavioral engine)</label>
          <div className="chips">
            {chars.map(c => {
              const on = form.character_ids.includes(c.id);
              return (
                <button key={c.id} className={`chip ${on ? "on" : ""}`}
                  onClick={() => update({ character_ids: on ? form.character_ids.filter(x => x !== c.id) : [...form.character_ids, c.id] })}>
                  {c.name} · {c.behavior_profile.primary}
                </button>
              );
            })}
          </div>
          <label className="f">Horizon</label>
          <select value={form.horizon} onChange={e => update({ horizon: e.target.value })}>
            {meta.horizons.map(h => <option key={h} value={h}>{pretty(h)}</option>)}
          </select>
          <button className="btn" disabled={busy || form.question.trim().length < 3} onClick={() => run()}>{busy ? "Running engines…" : "Predict"}</button>
          {err && <p className="err">{err}</p>}
        </div>
        <div className="card">
          <h2>What you know</h2>
          <p className="muted small">Answer only what you actually know. Unknowns stay unknown and widen uncertainty.</p>
          {cat.variables.map(v => (
            <div key={v.key}>
              <label className="f">{v.question}</label>
              <select value={form.known_variables[v.key] ?? ""} onChange={e => {
                const kv = { ...form.known_variables };
                if (e.target.value) kv[v.key] = e.target.value; else delete kv[v.key];
                update({ known_variables: kv }, !!res);
              }}>
                <option value="">Unknown</option>
                {v.answers.map(a => <option key={a} value={a}>{pretty(a)}</option>)}
              </select>
            </div>
          ))}
        </div>
      </div>

      <div>
        {!res && <div className="card"><p className="muted">Run a prediction to see three outcomes, the engines competing, and what would change the result.</p></div>}
        {res && (
          <>
            <div className="card">
              <div className="between"><h2>Prediction</h2><span className={`pill ${res.confidence.level}`}>confidence: {res.confidence.level}</span></div>
              <div className="grid2">
                {(["most_probable", "alternative", "unexpected_but_plausible"] as const).map(role => {
                  const p = res.prediction[role];
                  return (
                    <div key={role} className={`pick ${role}`}>
                      <div className="muted small">{pretty(role)}</div>
                      <h3>{p.label}</h3>
                      <Prob p={p.probability} kind={p.probability_kind} />
                      <Bar p={p.probability} />
                      <p className="small muted">{p.explanation}</p>
                      {p.plausible === false && <p className="small err">Below the plausibility floor.</p>}
                    </div>
                  );
                })}
              </div>
              <p className="small muted">
                {res.confidence.engines_active} engine(s) active, {res.confidence.engines_agreeing_on_top} agree on the top outcome.
                Unknowns reduced confidence by {pct(res.unknown_variables.confidence_reduction)}. "Something not modeled": {pct(res.distribution.other)}.
              </p>
              {res.calibration_note && <p className="small"><KindPill kind={res.calibration_note.probability_kind} /> {res.calibration_note.text}</p>}
              <div className="row">
                <input type="datetime-local" value={expires} onChange={e => setExpires(e.target.value)} style={{ maxWidth: 240 }} title="When should the outcome be verified?" />
                <button className="btn" onClick={seal}>Seal this prediction</button>
              </div>
              {sealMsg && <p className="small ok">{sealMsg}</p>}
              <p className="disclaimer">{res.disclaimer}</p>
            </div>

            <div className="card">
              <h2>What would change this?</h2>
              {(res.what_would_change ?? []).length === 0 && <p className="muted">No single small change moves this prediction much.</p>}
              {(res.what_would_change ?? []).map((c, i) => (
                <div key={i} className="pick" style={{ marginBottom: 8 }}>
                  <div className="between"><span className={`pill ${c.change_type}`}>{pretty(c.change_type)}</span>
                    {c.flips_most_probable && <span className="pill moderate">flips the top outcome</span>}</div>
                  <p style={{ margin: "8px 0" }}>{c.description}</p>
                  <div className="small muted">Recalculated: <b>{c.recalculated.label}</b> {pct(c.recalculated.probability)} <KindPill kind={c.recalculated.probability_kind} /></div>
                  {"variable" in c.change && (
                    <button className="btn ghost small" onClick={() => update({ known_variables: { ...form.known_variables, [c.change.variable]: c.change.answer } }, true)}>Apply this</button>
                  )}
                  {"add_stage" in c.change && (
                    <button className="btn ghost small" onClick={() => update({ stages: [...form.stages, c.change.add_stage] }, true)}>Add this stage</button>
                  )}
                </div>
              ))}
            </div>

            <div className="card">
              <h2>Engine vs Engine</h2>
              <div className="scroll"><table>
                <thead><tr><th>Engine</th>{res.outcomes.map(o => <th key={o.key}>{o.label}</th>)}<th>Kind</th></tr></thead>
                <tbody>
                  {Object.values(res.engines).map(e => (
                    <tr key={e.engine}>
                      <td><b>{e.engine}</b>{e.abstained && <div className="small muted">abstained: {e.reason}</div>}</td>
                      {res.outcomes.map(o => <td key={o.key} style={{ color: e.top === o.key && !e.abstained ? "var(--cyan)" : undefined }}>{pct(e.distribution[o.key])}</td>)}
                      <td><KindPill kind={e.probability_kind} /></td>
                    </tr>
                  ))}
                </tbody>
              </table></div>
              <p className="small muted">The combined engine is not assumed to be best; every engine is scored separately in the Accuracy dashboard.</p>
            </div>

            <div className="card">
              <h2>Unknown variables</h2>
              {res.unknown_variables.missing.length === 0 && <p className="muted">No high-impact unknowns left.</p>}
              <ul>
                {res.unknown_variables.missing.map(m => (
                  <li key={m.key}><b>{m.question}</b> <span className="muted small">(impact {m.impact})</span><div className="small muted">{m.why}</div></li>
                ))}
              </ul>
              {res.unknown_variables.known_facts.length > 0 && (
                <p className="small">Known (you stated): {res.unknown_variables.known_facts.map(k => `${pretty(k.key)} = ${pretty(k.answer ?? "")}`).join(", ")}</p>
              )}
              <details><summary>Assumptions</summary><ul>{res.unknown_variables.assumptions.map(a => <li key={a}>{a}</li>)}</ul></details>
            </div>

            <div className="card">
              <h2>History Loop</h2>
              <p className="small muted">{meta.history_dataset.status}. Matching compares ordered sequences, not keywords.</p>
              {res.engines.historical.abstained && <p className="muted">{res.engines.historical.reason}</p>}
              {(res.engines.historical.details.matches ?? []).map((m: any) => (
                <div key={m.case_id} className="pick" style={{ marginBottom: 8 }}>
                  <div className="between"><b>{m.title}</b><span className="muted small">similarity {m.similarity.toFixed(2)}</span></div>
                  <div className="small">Outcome: <b>{pretty(m.outcome)}</b></div>
                  <div className="seq small" style={{ margin: "6px 0" }}>{m.stages.map((s: string, i: number) => <span key={i} className="muted">{i ? "→ " : ""}{pretty(s)}</span>)}</div>
                  <div className="small muted">{m.summary}</div>
                  <div className="small">{m.sources.map((s: any) => <a key={s.url} href={s.url} target="_blank" rel="noreferrer">{s.title}</a>)}</div>
                </div>
              ))}
              {(res.engines.historical.details.contradicting_cases ?? []).length > 0 && (
                <p className="small" style={{ color: "var(--amber)" }}>Contradicting cases: {res.engines.historical.details.contradicting_cases.map((c: any) => c.title).join("; ")} — similar paths, different endings.</p>
              )}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
