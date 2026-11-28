"""Forecast categories: outcome spaces, stage vocabularies, unknown variables.

Every number in this file is an EXPERIMENTAL hand-set prior (labeled as such in
API output). The Accuracy Lab and the learning loop exist to test them.

- outcomes: mutually exclusive modeled outcomes. Every forecast also carries
  "other" (not modeled) so probabilities stay honest and Brier scores are fair.
- action_affinity: how Phase 1 behavioral actions map onto outcomes (behavioral engine).
- profile_affinity: soft nudge from behavioral profiles (behavioral engine).
- variables: high-impact unknowns. Each answer carries likelihood ratios on
  outcomes. change_kind says what kind of change flipping it would be:
  "real_world" (circumstances change) or "user_action" (the user can do it).
  Learning the answer to an unanswered variable is always "new_evidence".
"""

from __future__ import annotations

OTHER = "other"

CATEGORIES: dict[str, dict] = {
    "business": {
        "label": "Business / organization",
        "outcomes": {
            "thrives": {
                "label": "Thrives or grows",
                "action_affinity": {"calculated_risk": 1.0, "creative_workaround": 0.8, "plan_carefully": 0.5},
                "profile_affinity": {"driver": 0.4, "analyzer": 0.2},
            },
            "recovers": {
                "label": "Hits trouble but recovers",
                "action_affinity": {"plan_carefully": 0.8, "seek_support": 0.7, "creative_workaround": 0.5},
                "profile_affinity": {"analyzer": 0.3, "stabilizer": 0.2},
            },
            "declines_or_fails": {
                "label": "Declines, fails, or is broken up",
                "action_affinity": {"keep_routine": 0.9, "withdraw": 0.8, "impulsive_move": 0.6, "emotional_outburst": 0.4},
                "profile_affinity": {"stabilizer": 0.2},
            },
        },
        "stages": [
            "market_leadership", "rapid_growth", "disruptive_technology_emerges", "core_business_protected",
            "adapts_to_disruption", "overextension", "hidden_risk_or_misconduct", "public_scrutiny",
            "revenue_decline", "financial_crisis", "leadership_change", "strategic_refocus",
            "external_rescue", "rescue_fails",
        ],
        "variables": [
            {
                "key": "cash_runway", "impact": 0.8, "change_kind": "real_world",
                "question": "How long can the organization keep operating on its cash and financing?",
                "why": "Runway decides whether there is time for a turnaround; most collapses in the seed cases follow a financial crisis.",
                "answers": {
                    "under_6_months": {"declines_or_fails": 1.8, "recovers": 0.8, "thrives": 0.6},
                    "6_to_18_months": {},
                    "over_18_months": {"declines_or_fails": 0.6, "recovers": 1.2, "thrives": 1.3},
                },
            },
            {
                "key": "adapting_to_shift", "impact": 0.7, "change_kind": "user_action",
                "question": "Is it actively investing in the new technology or market shift (even at the cost of its old business)?",
                "why": "Kodak vs Fujifilm and Blockbuster vs Netflix diverged on exactly this step.",
                "answers": {
                    "yes": {"thrives": 1.5, "recovers": 1.2, "declines_or_fails": 0.6},
                    "no": {"thrives": 0.7, "declines_or_fails": 1.5},
                },
            },
            {
                "key": "new_leadership_plan", "impact": 0.5, "change_kind": "real_world",
                "question": "Is new leadership or a concrete turnaround plan in place?",
                "why": "Several recoveries followed leadership change - but Nokia shows it is not sufficient.",
                "answers": {
                    "yes": {"recovers": 1.4, "declines_or_fails": 0.8},
                    "no": {"recovers": 0.8, "declines_or_fails": 1.15},
                },
            },
            {
                "key": "outside_rescue", "impact": 0.6, "change_kind": "real_world",
                "question": "Is an outside rescue (investor, lender, government, buyer) realistically available?",
                "why": "Chrysler (rescued) and Lehman (not rescued) had similar crisis sequences and opposite outcomes.",
                "answers": {
                    "yes": {"recovers": 1.5, "declines_or_fails": 0.7},
                    "no": {"recovers": 0.8, "declines_or_fails": 1.3},
                },
            },
        ],
    },
    "conflict": {
        "label": "Conflict / standoff / negotiation",
        "outcomes": {
            "escalation": {
                "label": "Escalates (open conflict)",
                "action_affinity": {"confront": 1.0, "emotional_outburst": 0.8, "impulsive_move": 0.6},
                "profile_affinity": {"driver": 0.4},
            },
            "negotiated_resolution": {
                "label": "Resolved by negotiation or one side backing down",
                "action_affinity": {"seek_support": 0.8, "plan_carefully": 0.7, "creative_workaround": 0.5},
                "profile_affinity": {"stabilizer": 0.3, "analyzer": 0.2, "influencer": 0.2},
            },
            "stalemate": {
                "label": "Freezes into a stalemate",
                "action_affinity": {"keep_routine": 0.8, "withdraw": 0.7},
                "profile_affinity": {"stabilizer": 0.2},
            },
        },
        "stages": [
            "prolonged_tension", "provocation", "territorial_demand", "ultimatum", "military_mobilization",
            "alliance_obligations_invoked", "blockade", "military_standoff", "backchannel_communication",
            "third_party_mediation", "mediation_fails", "concession_by_one_side", "mutual_concession",
            "ceasefire", "armed_hostilities", "negotiations_drag_on",
        ],
        "variables": [
            {
                "key": "backchannel_open", "impact": 0.7, "change_kind": "real_world",
                "question": "Is there a private, working line of communication between the sides?",
                "why": "In the Cuban Missile Crisis private contacts preceded the settlement; in July 1914 diplomacy failed.",
                "answers": {
                    "yes": {"negotiated_resolution": 1.6, "escalation": 0.65},
                    "no": {"escalation": 1.3, "negotiated_resolution": 0.8},
                },
            },
            {
                "key": "face_saving_exit", "impact": 0.6, "change_kind": "user_action",
                "question": "Does each side have a way to back down without public humiliation?",
                "why": "Mutual concessions that let both sides claim something appear in several resolved cases.",
                "answers": {
                    "yes": {"negotiated_resolution": 1.5, "escalation": 0.7},
                    "no": {"escalation": 1.3, "stalemate": 1.1},
                },
            },
            {
                "key": "third_party_mediator", "impact": 0.5, "change_kind": "real_world",
                "question": "Is a trusted third party actively mediating?",
                "why": "Mediation preceded Camp David and Good Friday - but failed before the Falklands War.",
                "answers": {
                    "yes": {"negotiated_resolution": 1.35, "stalemate": 1.1, "escalation": 0.8},
                    "no": {"escalation": 1.1},
                },
            },
            {
                "key": "allies_committed", "impact": 0.5, "change_kind": "real_world",
                "question": "Are outside allies committed to join if fighting starts?",
                "why": "Interlocking alliances turned a regional crisis into a world war in 1914.",
                "answers": {
                    "yes": {"escalation": 1.4, "negotiated_resolution": 0.85},
                    "no": {"escalation": 0.85},
                },
            },
        ],
    },
    "interpersonal": {
        "label": "Relationship / interpersonal",
        "outcomes": {
            "escalates": {
                "label": "Tension escalates",
                "action_affinity": {"confront": 1.0, "emotional_outburst": 1.0, "impulsive_move": 0.4},
                "profile_affinity": {"driver": 0.3, "influencer": 0.15},
            },
            "reconciles": {
                "label": "They talk it through and reconcile",
                "action_affinity": {"seek_support": 0.9, "plan_carefully": 0.5, "creative_workaround": 0.4},
                "profile_affinity": {"stabilizer": 0.3, "influencer": 0.2},
            },
            "drifts_apart": {
                "label": "They avoid it and drift apart",
                "action_affinity": {"withdraw": 1.0, "go_somewhere": 0.6, "rest_recover": 0.4, "keep_routine": 0.3},
                "profile_affinity": {"analyzer": 0.2},
            },
        },
        "stages": [
            "close_bond", "misunderstanding", "public_criticism", "broken_promise", "silent_treatment",
            "third_party_takes_sides", "apology_offered", "apology_rejected", "direct_conversation", "distance_grows",
        ],
        "variables": [
            {
                "key": "direct_conversation", "impact": 0.7, "change_kind": "user_action",
                "question": "Has a calm, direct conversation about the issue happened yet?",
                "why": "Without one, both sides act on assumptions about each other.",
                "answers": {
                    "yes": {"reconciles": 1.5, "escalates": 0.7},
                    "no": {"escalates": 1.15, "drifts_apart": 1.15},
                },
            },
            {
                "key": "others_taking_sides", "impact": 0.5, "change_kind": "real_world",
                "question": "Are friends, family, or colleagues taking sides?",
                "why": "Audiences raise the cost of backing down.",
                "answers": {"yes": {"escalates": 1.4}, "no": {}},
            },
            {
                "key": "shared_stakes", "impact": 0.6, "change_kind": "real_world",
                "question": "Do both have strong reasons to keep the relationship (family, work, shared home)?",
                "why": "Shared stakes keep people at the table even when it is uncomfortable.",
                "answers": {
                    "yes": {"reconciles": 1.4, "drifts_apart": 0.7},
                    "no": {"drifts_apart": 1.4},
                },
            },
        ],
    },
    "general": {
        "label": "General situation",
        "outcomes": {
            "status_quo": {
                "label": "Things stay roughly the same",
                "action_affinity": {"keep_routine": 1.0, "withdraw": 0.5, "rest_recover": 0.4},
                "profile_affinity": {"stabilizer": 0.3},
            },
            "positive_change": {
                "label": "Changes for the better",
                "action_affinity": {"plan_carefully": 0.8, "calculated_risk": 0.7, "creative_workaround": 0.7, "seek_support": 0.5},
                "profile_affinity": {"driver": 0.2, "analyzer": 0.2},
            },
            "negative_change": {
                "label": "Changes for the worse",
                "action_affinity": {"impulsive_move": 0.7, "emotional_outburst": 0.8, "confront": 0.4},
                "profile_affinity": {},
            },
        },
        "stages": ["stable_period", "new_pressure", "new_opportunity", "setback", "support_arrives", "decision_point"],
        "variables": [
            {
                "key": "resources_available", "impact": 0.6, "change_kind": "real_world",
                "question": "Are the money, time, and help needed to act actually available?",
                "why": "Means constrain what is possible regardless of intentions.",
                "answers": {
                    "yes": {"positive_change": 1.3, "negative_change": 0.8},
                    "no": {"status_quo": 1.2, "negative_change": 1.2, "positive_change": 0.7},
                },
            },
            {
                "key": "clear_plan", "impact": 0.5, "change_kind": "user_action",
                "question": "Is there a concrete, written next step with a date?",
                "why": "Specific if-then plans are associated with better follow-through (see research notes).",
                "answers": {"yes": {"positive_change": 1.35}, "no": {"status_quo": 1.2}},
            },
        ],
    },
}


def get_category(key: str) -> dict:
    if key not in CATEGORIES:
        raise KeyError(key)
    return CATEGORIES[key]


def outcome_keys(category: str, include_other: bool = True) -> list[str]:
    keys = list(CATEGORIES[category]["outcomes"])
    return keys + [OTHER] if include_other else keys


def variable(category: str, key: str) -> dict | None:
    return next((v for v in CATEGORIES[category]["variables"] if v["key"] == key), None)


def public_meta() -> dict:
    out = {}
    for k, c in CATEGORIES.items():
        out[k] = {
            "label": c["label"],
            "outcomes": [{"key": ok, "label": o["label"]} for ok, o in c["outcomes"].items()] + [{"key": OTHER, "label": "Something not modeled"}],
            "stages": c["stages"],
            "variables": [
                {"key": v["key"], "question": v["question"], "why": v["why"], "answers": list(v["answers"]), "impact": v["impact"], "change_kind": v["change_kind"]}
                for v in c["variables"]
            ],
        }
    return out
