"""Fail-closed privacy controls for camera-enabled assistive devices.

This module decides what the agent is permitted to request. It does not control
Meta glasses or verify hardware state; a device adapter must apply these
controls and report confirmed state before the UI may claim capture is off.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
from typing import Mapping


class PrivacyState(str, Enum):
    RESTRICTED = "restricted"
    READY = "ready"


class PrivacyReason(str, Enum):
    STARTUP_UNVERIFIED = "startup_unverified"
    WEARER_REQUEST = "wearer_request"
    PRIVATE_SPACE = "private_space"
    PRIVATE_SPACE_UNCERTAIN = "private_space_uncertain"
    DEVICE_FAILURE = "device_failure"
    READY_CONFIRMED = "ready_confirmed"


@dataclass(frozen=True)
class CapturePolicy:
    live_view: bool
    photo: bool
    video: bool
    local_storage: bool
    cloud_upload: bool
    reason: str

    def as_dict(self) -> dict[str, bool | str]:
        return asdict(self)


class PrivacyController:
    """Policy state machine. Restrictions persist until the wearer resumes.

    device_state_confirmed means the hardware adapter has positively
    acknowledged the requested state. It must not be inferred from a command
    being sent or from an AI model's description of the scene.
    """

    _PRIVATE_SPACE_LABELS = {
        "bathroom", "restroom", "washroom", "toilet", "shower",
        "changing_room", "changing_area", "bedroom", "sleeping_area",
        "medical_exam", "medical_treatment", "clinic_exam_room",
        "personal_care", "dressing", "bathing", "private_area",
    }

    def __init__(self) -> None:
        self.state = PrivacyState.RESTRICTED
        self.reason = PrivacyReason.STARTUP_UNVERIFIED
        self.device_state_confirmed = False
        self.private_space_active = False

    def policy(self) -> CapturePolicy:
        allowed = (
            self.state is PrivacyState.READY
            and self.device_state_confirmed
            and not self.private_space_active
        )
        return CapturePolicy(
            live_view=allowed,
            photo=allowed,
            video=allowed,
            local_storage=allowed,
            cloud_upload=allowed,
            reason=self.reason.value,
        )

    def wearer_pause(self) -> CapturePolicy:
        """Honor wearer privacy commands immediately; no confirmation needed."""
        self.state = PrivacyState.RESTRICTED
        self.reason = PrivacyReason.WEARER_REQUEST
        self.device_state_confirmed = False
        return self.policy()

    def handle_wearer_command(self, command: str) -> CapturePolicy | None:
        """Recognize direct privacy commands; return None for unrelated speech."""
        normalized = " ".join(command.lower().strip().split())
        pause_phrases = (
            "don't take pictures", "do not take pictures",
            "don't take a picture", "do not take a picture",
            "stop taking pictures", "stop taking photos", "stop recording",
            "privacy mode", "camera off", "turn the camera off", "no photos",
            "don't capture this", "do not capture this", "i want privacy",
        )
        if any(phrase in normalized for phrase in pause_phrases):
            return self.wearer_pause()
        return None

    def observe_space(self, label: str, confidence: float) -> CapturePolicy:
        """Restrict in known or possibly private spaces; never capture to classify."""
        normalized = label.strip().lower().replace(" ", "_").replace("-", "_")
        try:
            score = float(confidence)
        except (TypeError, ValueError):
            score = 0.0
        if not 0.0 <= score <= 1.0:
            score = 0.0
        if normalized in self._PRIVATE_SPACE_LABELS or score < 0.80:
            self.private_space_active = True
            self.state = PrivacyState.RESTRICTED
            self.device_state_confirmed = False
            self.reason = (
                PrivacyReason.PRIVATE_SPACE
                if normalized in self._PRIVATE_SPACE_LABELS
                else PrivacyReason.PRIVATE_SPACE_UNCERTAIN
            )
        # Leaving a private space does not automatically resume capture.
        return self.policy()

    def device_acknowledged(self, *, capture_blocked: bool) -> CapturePolicy:
        """Record an adapter acknowledgement, not merely a sent command."""
        if not capture_blocked:
            self.device_state_confirmed = False
            self.state = PrivacyState.RESTRICTED
            self.reason = PrivacyReason.DEVICE_FAILURE
            return self.policy()
        self.device_state_confirmed = True
        return self.policy()

    def device_failure(self) -> CapturePolicy:
        self.state = PrivacyState.RESTRICTED
        self.device_state_confirmed = False
        self.reason = PrivacyReason.DEVICE_FAILURE
        return self.policy()

    def wearer_resume(
        self, *, actor: str = "unknown", device_state_confirmed: bool
    ) -> CapturePolicy:
        """Resume only on an authenticated wearer request and verified device state."""
        if actor != "wearer" or self.private_space_active or not device_state_confirmed:
            self.state = PrivacyState.RESTRICTED
            self.device_state_confirmed = False
            return self.policy()
        self.state = PrivacyState.READY
        self.reason = PrivacyReason.READY_CONFIRMED
        self.device_state_confirmed = True
        return self.policy()

    def supporter_resume(self) -> CapturePolicy:
        """Supporters cannot override the wearer's privacy restriction."""
        return self.policy()

    def clear_private_space(self) -> CapturePolicy:
        """Clear the environmental flag only; this never resumes capture."""
        self.private_space_active = False
        return self.policy()

    def snapshot(self) -> dict[str, object]:
        """Serializable state for an adapter's durable, access-controlled store."""
        return {
            "state": self.state.value,
            "reason": self.reason.value,
            "device_state_confirmed": self.device_state_confirmed,
            "private_space_active": self.private_space_active,
        }

    @classmethod
    def restore(cls, data: Mapping[str, object] | None) -> "PrivacyController":
        """Restore conservatively. Missing/corrupt data remains restricted."""
        controller = cls()
        if not isinstance(data, Mapping):
            return controller
        try:
            controller.state = PrivacyState(str(data["state"]))
            controller.reason = PrivacyReason(str(data["reason"]))
            controller.device_state_confirmed = data["device_state_confirmed"] is True
            controller.private_space_active = data["private_space_active"] is True
        except (KeyError, ValueError, TypeError):
            return cls()
        if controller.state is PrivacyState.READY and not controller.device_state_confirmed:
            return cls()
        if controller.private_space_active:
            controller.state = PrivacyState.RESTRICTED
            controller.device_state_confirmed = False
        return controller
