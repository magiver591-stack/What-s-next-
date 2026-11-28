"""Calibration & Accuracy dashboard over SEALED predictions (V2).

Every sealed prediction stores each engine's full distribution, so each engine
is scored separately on exactly the same events (Engine vs Engine).

- correct = top-ranked modeled outcome happened
- Brier (multi-class) = sum_k (p_k - o_k)^2 over modeled outcomes + "other"; 0 best, 2 worst
- calibration: every (probability, happened?) pair of the combined engine goes into
  10 bins; a well-calibrated engine's 70% bin comes true ~70% of the time
- improvement over time: chronological cumulative accuracy and rolling Brier
Abstaining engines are counted as abstentions, not as hits or misses.
"""

from __future__ import annotations

from collections import defaultdict

from .categories import OTHER
from .engines import brier
from .sealed import SealedStore
from .weights import ALL_ENGINES

BINS = 10
MIN_BIN_FOR_MEASURED = 10


def _summ(items: list[dict]) -> dict:
    n = len(items)
    if not n:
        return {"resolved": 0, "correct": 0, "incorrect": 0, "accuracy": None, "mean_brier": None}
    c = sum(i["hit"] for i in items)
    return {"resolved": n, "correct": c, "incorrect": n - c, "accuracy": round(c / n, 4),
            "mean_brier": round(sum(i["brier"] for i in items) / n, 4)}


def scored_events(store: SealedStore) -> tuple[list[dict], int, int]:
    """[{id, kind, category, engine, hit, brier, p_actual, dist, actual, resolved_at}] + totals."""
    rows = store.all_raw()
    events = []
    unresolved = 0
    for r in rows:
        if not r["outcome"]:
            unresolved += 1
            continue
        actual = r["outcome"]["actual_key"]
        engines = r["payload"].get("engines", {})
        for e, res in engines.items():
            dist = res["distribution"]
            modeled = {k: v for k, v in dist.items() if k != OTHER}
            top = max(modeled, key=modeled.get)
            events.append({
                "id": r["id"], "kind": r["kind"], "category": r["category"], "engine": e,
                "abstained": bool(res.get("abstained")), "hit": int(top == actual), "brier": brier(dist, actual),
                "p_actual": dist.get(actual, 0.0), "dist": dist, "actual": actual, "resolved_at": r["outcome"]["recorded_at"],
                "sealed_at": r["sealed_at"],
            })
    return events, len(rows), unresolved


def primary_engine(kind: str) -> str:
    return "combined" if kind == "forecast" else "self"


def calibration_bins(pairs: list[tuple[float, int]]) -> list[dict]:
    bins = [{"lower": i / BINS, "upper": (i + 1) / BINS, "n": 0, "sum_p": 0.0, "hits": 0} for i in range(BINS)]
    for p, o in pairs:
        b = bins[min(int(p * BINS), BINS - 1)]
        b["n"] += 1
        b["sum_p"] += p
        b["hits"] += o
    out = []
    for b in bins:
        out.append({"lower": b["lower"], "upper": b["upper"], "n": b["n"],
                    "mean_predicted": round(b["sum_p"] / b["n"], 4) if b["n"] else None,
                    "observed_frequency": round(b["hits"] / b["n"], 4) if b["n"] else None,
                    "measured": b["n"] >= MIN_BIN_FOR_MEASURED})
    return out


def dashboard(store: SealedStore, phase1_stats: dict | None = None) -> dict:
    events, total, unresolved = scored_events(store)
    primary = [e for e in events if e["engine"] == primary_engine(e["kind"])]
    primary.sort(key=lambda e: e["resolved_at"])
    overall = _summ(primary)

    by_category: dict[str, list] = defaultdict(list)
    for e in primary:
        by_category[e["category"]].append(e)

    by_engine = {}
    engines_seen = [e for e in ALL_ENGINES] + ["self"]
    for name in engines_seen:
        items = [e for e in events if e["engine"] == name]
        if not items:
            continue
        scored = [e for e in items if not e["abstained"]]
        s = _summ(scored)
        s["abstained"] = len(items) - len(scored)
        by_engine[name] = s
    best = None
    ranked = [(k, v) for k, v in by_engine.items() if v["resolved"] >= 1 and v["mean_brier"] is not None]
    if ranked:
        best = min(ranked, key=lambda kv: kv[1]["mean_brier"])[0]

    pairs = []
    for e in primary:
        for k, p in e["dist"].items():
            pairs.append((p, int(k == e["actual"])))
    bins = calibration_bins(pairs)

    over_time = []
    hits = 0
    window: list[float] = []
    for i, e in enumerate(primary, 1):
        hits += e["hit"]
        window.append(e["brier"])
        window = window[-10:]
        over_time.append({"n": i, "resolved_at": e["resolved_at"], "cumulative_accuracy": round(hits / i, 4),
                          "rolling_brier_10": round(sum(window) / len(window), 4)})
    improvement = None
    if len(primary) >= 10:
        half = len(primary) // 2
        first, second = _summ(primary[:half]), _summ(primary[half:])
        improvement = {"first_half_brier": first["mean_brier"], "second_half_brier": second["mean_brier"],
                       "improved": second["mean_brier"] < first["mean_brier"]}

    n = overall["resolved"]
    return {
        "totals": {"total_predictions": total, "resolved": n, "correct": overall["correct"], "incorrect": overall["incorrect"],
                   "unresolved": unresolved, "overall_accuracy": overall["accuracy"], "mean_brier": overall["mean_brier"]},
        "by_category": {k: _summ(v) for k, v in by_category.items()},
        "by_engine": by_engine,
        "best_engine_so_far": best,
        "calibration": {"bins": bins, "pairs": len(pairs),
                        "note": "Each bin compares the average predicted probability with how often those outcomes happened. "
                                f"Bins with fewer than {MIN_BIN_FOR_MEASURED} pairs are not yet measured."},
        "over_time": over_time,
        "improvement": improvement,
        "sample_size_warning": n < 30,
        "note": ("Too few resolved predictions to draw conclusions (aim for 30+). Nothing here is deleted or edited: "
                 "incorrect predictions stay in the record." if n < 30 else
                 "Measured on this app's own resolved sealed predictions. Incorrect predictions stay in the record."),
        "phase1_accuracy_lab": phase1_stats,
    }


def calibration_lookup(store: SealedStore):
    """Return f(p) -> measured hit rate of the combined engine's predictions in p's bin, if measured."""
    events, _, _ = scored_events(store)
    pairs = [(p, int(k == e["actual"])) for e in events if e["engine"] == "combined" for k, p in e["dist"].items()]
    bins = calibration_bins(pairs)

    def lookup(p: float):
        b = bins[min(int(p * BINS), BINS - 1)]
        if not b["measured"]:
            return None
        return {"probability_kind": "measured", "bin": [b["lower"], b["upper"]], "n": b["n"],
                "observed_frequency": b["observed_frequency"],
                "text": f"Historically, this app's combined predictions in the {b['lower']:.0%}-{b['upper']:.0%} range came true "
                        f"{b['observed_frequency']:.0%} of the time (n={b['n']})."}
    return lookup
