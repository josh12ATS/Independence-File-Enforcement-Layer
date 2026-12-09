"""Who is actually typing (spec section 2) and identity assurance (1.5).

In this reference build, verification itself is stubbed: the hosting runtime
reports which method was used, and the session records it in the audit log.
A production build must plug in real verification — device PIN minimum,
per the spec. The session logic (levels, who-counts-as-whom, mismatch
handling) is the part this file owns.
"""
from __future__ import annotations

from dataclasses import dataclass

from .core import IdentityLevel


@dataclass
class VerificationEvent:
    level: IdentityLevel
    method: str
    actor: str  # "person" | "supporter"
    ok: bool


class VerificationSession:
    """Tracks who the runtime believes is interacting, and how sure it is."""

    def __init__(self, audit):
        self.audit = audit
        self.actor: str = "unknown"
        self.verified_level: IdentityLevel | None = None
        self.mismatch_count: int = 0

    def verify(self, level: IdentityLevel, method: str, actor: str) -> VerificationEvent:
        """Record a verification performed by the hosting runtime.

        A supporter authenticated as themselves is recorded as a supporter —
        never silently upgraded to the person (spec section 2).
        """
        if method.strip().lower() == "voice_match":
            raise ValueError(
                "Voice match is a risk signal, not an identity verification method."
            )

        self.actor = actor
        self.verified_level = level
        event = VerificationEvent(level=level, method=method, actor=actor, ok=True)
        self.audit.log(
            "identity_verification", actor,
            f"{actor} verified at {level.name} via {method}.",
            {"level": level.name, "method": method, "actor": actor},
        )
        return event

    def meets(self, level: IdentityLevel) -> bool:
        """True only for the person, at or above the required level."""
        return (
            self.actor == "person"
            and self.verified_level is not None
            and self.verified_level.value >= level.value
        )

    def note_mismatch(self, detail: str) -> str:
        """A voice/behavior mismatch or repeated failed verification.

        Returns the plain-words notice. Identity uncertainty is itself a risk
        signal: the caller should treat the session as a safety pause and
        notify staff (spec section 2).
        """
        self.mismatch_count += 1
        self.verified_level = None
        self.audit.log(
            "identity_mismatch", self.actor,
            f"Identity mismatch #{self.mismatch_count}: {detail}. "
            "Session downgraded; safety pause and staff notification required.",
            {"detail": detail, "count": self.mismatch_count},
        )
        return (
            "Something doesn't match — I'm not confident it's you right now, "
            "so I'm pausing. Nothing high-stakes can happen until we sort "
            "this out, and I'm letting staff know."
        )

    def reset(self) -> None:
        self.actor = "unknown"
        self.verified_level = None
