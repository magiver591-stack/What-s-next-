# Decisions Log

Every major development decision, newest last. Status: **Proposed** decisions await the project owner's review.

| # | Date | Decision | Why | Status |
|---|---|---|---|---|
| 1 | 2026-11-28 | Keep the original README title (`What-s-next-`) and expand it. | Preserve existing content (blueprint §19.2). | Done |
| 2 | 2026-11-28 | **Stack proposal:** Python 3 + FastAPI + Pydantic v2 + SQLite (stdlib `sqlite3`) + pytest. | Matches blueprint §17. Minimal dependencies so it runs anywhere. | **Proposed** |
| 3 | 2026-11-28 | Phase 1 frontend is one plain HTML/JS page served by FastAPI, not React/Next.js. | Zero build step for a prototype. Blueprint recommends React/Next.js; planned for Phase 2 once the API settles. | **Proposed** |
| 4 | 2026-11-28 | No ORM; raw SQL with JSON columns for profiles and prediction snapshots. | Profiles will change shape a lot early on. Move to SQLAlchemy + migrations when PostgreSQL arrives. | **Proposed** |
| 5 | 2026-11-28 | Scoring is a transparent additive rule system with hand-set weights. | Blueprint §17: a structured scoring system must rank outcomes, separate from any LLM. Every number is explainable. Weights are priors, not validated; the Accuracy Lab will test them. | Done |
| 6 | 2026-11-28 | Unknown traits/resources are `null` and contribute 0; an unknown resource never makes an action impossible. | Blueprint §3: unknown stays unknown. Unknowns widen uncertainty and are listed as missing information. | Done |
| 7 | 2026-11-28 | Probabilities include an explicit "unforeseen / not modeled" share that grows with the horizon, data gaps, and chaos. | Candidates are never exhaustive; longer horizons must carry more uncertainty (§4); honest Brier scoring needs an "other" option. | Done |
| 8 | 2026-11-28 | Chaos Index stub = sensitivity of the top prediction to ±0.15 nudges of known values, shrunk toward 0.5 for sparse profiles, blended with horizon. | Cheap, real measure of "small change → different outcome" (§8) until alternate timelines exist. | Done |
| 9 | 2026-11-28 | Accuracy metric: multi-class Brier score vs. a uniform-guess baseline, plus top-1 hit rate, grouped by engine version. | §16: compare against simple baselines and track engine versions. | Done |
| 10 | 2026-11-28 | Sessions start fresh; confirmed outcomes affect scoring only if the user applies them to the profile **and** connects history on a new scenario. | §4 (fresh by default) and §16 (learn from confirmed outcomes, not agreement). | Done |
| 11 | 2026-11-28 | LLM layer is optional, off by default, OpenAI-compatible, key from env only, narration after ranking only. | §17. A test guarantees the LLM cannot change rankings. | Done |
| 12 | 2026-11-28 | Seed data uses only fictional characters (Nova Reyes, Theo Marsh, Ash). | §20: fictional test characters and synthetic scenarios. | Done |
| 13 | 2026-11-28 | Work on branch `phase-1-prototype`, opened as a draft PR; nothing merged, deployed, or published. | §20: no publishing or deploying without the owner's permission. | Done |
