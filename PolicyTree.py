"""Deterministic multi-branch defensive policy engine for LatticeBAS.

This is a transparent symbolic decision tree, not a trained classifier.  The
policy output is a list of transition classes to restrict; the application
resolves those classes to concrete edge IDs and records the mapping.  The
policy function never mutates a graph.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class EntryCategory(StrEnum):
    THIRD_PARTY = "third_party"
    PAYMENT_SERVICE = "payment_service"
    TENANT_WORKLOAD = "tenant_workload"
    BUILD_MANAGEMENT = "build_management"
    LEGACY_REMOTE_ACCESS = "legacy_remote_access"

class DefensePosture(StrEnum):
    WEAK = "weak"
    STANDARD = "standard"
    HARDENED = "hardened"

class TargetCriticality(StrEnum):
    BUSINESS = "business"
    HIGH = "high"
    CRITICAL = "critical"

@dataclass(frozen=True, slots=True)
class PolicyInput:
    entry_category: EntryCategory
    defense_posture: DefensePosture
    target_criticality: TargetCriticality

@dataclass(frozen=True, slots=True)
class ControlPolicy:
    policy_id: str
    policy_name: str
    blocked_transition_classes: tuple[str, ...]
    policy_description: str
    decision_trace: tuple[str, ...]

@dataclass(frozen=True, slots=True)
class ScenarioPreset:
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

# Ordered class lists are intentionally explicit and reviewable.  Each level
# adds restrictions to the preceding level; class IDs must match the topology.
_ENTRY_RULES: dict[EntryCategory, dict[DefensePosture, tuple[str, ...]]] = {
    EntryCategory.THIRD_PARTY: {
        DefensePosture.WEAK: ("vendor_dormant_trust",),
        DefensePosture.STANDARD: ("vendor_dormant_trust", "vendor_cross_account_role"),
        DefensePosture.HARDENED: (
            "vendor_dormant_trust", "vendor_cross_account_role",
            "vendor_secrets_access", "vendor_decoy_route",
        ),
    },
    EntryCategory.PAYMENT_SERVICE: {
        DefensePosture.WEAK: ("payment_api_to_application",),
        DefensePosture.STANDARD: (
            "payment_api_to_application", "payment_api_to_orchestrator",
            "payment_api_to_secrets",
        ),
        DefensePosture.HARDENED: (
            "payment_api_to_application", "payment_api_to_orchestrator",
            "payment_api_to_secrets", "application_to_payment",
            "payment_to_card_data", "payment_to_customer_data",
        ),
    },
    EntryCategory.TENANT_WORKLOAD: {
        DefensePosture.WEAK: ("tenant_host_access",),
        DefensePosture.STANDARD: ("tenant_host_access", "tenant_management_boundary"),
        DefensePosture.HARDENED: (
            "tenant_host_access", "tenant_management_boundary",
            "tenant_shared_storage_access", "tenant_decoy_route",
        ),
    },
    EntryCategory.BUILD_MANAGEMENT: {
        DefensePosture.WEAK: ("build_artifact_publish",),
        DefensePosture.STANDARD: (
            "build_artifact_publish", "source_to_artifact_trust",
            "artifact_to_management_trust",
        ),
        DefensePosture.HARDENED: (
            "build_artifact_publish", "source_to_artifact_trust",
            "artifact_to_management_trust", "artifact_to_identity_trust",
            "artifact_to_admin_boundary", "admin_to_management",
        ),
    },
    EntryCategory.LEGACY_REMOTE_ACCESS: {
        DefensePosture.WEAK: ("legacy_vpn_internal_access",),
        DefensePosture.STANDARD: (
            "legacy_vpn_internal_access", "legacy_vpn_admin_access",
            "corporate_to_admin_jump",
        ),
        DefensePosture.HARDENED: (
            "legacy_vpn_internal_access", "legacy_vpn_admin_access",
            "corporate_to_admin_jump", "corporate_to_application",
            "corporate_to_secrets", "admin_to_management",
        ),
    },
}

_CRITICALITY_ADDITIONS: dict[TargetCriticality, tuple[str, ...]] = {
    TargetCriticality.BUSINESS: (),
    TargetCriticality.HIGH: (
        "vendor_secrets_access", "payment_api_to_secrets", "corporate_to_secrets",
    ),
    TargetCriticality.CRITICAL: (
        "vendor_secrets_access", "payment_api_to_secrets", "corporate_to_secrets",
        "admin_to_identity", "management_to_identity", "management_to_backup",
        "identity_to_backup", "identity_to_customer_data", "secrets_to_customer_data",
        "secrets_to_payment_data",
    ),
}

def evaluate_policy(policy_input: PolicyInput) -> ControlPolicy:
    """Evaluate entry, posture, and criticality branches deterministically."""
    if not isinstance(policy_input, PolicyInput):
        raise TypeError("policy_input must be a PolicyInput instance.")
    try:
        entry = EntryCategory(policy_input.entry_category)
        posture = DefensePosture(policy_input.defense_posture)
        criticality = TargetCriticality(policy_input.target_criticality)
    except ValueError as exc:
        raise ValueError(f"Unsupported policy input: {exc}") from exc

    base = list(_ENTRY_RULES[entry][posture])
    trace = [f"Entry branch: {entry.value}.", f"Defense-posture branch: {posture.value}."]
    additions = _CRITICALITY_ADDITIONS[criticality]
    trace.append(f"Target-criticality branch: {criticality.value}.")
    if additions:
        trace.append("Criticality modifier adds restrictions on sensitive-data and privileged-management transitions.")
    else:
        trace.append("Business-criticality modifier adds no additional transition classes.")
    blocked = tuple(dict.fromkeys((*base, *additions)))
    token = f"{entry.value}_{posture.value}_{criticality.value}".upper()
    return ControlPolicy(
        policy_id=f"POL_{token}",
        policy_name=f"{entry.value.replace('_', ' ').title()} / {posture.value.title()} / {criticality.value.title()}",
        blocked_transition_classes=blocked,
        policy_description=(
            f"Restricts {len(blocked)} transition class(es) under the selected entry, "
            f"defense-posture, and target-criticality branches."
        ),
        decision_trace=tuple(trace),
    )
