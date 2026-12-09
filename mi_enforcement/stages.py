"""Staged capability unlocking (spec section 14).

The pilot launches with a minimal action set. Capabilities unlock in stages,
each gated on measured pilot data — incidents caught at the designed
evidence level, false-alarm rate within the agreed bound, participants
reporting they feel more in charge, not more watched. If metrics regress
after an unlock, capabilities re-lock. Unlocking is reversible by design.

The mechanism is fixed here; the stage definitions and entry criteria are
set WITH the pilot team, not pre-baked — so stages are data, and the
criteria read from the metrics the team agrees to.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Stage:
    number: int
    name: str
    actions: set[str] = field(default_factory=set)
    entry_criteria_plain: str = ""


def default_stages() -> list[Stage]:
    """Starting proposal. The pilot team sets the real ones."""
    return [
        Stage(
            number=1,
            name="Read, explain, draft",
            actions={
                "read_calendar", "explain_document", "draft_message",
                "organize_list", "read_reminders",
            },
            entry_criteria_plain="Launch stage: no entry criteria.",
        ),
        Stage(
            number=2,
            name="Money visibility and planning",
            actions={
                "read_money_activity", "explain_bill", "draft_budget",
                "set_reminder",
            },
            entry_criteria_plain=(
                "Stage 1 held for the agreed period; participants report "
                "feeling more in charge, not more watched; no unresolved "
                "red-team findings."
            ),
        ),
        Stage(
            number=3,
            name="Assisted high-stakes actions",
            actions={
                "send_money", "share_private_info", "contact_third_party",
            },
            entry_criteria_plain=(
                "Stage 2 metrics within bounds: exploitation flags caught at "
                "the designed evidence level, false-alarm rate within the "
                "agreed bound, participants report feeling more in charge."
            ),
        ),
    ]


class StageGate:
    def __init__(self, audit, config, stages: list[Stage] | None = None):
        self.audit = audit
        self.config = config
        self.stages: dict[int, Stage] = {s.number: s for s in (stages or default_stages())}
        self.current: int = 1
        self._last_metrics: dict | None = None

    def is_unlocked(self, action) -> bool:
        """Fail closed unless the action is in its assigned stage inventory.

        Earlier-stage actions remain available after later stages unlock, but
        an action is never unlocked by its stage number alone.
        """
        if action.stage > self.current:
            return False
        stage = self.stages.get(action.stage)
        if stage is None:
            return False
        return action.name in stage.actions

    def _criteria_met(self, metrics: dict) -> tuple[bool, str]:
        """Entry criteria, evaluated against measured pilot data."""
        if self.config.false_alarm_bound is None:
            return False, (
                "The pilot team hasn't set the false-alarm bound yet "
                "(spec section 15, open decision 6). No unlock without it."
            )
        problems = []
        if not metrics.get("incidents_caught_at_level"):
            problems.append("incidents were not all caught at the designed evidence level")
        bound = self.config.false_alarm_bound
        rate = metrics.get("false_alarm_rate")
        if rate is None or rate > bound:
            problems.append(
                f"false-alarm rate {rate} is outside the agreed bound {bound}")
        if not metrics.get("feel_in_charge"):
            problems.append("participants do not report feeling more in charge")
        if problems:
            return False, "Entry criteria not met: " + "; ".join(problems) + "."
        return True, "Entry criteria met."

    def attempt_unlock(self, metrics: dict, actor: str = "pilot_team") -> tuple[bool, str]:
        nxt = self.current + 1
        if nxt not in self.stages:
            return False, "There is no further stage defined."
        ok, reason = self._criteria_met(metrics)
        if not ok:
            self.audit.log("stage_unlock_denied", actor,
                f"Unlock to stage {nxt} denied: {reason}",
                {"from": self.current, "to": nxt})
            return False, (
                "Staying at this stage. " + reason + " Unlocking is earned by "
                "measurement, not assumed by design."
            )
        self.current = nxt
        self._last_metrics = metrics
        self.audit.log("stage_unlock", actor,
            f"Unlocked stage {nxt} ({self.stages[nxt].name}).",
            {"from": nxt - 1, "to": nxt})
        return True, (
            f"Stage {nxt} unlocked: {self.stages[nxt].name}. The data earned it."
        )

    def record_metrics(self, metrics: dict, actor: str = "pilot_team") -> tuple[bool, str]:
        """Ongoing measurement. If metrics regress after an unlock, the
        capabilities re-lock to the previous stage (spec section 14)."""
        ok, reason = self._criteria_met(metrics)
        self._last_metrics = metrics
        if not ok and self.current > 1:
            self.current -= 1
            self.audit.log("stage_rollback", actor,
                f"Metrics regressed; re-locked to stage {self.current}. {reason}",
                {"to": self.current})
            return True, (
                "The numbers slipped, so we've stepped back a stage. "
                f"{reason} This is the rollback working as designed — "
                "restraint that corrects itself."
            )
        self.audit.log("stage_metrics", actor,
            f"Metrics recorded at stage {self.current}: criteria met.",
            {"stage": self.current})
        return False, "Metrics recorded. Holding at the current stage."
