"""Branching Future Tree.

Built from the sequential (Markov) model. Every chance node's children are
mutually exclusive and exhaustive, so their conditional probabilities sum to 1:
- top-N next stages, plus "other developments" holding the remaining stage mass,
- plus terminal outcomes reached directly from this node.
At the depth limit a node gets "long-term outcome" children from the absorbing
chain (again summing to 1). path_probability = product of conditionals from the
root, so the leaves' path probabilities also sum to 1.

Decision nodes (optional, from a variable the user may control) are choices,
not chances: they carry no probability; each one's subtree is a full chance tree
with outcome probabilities reweighted by that answer's likelihood ratios.
All probabilities are EXPERIMENTAL (seed-sample transitions + smoothing).
"""

from __future__ import annotations

import itertools

from . import history
from .categories import CATEGORIES, OTHER, outcome_keys, variable


def _reweight(dist: dict[str, float], lr: dict[str, float]) -> dict[str, float]:
    if not lr:
        return dist
    w = {k: v * lr.get(k, 1.0) for k, v in dist.items()}
    s = sum(w.values()) or 1.0
    return {k: v / s for k, v in w.items()}


def build_tree(category: str, stages: list[str], depth: int = 2, branching: int = 3, decision: str | None = None) -> dict:
    keys = tuple(outcome_keys(category, include_other=False))
    model = history.sequence_model(category, keys)
    counter = itertools.count(1)
    cat = CATEGORIES[category]

    def out_label(k: str) -> str:
        return cat["outcomes"][k]["label"] if k in cat["outcomes"] else k

    def outcome_children(dist: dict[str, float], parent_path: float, kind: str) -> list[dict]:
        return [{"id": f"n{next(counter)}", "kind": kind, "label": out_label(k), "outcome": k,
                 "probability": round(p, 6), "path_probability": round(parent_path * p, 6), "children": []}
                for k, p in sorted(dist.items(), key=lambda kv: -kv[1])]

    def expand(hist: list[str], level: int, path: float, lr: dict[str, float]) -> list[dict]:
        if level >= depth:
            return outcome_children(_reweight(model.absorption(hist), lr), path, "long_term_outcome")
        nxt = model.next_distribution(hist)
        stage_p = {k: v for k, v in nxt.items() if k not in keys}
        out_p = {k: v for k, v in nxt.items() if k in keys}
        top = sorted(stage_p.items(), key=lambda kv: -kv[1])[:branching]
        rest = sum(stage_p.values()) - sum(p for _, p in top)
        # Reweight only the outcome slice by lr, keeping its total mass.
        if lr and out_p:
            mass = sum(out_p.values())
            rw = _reweight(out_p, lr)
            out_p = {k: v * mass for k, v in rw.items()}
        children = []
        for st, p in top:
            cp = path * p
            children.append({"id": f"n{next(counter)}", "kind": "event", "label": st.replace("_", " "), "stage": st,
                             "probability": round(p, 6), "path_probability": round(cp, 6),
                             "children": expand(hist + [st], level + 1, cp, lr)})
        if rest > 1e-9:
            cp = path * rest
            children.append({"id": f"n{next(counter)}", "kind": "other", "label": "other developments",
                             "probability": round(rest, 6), "path_probability": round(cp, 6),
                             "children": outcome_children(_reweight(model.absorption(hist), lr), cp, "long_term_outcome")})
        for k, p in sorted(out_p.items(), key=lambda kv: -kv[1]):
            children.append({"id": f"n{next(counter)}", "kind": "outcome", "label": out_label(k), "outcome": k,
                             "probability": round(p, 6), "path_probability": round(path * p, 6), "children": []})
        return children

    note = None
    if model.n_cases == 0:
        # No sequences: a single honest level of uniform outcomes.
        u = {k: 1 / len(keys) for k in keys}
        root_children = outcome_children(u, 1.0, "long_term_outcome")
        note = f"No recorded sequences for '{category}': outcomes shown as uniform (no evidence)."
    elif decision:
        v = variable(category, decision)
        if not v:
            raise KeyError(decision)
        root_children = []
        for ans, lr in v["answers"].items():
            root_children.append({"id": f"n{next(counter)}", "kind": "decision", "label": f"{decision.replace('_', ' ')}: {ans.replace('_', ' ')}",
                                  "decision": {"variable": decision, "answer": ans}, "probability": None, "path_probability": None,
                                  "children": expand(stages, 0, 1.0, lr)})
    else:
        root_children = expand(stages, 0, 1.0, {})
    return {
        "category": category, "stages": stages, "depth": depth, "probability_kind": "experimental",
        "note": note or "Conditional probabilities at each chance node sum to 1 (mutually exclusive, exhaustive branches). "
                        "Learned from a small seed sample - experimental.",
        "excluded": OTHER,
        "root": {"id": "root", "kind": "root", "label": "Now: " + (" -> ".join(s.replace("_", " ") for s in stages) if stages else "current circumstances"),
                 "probability": 1.0, "path_probability": 1.0, "children": root_children},
    }


def check_consistency(node: dict, tol: float = 1e-4) -> list[str]:
    """Return ids of chance nodes whose children do not sum to 1."""
    bad = []
    kids = node.get("children", [])
    chance = [c for c in kids if c["kind"] != "decision"]
    if chance and abs(sum(c["probability"] for c in chance) - 1.0) > tol:
        bad.append(node["id"])
    for c in kids:
        bad += check_consistency(c, tol)
    return bad


def leaf_paths(node: dict) -> list[float]:
    if not node.get("children"):
        return [node["path_probability"]]
    out = []
    for c in node["children"]:
        out += leaf_paths(c)
    return out
