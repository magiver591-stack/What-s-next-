import { useEffect, useState } from "react";
import { api, pct, pretty } from "../api";

function Reliability({ bins }: { bins: any[] }) {
  const S = 260, P = 30;
  const x = (v: number) => P + v * (S - 2 * P);
  const y = (v: number) => S - P - v * (S - 2 * P);
  const pts = bins.filter(b => b.n > 0);
  return (
    <svg viewBox={`0 0 ${S} ${S}`} width="100%" style={{ maxWidth: 360 }} role="img" aria-label="Reliability chart">
      <rect x={P} y={P} width={S - 2 * P} height={S - 2 * P} fill="none" stroke="#1e2a42" />
      <line x1={x(0)} y1={y(0)} x2={x(1)} y2={y(1)} stroke="#7f8ca6" strokeDasharray="4 4" />
      {[0, 0.5, 1].map(t => (
        <g key={t}>
          <text x={x(t)} y={S - 10} fontSize="9" fill="#7f8ca6" textAnchor="middle">{pct(t)}</text>
          <text x={10} y={y(t) + 3} fontSize="9" fill="#7f8ca6">{pct(t)}</text>
        </g>
      ))}
      <polyline fill="none" stroke="#38e1ff" strokeWidth="2" points={pts.map(b => `${x(b.mean_predicted)},${y(b.observed_frequency)}`).join(" ")} />
      {pts.map((b, i) => (
        <circle key={i} cx={x(b.mean_predicted)} cy={y(b.observed_frequency)} r={3 + Math.min(6, Math.sqrt(b.n))}
          fill={b.measured ? "#3ee8a0" : "#ffb547"} fillOpacity=".8"><title>{`predicted ${pct(b.mean_predicted)}, happened ${pct(b.observed_frequency)}, n=${b.n}${b.measured ? "" : " (not yet measured)"}`}</title></circle>
      ))}
      <text x={S / 2} y={14} fontSize="10" fill="#dde6f5" textAnchor="middle">predicted vs. observed</text>
    </svg>
  );
}

function Trend({ points }: { points: any[] }) {
  if (points.length < 2) return <p className="muted small">Needs at least 2 resolved predictions.</p>;
  const W = 360, H = 140, P = 20;
  const x = (i: number) => P + (i / (points.length - 1)) * (W - 2 * P);
  const y = (v: number, max: number) => H - P - (v / max) * (H - 2 * P);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" style={{ maxWidth: 480 }}>
      <polyline fill="none" stroke="#38e1ff" strokeWidth="2" points={points.map((p, i) => `${x(i)},${y(p.cumulative_accuracy, 1)}`).join(" ")} />
      <polyline fill="none" stroke="#a67bff" strokeWidth="2" strokeDasharray="5 3" points={points.map((p, i) => `${x(i)},${y(p.rolling_brier_10, 2)}`).join(" ")} />
      <text x={P} y={12} fontSize="10" fill="#38e1ff">cumulative accuracy</text>
      <text x={W / 2} y={12} fontSize="10" fill="#a67bff">rolling Brier (lower is better)</text>
    </svg>
  );
}

export default function Accuracy() {
  const [d, setD] = useState<any>(null);
  const [w, setW] = useState<any>(null);
  const [tuneRes, setTuneRes] = useState<any>(null);
  const load = () => { api.accuracy().then(setD); api.weights().then(setW); };
  useEffect(() => { load(); }, []);
  if (!d) return <p className="muted">Loading…</p>;
  const t = d.totals;
  return (
    <div>
      <div className="card">
        <h2>Calibration &amp; accuracy</h2>
        <div className="row" style={{ gap: 18 }}>
          {[["Total", t.total_predictions], ["Correct", t.correct], ["Incorrect", t.incorrect], ["Unresolved", t.unresolved],
            ["Accuracy", pct(t.overall_accuracy)], ["Mean Brier", t.mean_brier ?? "–"]].map(([k, v]) => (
            <div key={k as string} className="stat"><b>{v as any}</b><span className="muted small">{k as string}</span></div>
          ))}
        </div>
        <p className={`small ${d.sample_size_warning ? "" : "ok"}`} style={{ color: d.sample_size_warning ? "var(--amber)" : undefined }}>{d.note}</p>
      </div>
      <div className="grid2">
        <div className="card">
          <h2>Reliability chart</h2>
          <Reliability bins={d.calibration.bins} />
          <p className="small muted">{d.calibration.note} Green = measured bin, amber = too few pairs.</p>
        </div>
        <div className="card">
          <h2>Improvement over time</h2>
          <Trend points={d.over_time} />
          {d.improvement && <p className="small">First half Brier {d.improvement.first_half_brier} → second half {d.improvement.second_half_brier} ({d.improvement.improved ? "improved" : "not improved"})</p>}
        </div>
      </div>
      <div className="card">
        <h2>Engine vs Engine</h2>
        <div className="scroll"><table>
          <thead><tr><th>Engine</th><th>Scored</th><th>Abstained</th><th>Accuracy</th><th>Mean Brier</th></tr></thead>
          <tbody>{Object.entries(d.by_engine).map(([k, v]: any) => (
            <tr key={k}><td><b>{k}</b>{d.best_engine_so_far === k && <span className="pill higher" style={{ marginLeft: 6 }}>best so far</span>}</td>
              <td>{v.resolved}</td><td>{v.abstained}</td><td>{pct(v.accuracy)}</td><td>{v.mean_brier ?? "–"}</td></tr>
          ))}</tbody>
        </table></div>
        <p className="small muted">Brier score: 0 is perfect, 2 is worst. The combined engine is scored like any other.</p>
      </div>
      <div className="card">
        <h2>By category</h2>
        <div className="scroll"><table>
          <thead><tr><th>Category</th><th>Resolved</th><th>Accuracy</th><th>Mean Brier</th></tr></thead>
          <tbody>{Object.entries(d.by_category).map(([k, v]: any) => <tr key={k}><td>{pretty(k)}</td><td>{v.resolved}</td><td>{pct(v.accuracy)}</td><td>{v.mean_brier}</td></tr>)}</tbody>
        </table></div>
      </div>
      {w && (
        <div className="card">
          <h2>Experimental weights &amp; learning</h2>
          <p className="small">Active: <b>{w.active.version}</b> ({w.active.source}) · engine weights {Object.entries(w.active.config.engine_weights).map(([k, v]) => `${k} ${v}`).join(", ")}</p>
          <button className="btn" onClick={async () => { setTuneRes(await api.tune()); load(); }}>Tune on held-out outcomes</button>
          {tuneRes && <p className="small">{tuneRes.message}{tuneRes.metrics && ` Holdout Brier: active ${tuneRes.metrics.holdout_brier_active} vs candidate ${tuneRes.metrics.holdout_brier_candidate}.`}</p>}
          <details><summary>Version history ({w.history.length})</summary>
            <ul>{w.history.map((h: any) => <li key={h.version}>{h.version} · {h.source} · {h.status} · {h.created_at}</li>)}</ul></details>
        </div>
      )}
    </div>
  );
}
