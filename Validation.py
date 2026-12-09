"""Single-file validation suite for all LatticeBAS components and workflows.

All deterministic tests, fixtures, reference helpers, and randomized
differential checks belong here. This file is test-only: it must not contain
production simulation orchestration, GUI code, or production report writers.

The initial scaffold activates the GraphModel contract tests. Algorithm and
end-to-end tests are present as explicitly skipped test cases until their
production interfaces are implemented. A skipped test is pending work, never
a passing validation result.

Run from the repository root:
    uv run python Validation.py
    uv run python -m unittest Validation -v
"""

from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from GraphModel import GraphModelError, load_topology
from LatticeBAS import (
    APP_VERSION,
    DOMINATORS_CSV_COLUMNS,
    MUTATIONS_CSV_COLUMNS,
    SUMMARY_CSV_COLUMNS,
    LatticeBASApplication,
    RunReportBundle,
    export_run_records,
)

PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_TOPOLOGY_PATH = PROJECT_ROOT / "Data" / "EnterpriseDAG.json"


def _load_fixture_json() -> dict[str, Any]:
    """Return a fresh mutable copy of the bundled topology fixture."""
    return json.loads(DEFAULT_TOPOLOGY_PATH.read_text(encoding="utf-8"))


def _load_modified_topology(payload: dict[str, Any]) -> None:
    """Write a temporary modified topology and pass it through GraphModel."""
    with tempfile.TemporaryDirectory(prefix="latticebas-test-") as temp_dir:
        path = Path(temp_dir) / "topology.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        load_topology(path)


def _pending(test_case: unittest.TestCase, component: str) -> None:
    test_case.skipTest(f"PENDING IMPLEMENTATION: {component}")


class GraphModelContractTests(unittest.TestCase):
    """G01–G06: JSON topology, endpoint, uniqueness, and DAG invariants."""

    def test_G01_valid_bundled_topology(self) -> None:
        topology = load_topology(DEFAULT_TOPOLOGY_PATH)
        self.assertEqual(len(topology.assets), 22)
        self.assertEqual(len(topology.transitions), 37)
        self.assertEqual(len(topology.topological_order), len(topology.assets))

    def test_G02_malformed_json_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory(prefix="latticebas-test-") as temp_dir:
            path = Path(temp_dir) / "broken.json"
            path.write_text('{ "schema_version": ', encoding="utf-8")
            with self.assertRaises(GraphModelError):
                load_topology(path)

    def test_G03_duplicate_asset_identifier_is_rejected(self) -> None:
        payload = _load_fixture_json()
        payload["assets"].append(dict(payload["assets"][0]))
        with self.assertRaises(GraphModelError):
            _load_modified_topology(payload)

    def test_G04_unknown_transition_endpoint_is_rejected(self) -> None:
        payload = _load_fixture_json()
        payload["transitions"][0]["destination"] = "missing_asset"
        with self.assertRaises(GraphModelError):
            _load_modified_topology(payload)

    def test_G05_self_loop_is_rejected(self) -> None:
        payload = _load_fixture_json()
        payload["transitions"][0]["destination"] = payload["transitions"][0]["source"]
        with self.assertRaises(GraphModelError):
            _load_modified_topology(payload)

    def test_G06_cycle_including_disabled_edges_is_rejected(self) -> None:
        payload = _load_fixture_json()
        payload["transitions"].append(
            {
                "edge_id": "E999",
                "source": "backup_control_server",
                "destination": "vendor_endpoint",
                "transition_class": "synthetic_cycle_probe",
                "enabled": False,
                "description": "Cycle-validation test edge.",
            }
        )
        with self.assertRaises(GraphModelError):
            _load_modified_topology(payload)


class PolicyTreeContractTests(unittest.TestCase):
    """P01–P06: branch coverage, policy determinism, and trace semantics."""

    def test_P01_all_entry_category_branches(self) -> None:
        _pending(self, "PolicyTree entry-category branches")

    def test_P02_all_defense_posture_branches(self) -> None:
        _pending(self, "PolicyTree defense-posture branches")

    def test_P03_target_criticality_changes_policy(self) -> None:
        _pending(self, "PolicyTree target-criticality modifiers")

    def test_P04_invalid_category_is_rejected(self) -> None:
        _pending(self, "PolicyTree invalid-input validation")

    def test_P05_policy_generation_is_deterministic(self) -> None:
        _pending(self, "PolicyTree deterministic output")

    def test_P06_policy_trace_and_transition_classes_are_explainable(self) -> None:
        _pending(self, "PolicyTree decision trace and policy contract")


