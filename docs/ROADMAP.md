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

## Phase 2 — Reflection and timelines

- [ ] Mirror Mode (repeated patterns, words vs. actions, recurring dynamics; documented vs. speculative clearly separated)
- [ ] Reverse Timeline Engine (outcome → possible causal paths; goal → milestones)
- [ ] Historical comparison engine with source references
- [ ] Full Chaos Factor: alternate timelines by changing one variable at a time
- [ ] Alternate Futures view (branching timeline UI)
- [ ] Interactive multi-character simulations (characters react to each other turn by turn)
- [ ] Interpersonal modeling (relationships between characters change predictions)
- [ ] Move frontend to React/Next.js; PostgreSQL option; user accounts
- [ ] Weight tuning from Accuracy Lab data (versioned engines, A/B against baseline)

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
