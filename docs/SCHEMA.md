# Database Schema (SQLite, Phase 1 + V2)

Defined in `whats_next/db.py`. JSON columns hold Pydantic models serialized with `model_dump(mode="json")`. PostgreSQL (with JSONB) is planned for production.

## characters
| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| name | TEXT | |
| data | TEXT (JSON) | Full `CharacterIn` profile |
| outcome_history | TEXT (JSON) | List of `OutcomeMemory` the user applied from the Accuracy Lab |
| created_at / updated_at | TEXT | ISO 8601 UTC |

### Profile (`CharacterIn`, JSON)
- `name`, `kind` (`self` · `fictional` · `historical` · `consenting_person`), `age`, `occupation`, `background`, `notes`
- `traits` — each 0..1 or `null` (unknown): `risk_tolerance`, `impulsiveness`, `creativity`, `sociability`, `conscientiousness`, `emotional_stability`, `agreeableness`, `curiosity`, `assertiveness`, `optimism`
- `resources` — each 0..1 or `null`: `money`, `energy`, `time`, `social_support`, `health`
- lists of text: `skills`, `habits`, `goals`, `fears`, `values`, `triggers`, `strengths`, `weaknesses`, `known_patterns`, `previous_decisions`
- `relationships`: `[{name, type, closeness (0..1|null)}]`
- `behavior_profile` (V2): `{primary, secondary, basis}`; profiles `driver` · `influencer` · `stabilizer` · `analyzer` · `unknown` (default). Secondary requires a primary and must differ.

## scenarios
| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| data | TEXT (JSON) | `ScenarioIn`: description, character_ids, other_people, environment {setting, public, constraints[], stressors[]}, horizon, custom_actions[], connect_history |
| created_at | TEXT | |

Horizons: `next_minute`, `next_10_minutes`, `next_hour`, `next_24_hours`, `next_week`, `next_month`, `long_term`.
Constraints: `alone`, `no_money_access`, `no_communication`, `no_transport`, `physically_restricted`, `must_stay_put`.

## predictions
One row per character per saved scenario.
| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| scenario_id | INTEGER FK → scenarios (cascade) | |
| character_id | INTEGER | nullable link; snapshot keeps the data even if the character is deleted |
| character_name | TEXT | |
| horizon | TEXT | |
| engine_version | TEXT | e.g. `0.1.0-rules` |
| input_snapshot | TEXT (JSON) | `{scenario, character}` exactly as used ("available information") |
| output | TEXT (JSON) | ranked actions with probabilities, scores, factors, explanations; unforeseen share; removed options; missing info; unpredictables; chaos; confidence |
| created_at | TEXT | |

## outcomes
At most one per prediction.
| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| prediction_id | INTEGER UNIQUE FK → predictions (cascade) | |
| actual_key | TEXT | a ranked action key or `unforeseen` |
| actual_description | TEXT | free text |
| explanation | TEXT | why the prediction was right/wrong |
| overlooked | TEXT (JSON) | variables the engine missed |
| top1_hit | INTEGER (0/1) | |
| prob_of_actual | REAL | probability the engine gave to what happened |
| brier | REAL | Σ (pᵢ − oᵢ)² over ranked options + unforeseen; 0 best, 2 worst |
| baseline_brier | REAL | uniform guess over same options = 1 − 1/N |
| applied_to_profile | INTEGER (0/1) | user chose to let this inform the profile |
| recorded_at | TEXT | |

Indexes: `predictions(scenario_id)`, `predictions(character_id)`.

---

# V2 tables

All created with `CREATE TABLE IF NOT EXISTS`, so existing Phase 1 databases upgrade in place.

## weight_configs
Versioned experimental weights. Never updated in place.
| Column | Type | Notes |
|---|---|---|
| version | TEXT PK | e.g. `v2.0.0-default`, `v2.0.1-tuned`, `v2.0.2-manual` |
| config | TEXT (JSON) | `engine_weights{historical, sequential, behavioral, statistical}`, `other_reserve_base`, `unknown_widening_per_impact`, `unknown_widening_cap`, `plausibility_floor`, `behavioral_temperature`, `historical_laplace`, `profile_weight` |
| source | TEXT | `default` · `manual` · `tuned` |
| parent | TEXT | version it was derived from |
| status | TEXT | `default` · `manual` · `accepted` (eligible to be active) or `rejected` |
| metrics | TEXT (JSON) | tuning split (train/holdout ids), train and held-out Brier for active vs candidate |
| created_at | TEXT | |
Active version = newest row with status default/manual/accepted.

## sealed_predictions (append-only)
| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| kind | TEXT | `forecast` · `self` |
| category | TEXT | forecast category or `self` |
| title | TEXT | |
| blind | INTEGER | 1 = hidden until the outcome is recorded |
| payload | TEXT | canonical JSON (sorted keys, compact) of the full engine output: three outcomes, every engine's distribution, unknown variables, combine inputs |
| nonce | TEXT | 32 random bytes, hex |
| sealed_at | TEXT | ISO 8601 UTC |
| expires_at | TEXT | when the outcome should be verified (default from horizon) |
| prev_hash | TEXT | hash of the previous record (`0`×64 for the first) |
| hash | TEXT UNIQUE | `sha256(canonical_json({kind, category, title, blind, payload, nonce, sealed_at, expires_at, prev_hash, weights_version, engine_version}))` |
| weights_version, engine_version | TEXT | |
Triggers `sealed_predictions_no_update` / `_no_delete` abort any UPDATE or DELETE. Status is derived: `resolved` (has outcome), `awaiting_verification` (past expires_at), `open`.

## sealed_outcomes (append-only)
| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| sealed_id | INTEGER UNIQUE FK → sealed_predictions | one outcome per prediction |
| actual_key | TEXT | an outcome key (forecast) or `option_N` / `other` (self) |
| notes | TEXT | |
| overlooked | TEXT (JSON) | variables the user says were missed |
| recorded_at | TEXT | |
| hash | TEXT | `sha256(canonical_json({sealed_hash, actual_key, notes, overlooked, recorded_at}))` |
Triggers forbid UPDATE / DELETE.

## consents
| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| client_id | TEXT | random id kept in the browser's localStorage (no accounts yet) |
| document | TEXT | `disclaimer` · `acceptable_use` |
| version | TEXT | document version at acceptance |
| sha256 | TEXT | hash of the exact text accepted |
| accepted_at | TEXT | ISO 8601 UTC |

## Seed data (file, not table)
`whats_next/v2/data/history_seed.json`: `cases[]` with `id, title, category, period, stages[] (ordered), outcome, summary, sources[{title, url}], contrasts_with[]`, plus `research_notes[]` (context only, never probability inputs).