class LinkCutTreeContractTests(unittest.TestCase):
    """L01–L10: rooted Link-Cut Tree operations and structural invariants."""

    def test_L01_singleton_forest(self) -> None:
        _pending(self, "LinkCutTree singleton behavior")

    def test_L02_link_two_components(self) -> None:
        _pending(self, "LinkCutTree link")

    def test_L03_cut_represented_parent_edge(self) -> None:
        _pending(self, "LinkCutTree cut")

    def test_L04_nested_links_preserve_root(self) -> None:
        _pending(self, "LinkCutTree nested rooted links")

    def test_L05_lca_of_siblings(self) -> None:
        _pending(self, "LinkCutTree sibling LCA")

    def test_L06_lca_across_branches(self) -> None:
        _pending(self, "LinkCutTree cross-branch LCA")

    def test_L07_disconnected_nodes_have_no_lca(self) -> None:
        _pending(self, "LinkCutTree disconnected-node handling")

    def test_L08_repeated_access_preserves_structure(self) -> None:
        _pending(self, "LinkCutTree access/splay invariants")

    def test_L09_relink_after_cut(self) -> None:
        _pending(self, "LinkCutTree cut and relink sequence")

    def test_L10_invalid_link_or_cut_does_not_corrupt_forest(self) -> None:
        _pending(self, "LinkCutTree invalid-operation safety")


class InitialDominatorContractTests(unittest.TestCase):
    """D01–D06: initial DAG dominator construction against an oracle."""

    def test_D01_linear_chain(self) -> None:
        _pending(self, "initial dominator construction: linear chain")

    def test_D02_diamond_graph(self) -> None:
        _pending(self, "initial dominator construction: diamond")

    def test_D03_multiple_predecessor_join(self) -> None:
        _pending(self, "initial dominator construction: multi-predecessor join")

    def test_D04_nested_mandatory_dominators(self) -> None:
        _pending(self, "initial dominator construction: nested dominators")

    def test_D05_source_only_graph(self) -> None:
        _pending(self, "initial dominator construction: source-only graph")

    def test_D06_unreachable_vertices_are_excluded(self) -> None:
        _pending(self, "initial dominator construction: unreachable vertices")


class DecrementalDominatorContractTests(unittest.TestCase):
    """U01–U08: deletion outcomes and per-mutation oracle equivalence."""

    def test_U01_delete_edge_with_alternative_predecessor(self) -> None:
        _pending(self, "decremental update: alternate predecessor")

    def test_U02_delete_edge_changes_immediate_dominator(self) -> None:
        _pending(self, "decremental update: immediate-dominator change")

    def test_U03_delete_edge_disconnects_target(self) -> None:
        _pending(self, "decremental update: target becomes unreachable")

    def test_U04_delete_edge_disconnects_dominator_subtree(self) -> None:
        _pending(self, "decremental update: unreachable dominator subtree")

    def test_U05_process_outgoing_boundary_transition(self) -> None:
        _pending(self, "decremental update: outgoing boundary transition")

    def test_U06_sequential_deletions_match_reference_oracle(self) -> None:
        _pending(self, "decremental update: sequential deletion oracle")

    def test_U07_deletion_from_unreachable_source_has_no_reachable_effect(self) -> None:
        _pending(self, "decremental update: unreachable edge source")

    def test_U08_repeated_deletion_is_an_explicit_no_op(self) -> None:
        _pending(self, "decremental update: repeated deletion handling")


