"""The Independence File — enforcement layer reference implementation.

Implements the settled 2026-12-07 enforcement spec
(`Muse_Independence_Enforcement_Spec.md`) as a working policy engine:
the agent proposes actions, the engine allows, gates, holds, or denies them.

This is a reference build, not production code. See README.md for the
honest-limits list.
"""

from .core import (
    Action,
    ActionProposal,
    ActionRegistry,
    Clarity,
    Decision,
    DecisionKind,
    EmergencyTier,
    EvidenceLevel,
    IdentityLevel,
    PolicyEngine,
    RiskTier,
)
from .config import PilotConfig, UnresolvedOpenDecision
from .identity import VerificationSession
from .permissions import PermissionStore, Grant
from .audit import AuditLog
from .safety import (
    AnomalyDetector, ExploitationFlag, EmergencyRouter, FraudReportingFlow,
    FraudReportState,
)
from .trajectories import TrajectoryProfile, get_profile, support_intensity
from .stages import Stage, StageGate
from .privacy import CapturePolicy, PrivacyController, PrivacyReason, PrivacyState

__all__ = [
    "Action", "ActionProposal", "ActionRegistry", "Clarity", "Decision",
    "DecisionKind", "EmergencyTier", "EvidenceLevel", "IdentityLevel",
    "PolicyEngine", "RiskTier", "PilotConfig", "UnresolvedOpenDecision",
    "VerificationSession", "PermissionStore", "Grant", "AuditLog",
    "AnomalyDetector", "ExploitationFlag", "EmergencyRouter",
    "FraudReportingFlow", "FraudReportState", "TrajectoryProfile", "get_profile",
    "support_intensity", "Stage", "StageGate", "CapturePolicy",
    "PrivacyController", "PrivacyReason", "PrivacyState",
]
