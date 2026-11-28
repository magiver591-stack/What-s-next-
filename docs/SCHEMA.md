# Database Schema (SQLite, Phase 1)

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
