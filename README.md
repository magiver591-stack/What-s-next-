# What-s-next-

> **WHAT'S NEXT — Understand the pattern. Explore the possibilities. Anticipate the future.**

What's Next is a behavioral prediction and interactive simulation platform. It answers one question:

**Based on everything we know about a subject and their circumstances, what is most likely to happen next?**

It is **not** a chatbot wrapper. Predictions come from its own structured behavioral engine: character profiles, situation analysis, candidate actions, impossibility filtering, transparent likelihood scoring, a Chaos Index for sensitivity, and an Accuracy Lab that measures whether the engine beats chance. A language model is optional and may only help with wording; it never sets scores or rankings.

Predictions are never presented as guaranteed outcomes, and probabilities are not yet statistically validated.

## Status: Phase 1 prototype

| Module | Status |
|---|---|
| Character Engine (profiles, 0–1 trait sliders, unknowns stay unknown) | ✅ |
| Scenario Engine (situation, people, environment, constraints, 7 time horizons) | ✅ |
| Behavioral / Probability Engine (rule-based, explained, ranked) | ✅ |
| Chaos Index (sensitivity stub: Patterns → Pressure → Drift → Divergence) | ✅ stub |
| Accuracy Lab (save, record outcome, Brier score vs uniform baseline, engine version) | ✅ |
| Optional LLM narration layer (off by default) | ✅ |
| Web UI (single page, served by the API) | ✅ |
| Mirror Mode, Reverse Timeline, Alternate Futures, simulations… | Phase 2+ — see [docs/ROADMAP.md](docs/ROADMAP.md) |

## Run it

Requires Python 3.10+.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn whats_next.main:app --reload
```

Open http://127.0.0.1:8000 for the lab UI, or http://127.0.0.1:8000/docs for the interactive API.

On first start the database (`whats_next.db`, SQLite) is created and seeded with three **fictional** test characters: Nova Reyes (impulsive risk-taker), Theo Marsh (careful planner), and Ash (deliberately sparse profile, to show how unknowns widen uncertainty). Set `WHATSNEXT_SEED=false` to skip.

### Try it

1. **Make a Prediction** → pick Nova and Theo → describe: *"Her manager publicly insults her work and says she can't handle the new contract"* → horizon *next 10 minutes* → run. Same situation, different people, different predictions.
2. Switch the horizon to *long term* and watch uncertainty widen.
3. **Accuracy Lab** → record what actually happened → see Brier score vs. a uniform guess.

### Tests

```bash
pytest
```

## Configuration

All settings come from environment variables (see `.env.example`). Never commit `.env` or keys.

| Variable | Default | Purpose |
|---|---|---|
| `WHATSNEXT_DB` | `whats_next.db` | SQLite file path |
| `WHATSNEXT_SEED` | `true` | Seed fictional characters into an empty DB |
| `WHATSNEXT_LLM_ENABLED` | `false` | Turn on the optional narration layer |
| `WHATSNEXT_LLM_API_KEY` | – | Read from env only |
| `WHATSNEXT_LLM_BASE_URL` | OpenAI | Any OpenAI-compatible endpoint |
| `WHATSNEXT_LLM_MODEL` | `gpt-4o-mini` | Model name |

## Project layout

```
whats_next/
  main.py            FastAPI app + routes
  schemas.py         Pydantic models (unknown = null, never guessed)
  db.py              SQLite schema and access
  config.py          env settings, ENGINE_VERSION
  llm.py             optional pluggable LLM (disabled by default)
  seed.py            fictional sample characters
  engines/
    character.py     Character Engine
    scenario.py      Scenario Engine + horizon uncertainty model
    actions.py       candidate action library (hand-set priors)
    behavior.py      Behavioral / Probability Engine
    chaos.py         Chaos Index (stub)
    accuracy.py      Accuracy Lab
  static/index.html  single-page UI
tests/               pytest suite
docs/                architecture, roadmap, decisions, schema
```

## Docs

- [Architecture](docs/ARCHITECTURE.md)
- [Roadmap](docs/ROADMAP.md)
- [Decisions log](docs/DECISIONS.md)
- [Database schema](docs/SCHEMA.md)

## Ethics and privacy

- Profiles are for yourself, fictional characters, historical figures, or people who consent.
- Unknown information stays unknown. The engine reports it as missing instead of inventing it.
- Development uses fictional characters and synthetic scenarios only.
- The engine learns only from outcomes the user confirms and chooses to apply, never from mere agreement.

This repository is private. Do not publish, deploy, or add services without the project owner's permission.
