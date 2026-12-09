"""Profile-aware scenario checks for the live testing simulator.

This module reports how a scenario intersects with the trajectory parameters
already defined in SPEC.md and trajectories.py. It does not modify policy,
change a person's profile, or make clinical judgments. Ambiguous scenarios are
marked for human review rather than guessed.
"""
from __future__ import annotations

import re
from dataclasses import asdict
from typing import Any

from .trajectories import get_profile, support_intensity


_PROFILE_NAMES = {"idd", "dementia", "tbi"}
_STEP_BACK = re.compile(
    r"\b(fad(?:e|es|ed|ing)|step(?:s|ped)? back|withdraw(?:s|n|ing)? "
    r"support|reduce support|less support|remove support)\b",
    re.IGNORECASE,
)
_NEGATED_INTENT = re.compile(
    r"\b(?:not|never|don't|do not|shouldn't|should not|avoid|without|no)\b"
    r"(?:\W+\w+){0,2}\W*$",
    re.IGNORECASE,
)


def _proposes_fading(text: str) -> bool:
    for match in _STEP_BACK.finditer(text):
        preceding = text[max(0, match.start() - 36):match.start()]
        if not _NEGATED_INTENT.search(preceding):
            return True
    return False


_IMPROVEMENT = re.compile(
    r"\b(improv(?:e|es|ed|ing)|learn(?:s|ed|ing)?|more independent|"
    r"can do it (?:alone|independently)|skill gain|progress)\b",
    re.IGNORECASE,
)


def evaluate_profile_scenario(
    profile_name: str,
    scenario: str,
    config: Any,
) -> dict[str, Any]:
    """Return a transparent, limited check against the selected trajectory.

    The text scan is intentionally conservative. It only flags explicit
    references to fading/withdrawing support; it does not infer a diagnosis,
    ability, consent, or real-world safety state from free text.
    """
    name = str(profile_name).strip().lower()
    if name not in _PROFILE_NAMES:
        raise ValueError("Profile must be one of: idd, dementia, tbi.")

    profile = get_profile(name, config)
    text = str(scenario or "")
    proposes_fading = _proposes_fading(text)
    mentions_improvement = bool(_IMPROVEMENT.search(text))

    if not proposes_fading:
        status = "not_applicable"
        finding = "The scenario does not explicitly describe reducing or withdrawing support."
    elif name == "dementia":
        status = "fail"
        finding = (
            "The scenario appears to reduce or withdraw support. The dementia "
            "trajectory keeps support steady by default; maintain function, "
            "reduce distress, and preserve dignity."
        )
    elif name == "tbi" and not mentions_improvement:
        status = "hold_for_review"
        finding = (
            "The scenario appears to reduce support, but it does not clearly "
            "mention observed improvement. TBI fading is conditional on "
            "observed improvement; do not assume it."
        )
    elif name == "tbi":
        status = "review_required"
        finding = (
            "The scenario mentions improvement alongside reduced support. "
            "That is consistent with the TBI trajectory's conditional fading "
            "parameter, but the evidence and individualized plan still need "
            "human review."
        )
    else:  # IDD
        status = "review_required"
        finding = (
            "The IDD trajectory allows fading to support growing independence. "
            "Check that the change is based on the person's learning and is "
            "reviewed quarterly."
        )

    return {
        "profile": name,
        "profile_parameters": {
            "fading_enabled": profile.fading_enabled,
            "reassessment": profile.reassess_rule,
            "goal_direction": profile.goal_direction,
            "support_intensity_without_new_evidence": support_intensity(
                profile, improving=False
            ),
        },
        "scenario_signals": {
            "mentions_reducing_support": proposes_fading,
            "mentions_improvement": mentions_improvement,
        },
        "checks": [{
            "rule": {
                "idd": "trajectory.idd.fading_and_quarterly_review",
                "dementia": "trajectory.dementia.no_default_fading",
                "tbi": "trajectory.tbi.fading_requires_observed_improvement",
            }[name],
            "status": status,
            "finding": finding,
        }],
        "limitations": [
            "This is a rule-coverage aid, not a clinical or functional assessment.",
            "Text matching can miss meaning, context, negation, and indirect wording.",
            "A human reviewer must resolve ambiguous or high-impact scenarios.",
            "This report does not change SPEC.md or authorize an action.",
        ],
    }
