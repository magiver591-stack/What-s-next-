import { pct, type ProbKind } from "../api";

export function KindPill({ kind }: { kind: ProbKind }) {
  return (
    <span className={`pill ${kind}`} title={kind === "measured" ? "Observed frequency in this app's own resolved outcomes" : "Hand-set rules or a small seed sample - not a validated frequency"}>
      {kind}
    </span>
  );
}

export function Prob({ p, kind, digits = 0 }: { p: number; kind: ProbKind; digits?: number }) {
  return (
    <span className="row" style={{ gap: 6 }}>
      <span className="pct">{pct(p, digits)}</span>
      <KindPill kind={kind} />
    </span>
  );
}

export function Bar({ p }: { p: number }) {
  return <div className="bar"><div style={{ width: `${Math.max(0, Math.min(1, p)) * 100}%` }} /></div>;
}
