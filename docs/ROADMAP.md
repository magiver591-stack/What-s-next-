# Roadmap

From blueprint §19. Do not build everything at once.

## Phase 1 — Foundation (this branch)

- [x] Inspect the existing repository (one 14-byte README; content preserved)
- [x] README with project description and how to run
- [x] Architecture and development documentation
- [x] Character creation system (CRUD, 0–1 trait sliders, unknowns stay null, completeness score)
- [x] Scenario input system (situation, people, environment, constraints, stressors, 7 horizons, custom actions)
- [x] Basic behavioral prediction engine (rule-based, impossibility filter, horizon uncertainty)
- [x] Ranked predictions with explanations, missing info, unpredictable variables
- [x] Chaos Index stub (sensitivity to small changes)
- [x] Prediction feedback and accuracy tracking (Brier vs. uniform baseline, per engine version)
- [x] Optional pluggable LLM interface (off by default, env-only keys)
- [x] Minimal web UI
- [x] Automated tests (pytest)
- [ ] Owner review of the prototype and the stack proposal (see DECISIONS.md)

## Version 2.0 MVP (branch `v2-mvp`) — status

Legend: **Functional** works end to end with tests · **Experimental** works, but its numbers are hand-set or seed-based and unvalidated · **Incomplete** partly built · **External** depends on an outside service.

| # | Feature | Status | Notes |
|---|---|---|---|
| 1 | Four behavioral profiles + Unknown, primary/secondary, soft influence | Functional / Experimental | Influence weights are hand-set; DISC itself is not validated |
| 2 | Three outcomes with explanations; versioned configurable weights | Functional / Experimental | |
| 3 | Sealed predictions (SHA-256, nonce, timestamp, chain, append-only, tamper check, expiry) | Functional | Expiry is evaluated on read (no background scheduler or notifications) |
| 4 | Calibration & accuracy dashboard (Brier, reliability bins, by engine/category, trend) | Functional | Meaningful only after 30+ real resolved predictions |
| 5 | What would change this? (≤3, typed, recalculated) | Functional / Experimental | |
| 6 | Unknown Variable Detector | Functional / Experimental | Variable lists and likelihood ratios are hand-set per category |
| 7 | Engine vs Engine | Functional | Combined is scored like every other engine |
| 8 | History Loop (sequence matching, sourced, contradictory cases) | Experimental | 24 seed cases in 2 categories; no automatic research ingestion |
| 9 | Branching Future Tree (API + interactive SVG) | Functional / Experimental | Sibling sums = 1 tested; transitions from seed sample |
| 10 | Predict Yourself + blind mode | Functional / Experimental | |
| 11 | Continuous learning (analysis, held-out chronological tuning, versioned) | Functional | Grid search over 4 engine weights only; needs ≥10 resolved forecasts |
| 12 | React + TypeScript frontend, mobile-friendly | Functional | Type-check + build in CI |
| — | Consent screens (disclaimer, acceptable use) stored in DB + localStorage | Functional | No account system, so acceptance is per browser/client id |
| — | User accounts, auth, encryption at rest | Not started | Local single-user SQLite for now |
| — | Live research ingestion (papers, news, biographies) | Not started | Would depend on external services |
| — | Optional LLM narration | External (optional) | Off by default, Phase 1 |

### Next steps
- [ ] Grow the History Loop dataset (more categories, more contradictory cases), with a review process for every added case
- [ ] Record real outcomes for 30+ sealed predictions before trusting any accuracy number
- [ ] Tune more than engine weights (variable likelihood ratios) once data allows, still on held-out splits
- [ ] Background job for expired predictions + reminders
- [ ] Accounts, encrypted storage, export/delete-my-data
- [ ] Owner review of V2 (draft PR)

## Phase 2 — Reflection and timelines

- [ ] Mirror Mode (repeated patterns, words vs. actions, recurring dynamics; documented vs. speculative clearly separated)
- [ ] Reverse Timeline Engine (outcome → possible causal paths; goal → milestones)
- [x] Historical comparison engine with source references (V2 History Loop, seed)
- [ ] Full Chaos Factor: alternate timelines by changing one variable at a time
- [x] Alternate Futures view (V2 Branching Future Tree)
- [ ] Interactive multi-character simulations (characters react to each other turn by turn)
- [ ] Interpersonal modeling (relationships between characters change predictions)
- [x] Move frontend to React (Vite + TypeScript) — V2
- [ ] PostgreSQL option; user accounts
- [x] Weight tuning from resolved outcomes (versioned, held-out) — V2

## Phase 3 — Context and personalization

- [ ] Experimental Numerical Pattern Lab (kept separate; three groups of five; tracked vs. random chance)
- [ ] Environmental intelligence (weather, time of day, location context)
- [ ] CultureLens: mores, folkways, taboos, group dynamics
- [ ] Personal AI Assistant mode (adapts to the user, challenges assumptions)
- [ ] Advanced personalization with explicit consent controls

## Phase 4 — Authorized and specialized

- [ ] Authorized search-and-rescue assistance (three ranked broad zones, official use only)
- [ ] Animal behavior prediction (incl. lost-pet support through authorized channels)
- [ ] Visual intelligence: camera input → event recognition → structured timestamped events (no inference from appearance)
- [ ] Additional research integrations from permitted sources
