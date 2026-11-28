# Architecture (Phase 1)

What's Next is built as independent engines behind one API, so each engine can be upgraded without rebuilding the platform (blueprint §17).

```
        ┌──────────────────────── Web UI (static/index.html) ───────────────────────┐
        │  Make a Prediction · Character Laboratory · Accuracy Lab                  │
        └───────────────────────────────┬──────────────────────────────────────────┘
                                        │ JSON / REST
                              ┌─────────▼─────────┐
                              │  FastAPI (main.py) │
                              └─┬──────┬──────┬───┘
            ┌───────────────────┘      │      └────────────────────┐
   ┌────────▼────────┐      ┌──────────▼──────────┐       ┌────────▼────────┐
   │ Character Engine │      │   Scenario Engine   │       │  Accuracy Lab   │
   │  profiles, CRUD  │      │ context, horizons,  │       │ save, outcomes, │
   │  completeness    │      │ constraints, cues   │       │ Brier, baseline │
   └────────┬────────┘      └──────────┬──────────┘       └────────▲────────┘
            └──────────────┬───────────┘                           │
                 ┌─────────▼──────────┐   sensitivity   ┌──────────┴───────┐
                 │ Behavioral /       │◄───────────────►│   Chaos Index    │
                 │ Probability Engine │                  │  (stub)          │
                 └─────────┬──────────┘                  └──────────────────┘
                           │ ranked predictions (numbers fixed here)
                 ┌─────────▼──────────┐
                 │ LLM narration      │  optional, off by default, wording only
                 └────────────────────┘
                           │
                     SQLite (db.py)
```

## Prediction pipeline

Follows blueprint §4 step by step (`engines/behavior.py`):

1. **Identify individuals** — characters on the scenario (others without profiles are noted as present).
2. **Analyze profiles** — traits (0–1 or null), resources, habits, goals, fears, values, triggers, patterns, past decisions.
3. **Examine environment** — setting, public/private, stressors, hard constraints (`engines/scenario.py`).
4. **Motivations & patterns** — keyword matching of the situation against triggers, fears, goals, values, habits.
5. **Generate candidates** — 12 behavioral archetypes (`engines/actions.py`) + up to 10 user-supplied actions.
6. **Remove impossible** — hard constraints (e.g. `no_transport` removes "leave") and known resource minimums. An *unknown* resource never removes an option.
7. **Score** — additive, every term recorded as a `Factor`:
   - trait fit `(trait − 0.5) × 2 × weight × 0.8` (unknown trait = 0)
   - resource fit `(resource − 0.5) × 2 × weight × 0.6`
   - situation cues (+0.3 per matching word, cap 0.9)
   - triggers +0.6 (reactive actions), fears +0.5 (avoidant), goals +0.5 (goal-directed), values +0.3
   - habits +0.5, known patterns +0.45, past decisions +0.3, skills +0.25
   - confirmed history +0.3 per past outcome (max 3) — **only when the user connects history**
   - stress amplifies reactive actions for low emotional stability; others present helps social actions
   - horizon fit (e.g. outbursts fit the next minute, planning fits the long term)
8. **Rank** — softmax with a horizon temperature (0.6 next minute → 1.7 long term), widened further by unknown data. A reserve of probability goes to **"something the engine did not model"** (5% next minute → 35% long term, plus more for data gaps and chaos).
9. **Explain** — the top positive and negative factors in plain words.
10. **Missing info & unpredictables** — unknown fields the top candidates depend on, missing scenario details, horizon-specific risks.

## Chaos Index (stub)

`engines/chaos.py` nudges every *known* trait and resource by ±0.15 and counts how often the top prediction flips. Sparse profiles are shrunk toward 0.5 (unknown sensitivity) so they are never called stable. Index = 0.6 × flip rate + 0.4 × horizon position, labeled Patterns / Pressure / Drift / Divergence. Higher chaos lowers confidence and enlarges the unforeseen reserve. Phase 2 replaces this with real alternate timelines.

## Accuracy Lab

Each saved prediction stores the full input snapshot (profile and scenario exactly as used), output, horizon, timestamp and engine version. Recording an outcome computes top-1 hit, the probability given to what happened, multi-class Brier score, and the Brier of a uniform guess over the same options. `/api/accuracy` reports skill vs. chance overall and per engine version. Outcomes only feed back into profiles when the user ticks *apply to profile*, and only influence future predictions in sessions where the user connects history.

## LLM layer

`llm.py` defines an `LLMProvider` protocol with a `NullProvider` (default) and an OpenAI-compatible provider. It runs after ranking and returns narration only; a test proves rankings are identical with and without it. Keys are read from environment variables only.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | liveness + engine version |
| GET | `/api/meta` | traits, resources, horizons, constraints, action library, LLM status |
| GET/POST | `/api/characters` | list / create |
| GET/PUT/DELETE | `/api/characters/{id}` | read / update / delete |
| GET | `/api/characters/{id}/unknowns` | completeness + unknown fields |
| POST | `/api/predict` | run the engine (optionally save) |
| GET | `/api/predictions`, `/api/predictions/{id}` | saved predictions |
| POST | `/api/predictions/{id}/outcome` | record what actually happened |
| GET | `/api/accuracy` | accuracy stats vs. baseline |

Interactive docs at `/docs` when running.

## V2 additions

```
React app (frontend/, Vite, served at /app)      Plain page (/) — Phase 1 + consent gate
              \                                   /
               FastAPI: /api/* (Phase 1)  +  /api/v2/*  +  /api/legal/*
                                   |
   v2/forecast.py ──> engines.py ──┬─ historical  (history.py: sequence similarity over seed cases)
                                   ├─ sequential  (history.py: Markov chain, outcomes absorbing)
                                   ├─ behavioral  (Phase 1 engines/behavior.py per character + profiles)
                                   ├─ statistical (seed + app base rates)
                                   └─ combined    (weights.py versioned config)
   unknown detector · what-would-change · three outcomes
   sealed.py (hash chain, append-only) ─> dashboard.py (Brier, calibration) ─> learning.py (held-out tuning)
   tree.py (future tree) · selfpredict.py (blind mode) · legal.py (consent)
```

See `docs/DECISIONS.md` #14–28 for the reasoning behind each piece.