class EndToEndContractTests(unittest.TestCase):
    """E01–E04: integrated controller, run isolation, and report contracts."""

    def test_E01_baseline_and_hardened_scenario_run(self) -> None:
        _pending(self, "end-to-end baseline/hardened run")

    def test_E02_all_scenario_presets_load_and_reference_valid_assets(self) -> None:
        application = LatticeBASApplication()
        application._load_bundled_inputs()
        self.assertEqual(len(application.scenarios), 5)
        self.assertEqual(
            {preset.family_id for preset in application.scenarios.values()},
            {
                "F01_THIRD_PARTY",
                "F02_PAYMENT_SERVICE",
                "F03_TENANT_ISOLATION",
                "F04_PRIVILEGED_INFRASTRUCTURE",
            },
        )
        asset_ids = set(application.topology.assets_by_id)
        for preset in application.scenarios.values():
            self.assertIn(preset.default_source_asset_id, asset_ids)
            self.assertIn(preset.default_target_asset_id, asset_ids)
            self.assertNotEqual(
                preset.default_source_asset_id, preset.default_target_asset_id
            )

    def test_E03_csv_and_json_reports_match_frozen_schemas(self) -> None:
        run_id = "20261210T000000Z_deadbeef"
        summary = {column: "" for column in SUMMARY_CSV_COLUMNS}
        summary.update(
            {
                "schema_version": 1,
                "run_id": run_id,
                "created_at_utc": "2026-12-10T00:00:00Z",
                "application_version": APP_VERSION,
                "topology_id": "latticebas-synthetic-enterprise-v1",
                "topology_name": "Synthetic Validation Topology",
                "scenario_id": "S01_VENDOR_TRUST",
                "scenario_family_id": "F01_THIRD_PARTY",
                "entry_category": "third_party",
                "defense_posture": "standard",
                "target_criticality": "critical",
                "source_asset_id": "vendor_endpoint",
                "target_asset_id": "customer_data_store",
                "policy_id": "POLICY_TEST",
                "policy_name": "Validation Policy",
                "run_status": "completed",
                "target_status": "unreachable",
            }
        )
        for column in SUMMARY_CSV_COLUMNS:
            if column.endswith("_count") or column.endswith("_duration_ns"):
                summary[column] = 0
        summary["schema_version"] = 1
        summary["run_id"] = run_id

        dominator_row = {column: "" for column in DOMINATORS_CSV_COLUMNS}
        dominator_row.update(
            {
                "schema_version": 1,
                "run_id": run_id,
                "snapshot_id": "SNAP_0000",
                "snapshot_kind": "baseline",
                "mutation_index": 0,
                "asset_id": "vendor_endpoint",
                "dominator_depth": 0,
                "is_source": True,
                "is_target": False,
                "is_on_target_dominator_chain": False,
                "is_intermediate_chokepoint": False,
            }
        )

        baseline = {
            "snapshot_id": "SNAP_0000",
            "snapshot_kind": "baseline",
            "mutation_index": 0,
            "source_asset_id": "vendor_endpoint",
            "active_transition_ids": ["E001"],
            "reachable_asset_ids": ["vendor_endpoint"],
            "immediate_dominators": {},
            "dominator_depths": {"vendor_endpoint": 0},
        }
        details = {
            "schema_version": 1,
            "run_id": run_id,
            "created_at_utc": "2026-12-10T00:00:00Z",
            "application_version": APP_VERSION,
            "topology": {
                "topology_id": "latticebas-synthetic-enterprise-v1",
                "name": "Synthetic Validation Topology",
                "asset_count": 1,
                "transition_count": 1,
            },
            "scenario": {
                "scenario_id": "S01_VENDOR_TRUST",
                "family_id": "F01_THIRD_PARTY",
                "entry_category": "third_party",
                "defense_posture": "standard",
                "target_criticality": "critical",
                "source_asset_id": "vendor_endpoint",
                "target_asset_id": "customer_data_store",
            },
            "policy": {
                "policy_id": "POLICY_TEST",
                "policy_name": "Validation Policy",
                "blocked_transition_classes": [],
                "decision_trace": ["test branch"],
                "matched_edge_ids": [],
                "unmatched_transition_classes": [],
            },
            "run_status": "completed",
            "baseline": baseline,
            "mutations": [],
            "snapshots": [baseline],
            "analysis": {
                "target_status": "unreachable",
                "target_dominator_chain": None,
                "intermediate_chokepoints": [],
                "witness_path": None,
            },
            "metrics": {
                key: 0
                for key in (
                    "baseline_reachable_count", "final_reachable_count",
                    "disconnected_asset_count", "baseline_dominator_count",
                    "final_dominator_count", "final_intermediate_chokepoint_count",
                    "requested_deletion_count", "applied_deletion_count",
                    "changed_immediate_dominator_count", "initial_build_duration_ns",
                    "total_update_duration_ns", "lct_link_count", "lct_cut_count",
                    "lct_lca_count",
                )
            },
            "artifacts": {
                "summary_csv": f"{run_id}_summary.csv",
                "mutations_csv": f"{run_id}_mutations.csv",
                "dominators_csv": f"{run_id}_dominators.csv",
                "details_json": f"{run_id}_details.json",
                "graph_pngs": [],
            },
            "diagnostics": [],
        }

        with tempfile.TemporaryDirectory(prefix="latticebas-report-test-") as temp_dir:
            paths = export_run_records(
                RunReportBundle(
                    run_id=run_id,
                    summary=summary,
                    mutations=[],
                    dominators=[dominator_row],
                    details=details,
                ),
                Path(temp_dir),
            )
            with paths.summary_csv.open("r", encoding="utf-8-sig", newline="") as handle:
                self.assertEqual(next(csv.reader(handle)), list(SUMMARY_CSV_COLUMNS))
            with paths.mutations_csv.open("r", encoding="utf-8-sig", newline="") as handle:
                self.assertEqual(next(csv.reader(handle)), list(MUTATIONS_CSV_COLUMNS))
            with paths.dominators_csv.open("r", encoding="utf-8-sig", newline="") as handle:
                rows = list(csv.DictReader(handle))
                self.assertEqual(list(rows[0]), list(DOMINATORS_CSV_COLUMNS))
                self.assertEqual(rows[0]["is_source"], "true")

            details_schema = json.loads(
                (PROJECT_ROOT / "Documentation" / "Schemas" / "RunDetails.schema.json")
                .read_text(encoding="utf-8")
            )
            Draft202012Validator(
                details_schema, format_checker=FormatChecker()
            ).validate(json.loads(paths.details_json.read_text(encoding="utf-8")))

    def test_E04_unreachable_target_still_exports_and_renders(self) -> None:
        _pending(self, "end-to-end no-path behavior")


def build_test_suite() -> unittest.TestSuite:
    """Build the one canonical test suite used by CLI and GUI validation."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    for test_case in (
        GraphModelContractTests,
        PolicyTreeContractTests,
        LinkCutTreeContractTests,
        InitialDominatorContractTests,
        DecrementalDominatorContractTests,
        EndToEndContractTests,
    ):
        suite.addTests(loader.loadTestsFromTestCase(test_case))
    return suite


if __name__ == "__main__":
    result = unittest.TextTestRunner(verbosity=2).run(build_test_suite())
    raise SystemExit(0 if result.wasSuccessful() else 1)
