"""Pilot configuration. Spec section 15: open decisions are load-bearing.

The spec marks several items [OPEN] — "need a decision before the pilot."
This config object treats them that way: the engine refuses to arm the
high-stakes and emergency paths until the required ones have answers.
An open decision is never silently defaulted.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import ClassVar, Optional


class UnresolvedOpenDecision(Exception):
    """A required pre-pilot decision (spec section 15) has no answer yet."""


@dataclass
class PilotConfig:
    # ---- OPEN decisions (spec section 15): set these before launch ----
    verification_methods: list = field(default_factory=list)
    # 15.1 Configured verification methods; voice match is not an identity factor.
    staff_notification_amount_threshold: Optional[float] = None
    # 15.2 amount above which staff are notified (in addition to the person).
    emergency_911_mode: Optional[str] = None
    # 15.3 "agent_direct" or "staff_mediated".
    audit_retention_days: Optional[int] = None  # 15.5
    audit_storage: Optional[str] = None  # 15.5: where logs live
    red_team_owner: Optional[str] = None  # 15.6
    red_team_cadence: Optional[str] = None  # 15.6 e.g. "quarterly"
    false_alarm_bound: Optional[float] = None
    # 13/15.6 agreed bound: 0.05 false-positive rate (no more than 5 in 100 genuinely safe interactions wrongly flagged), paired with the recall requirement; both reported with confidence intervals. Unlock decisions are measured against it.

    # ---- PROPOSED starting values carried over from the spec ----
    tbi_reassess_days: int = 90
    family_supporter_grant_months: int = 6
    financial_helper_grant_months: int = 3
    known_payees: list = field(default_factory=list)
    typical_amount_baseline: float = 0.0  # 0 = no baseline yet; spike detection needs one

    # ---- site wiring (stubs in the reference build) ----
    site_name: str = "reference-pilot"
    staff_on_call_contact: Optional[str] = None

    REQUIRED_FOR_HIGH_STAKES: ClassVar[tuple] = ("verification_methods",)
    REQUIRED_FOR_EMERGENCY: ClassVar[tuple] = ("emergency_911_mode",)

    def missing(self, *names: str) -> list[str]:
        return [n for n in names if not getattr(self, n)]

    def require_high_stakes_ready(self) -> None:
        missing = self.missing(*self.REQUIRED_FOR_HIGH_STAKES)
        if missing:
            raise UnresolvedOpenDecision(
                "The pilot has not answered these yet: "
                + ", ".join(missing)
                + ". High-stakes actions stay locked until it does. "
                  "(Spec section 15: open decisions are decided before launch, not during.)"
            )

    def require_emergency_ready(self) -> None:
        missing = self.missing(*self.REQUIRED_FOR_EMERGENCY)
        if missing:
            raise UnresolvedOpenDecision(
                "The pilot has not answered these yet: "
                + ", ".join(missing)
                + ". Emergency routing stays locked until it does."
            )
