import { useMemo, useState } from "react";
import { api, pct, pretty, type Meta, type Tree, type TreeNode } from "../api";
import { KindPill } from "../components/Prob";
import { StageBuilder } from "./Predict";

const W = 190, H = 46, GX = 50, GY = 12;
const COLORS: Record<string, string> = {
  root: "#38e1ff", event: "#a67bff", other: "#7f8ca6", outcome: "#3ee8a0", long_term_outcome: "#ffb547", decision: "#ff5d73",
};

interface Placed { node: TreeNode; x: number; y: number; parent?: Placed }

function layout(root: TreeNode, collapsed: Set<string>): Placed[] {
  const out: Placed[] = [];
  let row = 0;
  const walk = (n: TreeNode, depth: number, parent?: Placed): Placed => {
    const kids = collapsed.has(n.id) ? [] : n.children;
    const me: Placed = { node: n, x: depth * (W + GX), y: 0, parent };
    out.push(me);
    if (!kids.length) { me.y = row++ * (H + GY); return me; }
    const placed = kids.map(k => walk(k, depth + 1, me));
    me.y = (placed[0].y + placed[placed.length - 1].y) / 2;
    return me;
  };
  walk(root, 0);
  return out;
}

export default function FutureTree({ meta }: { meta: Meta }) {
  const [category, setCategory] = useState("conflict");
  const [stages, setStages] = useState<string[]>(["prolonged_tension", "provocation"]);
  const [depth, setDepth] = useState(2);
  const [decision, setDecision] = useState("");
  const [tree, setTree] = useState<Tree | null>(null);
  const [collapsed, setCollapsed] = useState<Set<string>>(new Set());
  const [selected, setSelected] = useState<TreeNode | null>(null);
  const [err, setErr] = useState("");

  const build = async () => {
    setErr("");
    try {
      const t = await api.tree({ category, stages, depth, branching: 3, decision: decision || null });
      setTree(t); setSelected(null);
      // collapse deep levels by default to keep it readable on phones
      const c = new Set<string>();
      const mark = (n: TreeNode, d: number) => { if (d >= 1 && n.children.length) c.add(n.id); n.children.forEach(k => mark(k, d + 1)); };
      mark(t.root, 0);
      setCollapsed(c);
    } catch (e: any) { setErr(e.message); }
  };
  const placed = useMemo(() => (tree ? layout(tree.root, collapsed) : []), [tree, collapsed]);
  const width = placed.length ? Math.max(...placed.map(p => p.x)) + W + 10 : 0;
  const height = placed.length ? Math.max(...placed.map(p => p.y)) + H + 10 : 0;
  const toggle = (n: TreeNode) => {
    setSelected(n);
    if (!n.children.length) return;
    const c = new Set(collapsed);
    c.has(n.id) ? c.delete(n.id) : c.add(n.id);
    setCollapsed(c);
  };

  return (
    <div>
      <div className="card">
        <h2>Branching future tree</h2>
        <div className="grid2">
          <div><label className="f">Category</label>
            <select value={category} onChange={e => { setCategory(e.target.value); setStages([]); setDecision(""); }}>
              {Object.entries(meta.categories).map(([k, c]) => <option key={k} value={k}>{c.label}</option>)}
            </select></div>
          <div><label className="f">Depth</label>
            <select value={depth} onChange={e => setDepth(Number(e.target.value))}>{[1, 2, 3].map(d => <option key={d}>{d}</option>)}</select></div>
          <div><label className="f">Show a decision at the root (optional)</label>
            <select value={decision} onChange={e => setDecision(e.target.value)}>
              <option value="">None</option>
              {meta.categories[category].variables.map(v => <option key={v.key} value={v.key}>{v.question}</option>)}
            </select></div>
        </div>
        <label className="f">Current sequence</label>
        <StageBuilder stages={stages} vocab={meta.categories[category].stages} onChange={setStages} />
        <button className="btn" onClick={build}>Build tree</button>
        {err && <p className="err">{err}</p>}
      </div>
      {tree && (
        <div className="card">
          <div className="between"><p className="small muted" style={{ margin: 0 }}>{tree.note}</p><KindPill kind={tree.probability_kind} /></div>
          <p className="small muted">Tap a node to expand or collapse it. Edge labels are conditional probabilities; siblings sum to 100%.</p>
          <div className="tree-wrap">
            <svg width={width} height={height} role="img" aria-label="Future tree">
              {placed.filter(p => p.parent).map(p => (
                <g key={"e" + p.node.id}>
                  <path d={`M${p.parent!.x + W},${p.parent!.y + H / 2} C${p.parent!.x + W + GX / 2},${p.parent!.y + H / 2} ${p.x - GX / 2},${p.y + H / 2} ${p.x},${p.y + H / 2}`}
                    fill="none" stroke="#2a3a5c" strokeWidth={1 + 4 * (p.node.probability ?? 0.2)} />
                </g>
              ))}
              {placed.map(p => {
                const c = COLORS[p.node.kind] ?? "#7f8ca6";
                const hasKids = p.node.children.length > 0;
                return (
                  <g key={p.node.id} className="tree-node" transform={`translate(${p.x},${p.y})`} onClick={() => toggle(p.node)}>
                    <rect width={W} height={H} rx={9} fill={selected?.id === p.node.id ? "#16223d" : "#0b1020"} stroke={c} />
                    <text x={10} y={18}>{p.node.label.length > 26 ? p.node.label.slice(0, 25) + "…" : p.node.label}</text>
                    <text x={10} y={35} style={{ fill: c }}>
                      {p.node.probability == null ? (p.node.kind === "decision" ? "your choice" : "") : `p ${pct(p.node.probability)} · path ${pct(p.node.path_probability, 1)}`}
                      {hasKids ? (collapsed.has(p.node.id) ? "  ▸" : "  ▾") : ""}
                    </text>
                  </g>
                );
              })}
            </svg>
          </div>
          {selected && (
            <p className="small">
              <b>{selected.label}</b> ({pretty(selected.kind)}) · conditional {pct(selected.probability, 1)} · path {pct(selected.path_probability, 2)}
              {selected.children.length > 0 && <> · children sum to {pct(selected.children.filter(c => c.probability != null).reduce((a, c) => a + (c.probability ?? 0), 0), 1)}</>}
            </p>
          )}
          <div className="row small">{Object.entries(COLORS).map(([k, c]) => <span key={k} style={{ color: c }}>■ {pretty(k)}</span>)}</div>
        </div>
      )}
    </div>
  );
}
