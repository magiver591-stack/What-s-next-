import { useEffect, useState } from "react";
import { api, pct, type Character, type Sealed } from "../api";
import { KindPill } from "../components/Prob";

const KINDS = ["", "routine", "new", "social", "solitary", "cautious", "bold", "indulgent", "disciplined"];
type Opt = { label: string; kind: string };

export default function PredictYourself() {
  const [chars, setChars] = useState<Character[]>([]);
  const [question, setQuestion] = useState("Will I go to the gym after work tonight?");
  const [options, setOptions] = useState<Opt[]>([{ label: "Go to the gym", kind: "disciplined" }, { label: "Stay home and watch TV", kind: "indulgent" }]);
  const [characterId, setCharacterId] = useState<number | "">("");
  const [state, setState] = useState<{ stress: string; energy: string; mood: string }>({ stress: "", energy: "", mood: "" });
  const [blind, setBlind] = useState(true);
  const [sealed, setSealed] = useState<Sealed | null>(null);
  const [err, setErr] = useState("");

  useEffect(() => { api.characters().then(cs => { setChars(cs); const me = cs.find(c => c.kind === "self"); if (me) setCharacterId(me.id); }); }, []);

  const submit = async () => {
    setErr("");
    const es: Record<string, number> = {};
    for (const [k, v] of Object.entries(state)) if (v !== "") es[k] = Number(v);
    try {
      setSealed(await api.selfPredict({
        question, blind, character_id: characterId === "" ? null : characterId, emotional_state: es,
        options: options.filter(o => o.label.trim()).map(o => ({ label: o.label, kind: o.kind || null })),
      }));
    } catch (e: any) { setErr(e.message); }
  };
  const decide = async (key: string) => { if (sealed) setSealed(await api.recordOutcome(sealed.id, key)); };
  const pred = sealed && !sealed.hidden ? sealed.payload.prediction : null;

  return (
    <div className="grid">
      <div className="card">
        <h2>Predict yourself</h2>
        <label className="f">Decision</label>
        <textarea value={question} onChange={e => setQuestion(e.target.value)} />
        <label className="f">Your options</label>
        {options.map((o, i) => (
          <div key={i} className="row" style={{ marginBottom: 6 }}>
            <input type="text" value={o.label} style={{ flex: 2, minWidth: 140 }} onChange={e => setOptions(options.map((x, j) => j === i ? { ...x, label: e.target.value } : x))} />
            <select value={o.kind} style={{ flex: 1, minWidth: 110 }} onChange={e => setOptions(options.map((x, j) => j === i ? { ...x, kind: e.target.value } : x))}>
              {KINDS.map(k => <option key={k} value={k}>{k || "kind?"}</option>)}
            </select>
          </div>
        ))}
        {options.length < 6 && <button className="btn ghost small" onClick={() => setOptions([...options, { label: "", kind: "" }])}>+ option</button>}
        <label className="f">Your profile (habits & past decisions are read from it)</label>
        <select value={characterId} onChange={e => setCharacterId(e.target.value === "" ? "" : Number(e.target.value))}>
          <option value="">None</option>
          {chars.map(c => <option key={c.id} value={c.id}>{c.name}{c.kind === "self" ? " (me)" : ""}</option>)}
        </select>
        <label className="f">How are you right now? (leave blank if unsure)</label>
        <div className="grid2">
          {(["stress", "energy", "mood"] as const).map(k => (
            <select key={k} value={state[k]} onChange={e => setState({ ...state, [k]: e.target.value })}>
              <option value="">{k}: unknown</option><option value="0.2">{k}: low</option><option value="0.5">{k}: medium</option><option value="0.8">{k}: high</option>
            </select>
          ))}
        </div>
        <label className="row" style={{ marginTop: 12, cursor: "pointer" }}>
          <input type="checkbox" checked={blind} onChange={e => setBlind(e.target.checked)} />
          <span>Blind mode: keep the prediction sealed and hidden until I record my decision</span>
        </label>
        <button className="btn" disabled={options.filter(o => o.label.trim()).length < 2} onClick={submit}>Seal my prediction</button>
        {err && <p className="err">{err}</p>}
      </div>
      <div>
        {sealed && (
          <div className="card">
            <h2>Sealed #{sealed.id}</h2>
            <div className="hash">sha256 {sealed.hash}</div>
            <p className="small muted">Sealed {sealed.sealed_at}</p>
            {sealed.hidden && <p>🔒 The prediction is hidden so it can't influence you. Make your decision, then record it here.</p>}
            {!sealed.outcome && (
              <div className="chips">{sealed.payload.public.options.map((o: any) => <button key={o.key} className="chip" onClick={() => decide(o.key)}>I chose: {o.label}</button>)}</div>
            )}
            {pred && (
              <div style={{ marginTop: 10 }}>
                <p>Predicted: <b>{pred.label}</b> {pct(pred.probability)} <KindPill kind={pred.probability_kind} /> · confidence {pred.confidence}</p>
                {pred.note && <p className="small" style={{ color: "var(--amber)" }}>{pred.note}</p>}
                {sealed.outcome && <p className={sealed.outcome.actual_key === pred.most_likely ? "ok" : "bad"}>You chose {sealed.payload.public.options.find((o: any) => o.key === sealed.outcome!.actual_key)?.label} — the prediction was {sealed.outcome.actual_key === pred.most_likely ? "right" : "wrong"}.</p>}
                {Object.entries(pred.explanations).map(([k, fs]: any) => (
                  <details key={k}><summary>{sealed.payload.public.options.find((o: any) => o.key === k)?.label}: {pct(pred.distribution[k])}</summary>
                    <ul>{fs.length ? fs.map((f: any, i: number) => <li key={i}>{f.detail} ({f.contribution > 0 ? "+" : ""}{f.contribution})</li>) : <li>No evidence either way.</li>}</ul></details>
                ))}
                <details><summary>Research context</summary><ul>{pred.research_notes.map((n: any) => <li key={n.id}>{n.finding} <a href={n.source.url} target="_blank" rel="noreferrer">{n.source.title}</a></li>)}</ul></details>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
