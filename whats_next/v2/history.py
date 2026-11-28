"""History Loop: compare the SEQUENCE of stages in a situation with documented cases.

Matching is order-sensitive. Similarity between the user's stage sequence U and
a case's sequence C is the best match of U against any prefix of C (the user
is usually mid-sequence):

    sim(U, C) = max over L of  2 * LCS(U, C[:L]) / (len(U) + L)

plus a small bonus when the most recent user stage appears in the case in the
same relative position. Keyword overlap with the case summary is only a tiny
tie-breaker (KEYWORD_WEIGHT), never the main signal.

The seed dataset is SMALL and hand-curated (see data/history_seed.json). It
deliberately includes contradictory cases. Nothing here is invented: every
case carries a public source URL.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from ..engines.text import tokens

DATA = Path(__file__).parent / "data" / "history_seed.json"
MIN_SIMILARITY = 0.35
TOP_K = 5
KEYWORD_WEIGHT = 0.05


@lru_cache(maxsize=1)
def load_dataset() -> dict:
    with open(DATA, encoding="utf-8") as f:
        data = json.load(f)
    for case in data["cases"]:
        if not case.get("sources") or not all(s.get("url", "").startswith("https://") for s in case["sources"]):
            raise ValueError(f"case {case['id']} has no valid source")
    return data


def cases(category: str | None = None) -> list[dict]:
    return [c for c in load_dataset()["cases"] if category is None or c["category"] == category]


def lcs(a: list[str], b: list[str]) -> int:
    if not a or not b:
        return 0
    prev = [0] * (len(b) + 1)
    for x in a:
        cur = [0]
        for j, y in enumerate(b):
            cur.append(prev[j] + 1 if x == y else max(prev[j + 1], cur[j]))
        prev = cur
    return prev[-1]


def sequence_similarity(user: list[str], case: list[str]) -> float:
    """Order-sensitive similarity in [0, 1]. Reversing a sequence lowers it."""
    if not user or not case:
        return 0.0
    best = 0.0
    for L in range(1, len(case) + 1):
        prefix = case[:L]
        s = 2 * lcs(user, prefix) / (len(user) + L)
        best = max(best, s)
    # Recency bonus: the latest user stage matters most for "what's next".
    last = user[-1]
    if last in case:
        pos_case = case.index(last) / max(len(case) - 1, 1)
        pos_user = (len(user) - 1) / max(len(user) - 1, 1) if len(user) > 1 else 1.0
        best += 0.1 * (1 - abs(pos_case - pos_user))
    return round(min(best, 1.0), 4)


def divergence(user: list[str], case: list[str]) -> dict:
    return {
        "shared_in_order": lcs(user, case),
        "only_in_case": [s for s in case if s not in user],
        "only_in_situation": [s for s in user if s not in case],
    }


def match(category: str, stages: list[str], text: str = "") -> list[dict]:
    words = tokens(text) if text else set()
    out = []
    for c in cases(category):
        sim = sequence_similarity(stages, c["stages"])
        kw = 0.0
        if words:
            overlap = len(words & tokens(c["summary"] + " " + c["title"]))
            kw = min(overlap, 3) / 3 * KEYWORD_WEIGHT
        score = round(min(sim + kw, 1.0), 4)
        out.append({
            "case_id": c["id"], "title": c["title"], "outcome": c["outcome"], "similarity": score,
            "sequence_similarity": sim, "stages": c["stages"], "summary": c["summary"],
            "sources": c["sources"], "divergence": divergence(stages, c["stages"]),
        })
    out.sort(key=lambda m: -m["similarity"])
    return out


# ---------------------------------------------------------------------------
# Sequential model (Markov chain over stages, outcomes as absorbing states)
# ---------------------------------------------------------------------------
START = "__start__"
SMOOTH = 0.1


class SequenceModel:
    """Order-2 with order-1 backoff transition model learned from case sequences."""

    def __init__(self, category: str, outcome_space: list[str]):
        self.category = category
        self.outcomes = outcome_space
        self.t1: dict[str, Counter] = defaultdict(Counter)
        self.t2: dict[tuple[str, str], Counter] = defaultdict(Counter)
        self.states: set[str] = set()
        self.n_cases = 0
        for c in cases(category):
            seq = [START] + c["stages"] + [c["outcome"]]
            self.n_cases += 1
            for i in range(len(seq) - 1):
                self.t1[seq[i]][seq[i + 1]] += 1
                if i > 0:
                    self.t2[(seq[i - 1], seq[i])][seq[i + 1]] += 1
            self.states |= set(c["stages"])

    def known(self, stage: str) -> bool:
        return stage in self.t1

    def _dist(self, counts: Counter) -> dict[str, float]:
        support = sorted(set(counts) | set(self.outcomes))
        total = sum(counts.values()) + SMOOTH * len(support)
        return {k: (counts.get(k, 0) + SMOOTH) / total for k in support}

    def next_distribution(self, history: list[str]) -> dict[str, float]:
        """P(next stage or outcome | history). Order-2 when seen, else order-1."""
        if len(history) >= 2 and (history[-2], history[-1]) in self.t2:
            c2 = self.t2[(history[-2], history[-1])]
            c1 = self.t1.get(history[-1], Counter())
            mix = Counter({k: 0.7 * v / sum(c2.values()) for k, v in c2.items()})
            for k, v in c1.items():
                mix[k] += 0.3 * v / sum(c1.values())
            return self._dist(Counter({k: v * 10 for k, v in mix.items()}))
        last = history[-1] if history else START
        return self._dist(self.t1.get(last, Counter()))

    def absorption(self, history: list[str], max_iter: int = 300) -> dict[str, float]:
        """Long-run probability of ending in each outcome from the current state."""
        stages = sorted(self.states)
        h = {s: {o: 0.0 for o in self.outcomes} for s in stages}
        trans = {s: self._dist(self.t1.get(s, Counter())) for s in stages}
        for _ in range(max_iter):
            new = {}
            for s in stages:
                vec = {o: 0.0 for o in self.outcomes}
                for nxt, p in trans[s].items():
                    if nxt in vec:
                        vec[nxt] += p
                    elif nxt in h:
                        for o in self.outcomes:
                            vec[o] += p * h[nxt][o]
                new[s] = vec
            h = new
        first = self.next_distribution(history)
        out = {o: 0.0 for o in self.outcomes}
        for nxt, p in first.items():
            if nxt in out:
                out[nxt] += p
            elif nxt in h:
                for o in self.outcomes:
                    out[o] += p * h[nxt][o]
        total = sum(out.values()) or 1.0
        return {o: v / total for o, v in out.items()}


@lru_cache(maxsize=16)
def sequence_model(category: str, outcomes: tuple[str, ...]) -> SequenceModel:
    return SequenceModel(category, list(outcomes))


def research_notes(topic: str | None = None) -> list[dict]:
    return [n for n in load_dataset().get("research_notes", []) if topic is None or n["topic"] == topic]
