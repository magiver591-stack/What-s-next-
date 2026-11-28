# What-s-next-

> **WHAT'S NEXT — Understand the pattern. Explore the possibilities. Anticipate the future.**

What's Next is an experimental predictive-intelligence lab. It studies recurring historical patterns, human behavior, present circumstances, and the **sequence of events** before an outcome — and, just as importantly, it **measures and improves its own accuracy**.

It is **not** a chatbot wrapper. Predictions come from transparent, separately testable engines. An optional language model may only reword explanations; it never sets scores.

**Predictions are possibilities, never guaranteed outcomes.** Every probability is labeled **experimental** (hand-set rules, a small seed sample, untested) or **measured** (observed in this app's own resolved outcomes, with n shown).

> ⚠️ Read before use: [User Discretion Advised](DISCLAIMER.md) · [Zero-Tolerance Advisory — Harassment, Abuse and Misuse](ACCEPTABLE_USE.md). Both are shown verbatim as consent screens on first launch.

## Status — Version 2.0 MVP (branch `v2-mvp`)

| Feature | Status |
|---|---|
| Phase 1: characters, scenarios, rule-based behavioral engine, Chaos Index, Accuracy Lab, plain web page | ✅ Functional (preserved) |
| Four behavioral profiles (Driver / Influencer / Stabilizer / Analyzer + Unknown), primary + secondary, soft influence | ✅ Functional · influence is experimental |
| Three outcomes (most probable / alternative / unexpected-but-plausible) with explanations | ✅ Functional · probabilities experimental |
| Versioned, configurable experimental weights | ✅ Functional |
| Sealed predictions (SHA-256 + nonce + timestamp + hash chain, append-only, tamper check, expiry, outcome verification) | ✅ Functional |
| Calibration & Accuracy dashboard (totals, by category, by engine, Brier, reliability chart, trend) | ✅ Functional (needs real outcomes to mean anything) |
| What would change this? (≤3 changes: real-world / new evidence / user action, recalculated) | ✅ Functional · experimental |
| Unknown Variable Detector (missing variables, why, questions, confidence reduction, recalculation) | ✅ Functional · experimental |
| Engine vs Engine (historical, behavioral, statistical, sequential, combined) scored separately | ✅ Functional |
| History Loop (sequence matching over a small sourced seed set with contradictory cases) | ⚗️ Experimental — 24 seed cases, 2 categories |
| Branching Future Tree (API + interactive SVG; sibling probabilities sum to 1) | ✅ Functional · probabilities experimental |
| Predict Yourself with blind mode | ✅ Functional · experimental |
| Continuous learning (outcome analysis; held-out, chronological weight tuning; versioned) | ✅ Functional · needs ≥10 resolved forecasts |
| React + TypeScript (Vite) frontend, mobile-friendly | ✅ Functional |
| Consent screens (disclaimer + acceptable use), stored locally and in the DB | ✅ Functional |
| User accounts / authentication | ❌ Not built (single-user local app) |

Details: [docs/ROADMAP.md](docs/ROADMAP.md).

## Install & run

Requires **Python 3.10+** and (for the React app) **Node.js 20+**.

### Backend (FastAPI)

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn whats_next.main:app --reload
```

- Plain lab page (Phase 1 + consent screens): http://127.0.0.1:8000
- Interactive API docs: http://127.0.0.1:8000/docs

### Frontend (React + TypeScript, Vite)

Development (hot reload, proxies `/api` to the backend on :8000):

```bash
cd frontend
npm install
npm run dev            # http://127.0.0.1:5173/app/
```

Production build served by FastAPI:

```bash
cd frontend && npm run build    # type-checks, writes frontend/dist
# restart uvicorn, then open http://127.0.0.1:8000/app/
```

Screens: **Predict**, **Characters** (with profile selector), **Sealed**, **Future Tree**, **Accuracy**, **Predict Yourself**.

### Tests

```bash
pytest                         # backend
cd frontend && npm run build   # frontend type-check + build
```

GitHub Actions (`.github/workflows/ci.yml`) runs both on every push and pull request.

## How a V2 forecast works

1. You describe the situation, pick a **category** (business, conflict, interpersonal, general), and give the **ordered stages** that have happened so far.
2. Four engines run independently over the same outcome space:
   - **Historical (History Loop)** — compares your stage *sequence* to documented cases (longest-common-subsequence over case prefixes + recency), then a similarity-weighted vote. Contradicting cases are always shown.
   - **Sequential timeline** — a Markov chain over stage transitions with outcomes as absorbing states.
   - **Behavioral** — the original Phase 1 engine, per character, mapped to outcomes; behavioral profiles nudge softly.
   - **Statistical** — base rates from the seed cases + this app's own resolved outcomes (labeled *measured* only at n ≥ 30 app outcomes).
   Engines **abstain** when they have no evidence instead of inventing precision.
3. The **combined** engine pools the active engines with versioned weights, applies only facts you *know*, widens uncertainty for unknowns, and reserves probability for "something not modeled".
4. You get three outcomes with explanations, the engine comparison, unknown variables, and up to three changes that would move the prediction.
5. **Seal** it. When the event happens, record the outcome; the dashboard scores every engine and the learning loop can re-tune weights on held-out outcomes.

## Configuration

All settings come from environment variables (see `.env.example`). Never commit `.env` or keys.

| Variable | Default | Purpose |
|---|---|---|
| `WHATSNEXT_DB` | `whats_next.db` | SQLite file path |
| `WHATSNEXT_SEED` | `true` | Seed fictional characters into an empty DB |
| `WHATSNEXT_LLM_ENABLED` | `false` | Optional narration layer (Phase 1) |
| `WHATSNEXT_LLM_API_KEY` | – | Read from env only |
| `WHATSNEXT_LLM_BASE_URL` | OpenAI | Any OpenAI-compatible endpoint |
| `WHATSNEXT_LLM_MODEL` | `gpt-4o-mini` | Model name |
| `WHATSNEXT_API` | `http://127.0.0.1:8000` | Frontend dev-server proxy target |

## Project layout

```
DISCLAIMER.md, ACCEPTABLE_USE.md   legal notices (served verbatim as consent screens)
whats_next/
  main.py              FastAPI app (Phase 1 routes + V2 router + /app static)
  schemas.py, db.py    models and SQLite schema (V2 tables appended)
  engines/             Phase 1 engines (preserved; behavioral engine reused by V2)
  v2/
    profiles.py        behavioral profiles
    categories.py      outcome spaces, stage vocabularies, unknown variables
    history.py         History Loop: sequence similarity + Markov sequence model
    data/history_seed.json   small, sourced seed dataset (with contradictory cases)
    engines.py         historical / sequential / behavioral / statistical / combined
    forecast.py        three outcomes, unknown detector, what-would-change
    sealed.py          sealed predictions (hash, nonce, chain, verify)
    dashboard.py       accuracy & calibration
    tree.py            branching future tree
    selfpredict.py     Predict Yourself
    learning.py        outcome analysis + held-out weight tuning
    weights.py         versioned experimental weights
    legal.py           consent documents & acceptance records
    api.py             /api/v2/* and /api/legal/*
  static/index.html    Phase 1 plain page (now behind the consent screens)
frontend/              React + TypeScript (Vite) app
tests/                 pytest suite
docs/                  architecture, roadmap, decisions, schema
```

## Ethics, privacy, and honesty

- Use profiles for yourself, fictional or historical people, or people who consent. Misuse to harass, stalk, or target anyone is prohibited ([ACCEPTABLE_USE.md](ACCEPTABLE_USE.md)).
- Predictions about people are **inferences, not facts** about their intentions or guilt.
- Unknown stays unknown: it widens uncertainty and is listed as a question, never silently filled in.
- Behavioral profiles are inspired by DISC, which is **not** a scientifically validated predictor; they only nudge scores softly.
- The History Loop seed set is **small and not representative**. Every case has a public source; stage tags are an editorial simplification.
- Sealed predictions are append-only. Wrong predictions are never edited or deleted.
- Data is stored locally in SQLite. There are no accounts and no telemetry.

This repository is private. Do not publish, deploy, or add services without the project owner's permission.
