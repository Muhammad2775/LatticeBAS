"""Deterministic multi-branch defensive policy engine for LatticeBAS.

The policy tree is a symbolic, explainable classifier. It is not trained and
uses no ML, SLM, or LLM. Its only responsibility is to translate categorical
scenario inputs into ordered transition classes that the application may
request the graph model to disable. It must never mutate a graph directly.

The exact branch table and decision trace are implementation work items. Keep
the fan-out explicit and ensure target criticality affects the final policy.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class EntryCategory(StrEnum):
    """Supported initial-access scenario categories."""

    THIRD_PARTY = "third_party"
    PAYMENT_SERVICE = "payment_service"
    TENANT_WORKLOAD = "tenant_workload"
    BUILD_MANAGEMENT = "build_management"
    LEGACY_REMOTE_ACCESS = "legacy_remote_access"


class DefensePosture(StrEnum):
    """Defensive configuration selected for a simulation run."""

    WEAK = "weak"
    STANDARD = "standard"
    HARDENED = "hardened"


class TargetCriticality(StrEnum):
    """Policy-level target importance classification."""

    BUSINESS = "business"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass(frozen=True, slots=True)
class PolicyInput:
    """Categorical inputs consumed by the multi-branch decision tree."""

    entry_category: EntryCategory
    defense_posture: DefensePosture
    target_criticality: TargetCriticality


@dataclass(frozen=True, slots=True)
class ControlPolicy:
    """Immutable policy returned by one complete decision-tree evaluation."""

    policy_id: str
    policy_name: str
    blocked_transition_classes: tuple[str, ...]
    policy_description: str
    decision_trace: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ScenarioPreset:
    """Bundled scenario metadata loaded from Scenarios.json."""

    scenario_id: str
    family_id: str
    name: str
    entry_category: EntryCategory
    default_source_asset_id: str
    default_target_asset_id: str
    default_defense_posture: DefensePosture
    default_target_criticality: TargetCriticality
    incident_references: tuple[str, ...]
    description: str


def evaluate_policy(policy_input: PolicyInput) -> ControlPolicy:
    """Evaluate the multiway decision tree and return an explainable policy.

    TODO:
        1. Branch first on EntryCategory.
        2. Apply a three-way DefensePosture branch within each entry branch.
        3. Apply TargetCriticality as an explicit leaf modifier.
        4. Return stable, deduplicated transition-class identifiers in a fixed
           order, plus a branch-by-branch decision trace.
        5. Reject unsupported inputs rather than silently selecting a default.

    The decision table must be documented and tested against all accepted
    categorical combinations. The output is data; this function performs no
    graph mutation and performs no filesystem or GUI operation.
    """
    raise NotImplementedError("The defensive policy decision tree is pending.")
