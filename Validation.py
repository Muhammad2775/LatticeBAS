"""Consolidated deterministic and randomized validation for LatticeBAS.

Run from the repository root:
    uv run python Validation.py
    uv run python -m unittest Validation -v

The reference dominator implementation in this file is intentionally
independent from DominatorEngine.py and LinkCutTree.py.  It recomputes source
reachability and dominator sets from the active graph after every tested edge
delection.  The production engine must agree with it at every intermediate
state, not merely at the end of a run.
"""

from __future__ import annotations

import argparse
import itertools
import json
import random
import statistics
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Iterable

from jsonschema import Draft202012Validator, FormatChecker

from DominatorEngine import DominatorEngine
from GraphModel import (
    AssetRecord,
    GraphModelError,
    RunGraph,
    Topology,
    TransitionRecord,
    create_run_graph,
    load_topology,
    topological_order,
)
from LatticeBAS import (
    APP_VERSION,
    DEFAULT_SCENARIOS_PATH,
    DEFAULT_TOPOLOGY_PATH,
    DOMINATORS_CSV_COLUMNS,
    MUTATIONS_CSV_COLUMNS,
    SUMMARY_CSV_COLUMNS,
    LatticeBASApplication,
    _count_applied_deletions,
    RunReportBundle,
    export_run_records,
)
from LinkCutTree import LinkCutTree, LinkCutTreeError
from PolicyTree import (
    ControlPolicy,
    DefensePosture,
    EntryCategory,
    PolicyInput,
    ScenarioPreset,
    TargetCriticality,
    evaluate_policy,
)

PROJECT_ROOT = Path(__file__).resolve().parent

def _load_fixture_json() -> dict[str, Any]:
    return json.loads(DEFAULT_TOPOLOGY_PATH.read_text(encoding="utf-8"))

def _load_modified_topology(payload: dict[str, Any]) -> None:
    with tempfile.TemporaryDirectory(prefix="latticebas-test-") as temp_dir:
        path = Path(temp_dir) / "topology.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        load_topology(path)

def _make_topology(
    node_count: int,
    edges: Iterable[tuple[int, int]],
    *,
    initially_enabled: bool = True,
) -> Topology:
    """Build a small deterministic DAG whose IDs follow a known topological order."""
    assets = tuple(
        AssetRecord(
            asset_id=f"node_{index:03d}",
            label=f"Node {index}",
            asset_type="server",
            network_zone="corporate",
            criticality="medium",
            is_decoy=False,
            description=f"Synthetic validation asset {index}.",
        )
        for index in range(node_count)
    )
    transitions = tuple(
        TransitionRecord(
            edge_id=f"E{edge_index:05d}",
            source=f"node_{source:03d}",
            destination=f"node_{destination:03d}",
            transition_class=f"class_{edge_index:05d}",
            enabled=initially_enabled,
            description=f"Synthetic transition {source} to {destination}.",
        )
        for edge_index, (source, destination) in enumerate(sorted(set(edges)), start=1)
    )
    order = topological_order((asset.asset_id for asset in assets), transitions)
    return Topology(
        topology_id="test-dag-v1",
        name="Deterministic DAG test topology",
        description="Generated exclusively for algorithm validation.",
        assets=assets,
        transitions=transitions,
        topological_order=order,
    )

def _reference_dominators(
    run_graph: RunGraph, source_id: str
) -> tuple[set[str], dict[str, str], dict[str, frozenset[str]]]:
    """Independent fixed-point oracle returning reachability and full dominator sets."""
    reachable = {source_id}
    queue = [source_id]
    while queue:
        current = queue.pop(0)
        for successor in run_graph.active_successors(current):
            if successor not in reachable:
                reachable.add(successor)
                queue.append(successor)

    dominators: dict[str, set[str]] = {
        node: ({source_id} if node == source_id else set(reachable))
        for node in reachable
    }
    changed = True
    while changed:
        changed = False
        for node in run_graph.topology.topological_order:
            if node == source_id or node not in reachable:
                continue
            predecessors = [
                parent for parent in run_graph.active_predecessors(node)
                if parent in reachable
            ]
            if not predecessors:
                raise AssertionError(f"Reachable non-source node {node} has no reachable predecessor.")
            common = set(dominators[predecessors[0]])
            for parent in predecessors[1:]:
                common.intersection_update(dominators[parent])
            updated = common | {node}
            if updated != dominators[node]:
                dominators[node] = updated
                changed = True

    immediate: dict[str, str] = {}
    for node in reachable:
        if node == source_id:
            continue
        strict = dominators[node] - {node}
        if not strict:
            raise AssertionError(f"No strict dominator found for reachable non-source node {node}.")
        # In a dominator chain, the immediate dominator has the largest
        # dominator set among the strict dominators of this node.
        parent = max(strict, key=lambda candidate: len(dominators[candidate]))
        immediate[node] = parent
    return reachable, immediate, {
        node: frozenset(dominator_set) for node, dominator_set in dominators.items()
    }

def _dominator_sets_from_tree(
    source_id: str, reachable: set[str], immediate: dict[str, str]
) -> dict[str, frozenset[str]]:
    """Derive each vertex's complete dominator set from its idom ancestor chain."""
    result: dict[str, frozenset[str]] = {source_id: frozenset({source_id})}
    for node in reachable:
        if node == source_id:
            continue
        chain = {node}
        current = node
        while current != source_id:
            current = immediate[current]
            chain.add(current)
        result[node] = frozenset(chain)
    return result

def _assert_engine_matches_oracle(
    test_case: unittest.TestCase, engine: DominatorEngine, run_graph: RunGraph, source_id: str
) -> None:
    reachable, immediate, dominator_sets = _reference_dominators(run_graph, source_id)
    snapshot = engine.get_snapshot()
    test_case.assertEqual(snapshot.reachable_asset_ids, frozenset(reachable))
    test_case.assertEqual(dict(snapshot.immediate_dominators), immediate)
    test_case.assertEqual(set(snapshot.dominator_depths), reachable)
    test_case.assertEqual(
        _dominator_sets_from_tree(source_id, reachable, dict(snapshot.immediate_dominators)),
        dominator_sets,
    )
    if engine.target_asset_id is not None:
        target = engine.target_asset_id
        expected_chain = None
        if target in reachable:
            chain = [target]
            current = target
            while current != source_id:
                current = immediate[current]
                chain.append(current)
            expected_chain = tuple(reversed(chain))
        test_case.assertEqual(engine.get_target_dominator_chain(target), expected_chain)
    engine.validate_invariants(check_graph_reachability=True)

def _make_engine(
    node_count: int,
    edges: Iterable[tuple[int, int]],
    *,
    source_index: int = 0,
    target_index: int | None = None,
) -> tuple[Topology, RunGraph, DominatorEngine]:
    topology = _make_topology(node_count, edges)
    run_graph = create_run_graph(topology)
    source_id = f"node_{source_index:03d}"
    target_id = f"node_{target_index:03d}" if target_index is not None else None
    engine = DominatorEngine(run_graph, source_id, target_id)
    engine.build_initial()
    return topology, run_graph, engine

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
    """P01–P06: policy branches, determinism, and class trace semantics."""

    def test_P01_all_entry_category_branches(self) -> None:
        for category in EntryCategory:
            with self.subTest(category=category):
                policy = evaluate_policy(PolicyInput(category, DefensePosture.STANDARD, TargetCriticality.HIGH))
                self.assertTrue(policy.blocked_transition_classes)
                self.assertIn(f"Entry branch: {category.value}.", policy.decision_trace)

    def test_P02_all_defense_posture_branches(self) -> None:
        for posture in DefensePosture:
            with self.subTest(posture=posture):
                policy = evaluate_policy(PolicyInput(EntryCategory.THIRD_PARTY, posture, TargetCriticality.BUSINESS))
                self.assertIn(f"Defense-posture branch: {posture.value}.", policy.decision_trace)
        weak = evaluate_policy(PolicyInput(EntryCategory.THIRD_PARTY, DefensePosture.WEAK, TargetCriticality.BUSINESS))
        hardened = evaluate_policy(PolicyInput(EntryCategory.THIRD_PARTY, DefensePosture.HARDENED, TargetCriticality.BUSINESS))
        self.assertLess(len(weak.blocked_transition_classes), len(hardened.blocked_transition_classes))

    def test_P03_target_criticality_changes_policy(self) -> None:
        policies = [
            evaluate_policy(PolicyInput(EntryCategory.THIRD_PARTY, DefensePosture.STANDARD, level))
            for level in TargetCriticality
        ]
        self.assertEqual(len({item.policy_id for item in policies}), 3)
        self.assertTrue(set(policies[0].blocked_transition_classes).issubset(policies[1].blocked_transition_classes))
        self.assertTrue(set(policies[1].blocked_transition_classes).issubset(policies[2].blocked_transition_classes))

    def test_P04_invalid_category_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            evaluate_policy(PolicyInput("not-a-category", DefensePosture.STANDARD, TargetCriticality.HIGH))  # type: ignore[arg-type]

    def test_P05_policy_generation_is_deterministic(self) -> None:
        value = PolicyInput(EntryCategory.BUILD_MANAGEMENT, DefensePosture.HARDENED, TargetCriticality.CRITICAL)
        self.assertEqual(evaluate_policy(value), evaluate_policy(value))

    def test_P06_policy_trace_and_transition_classes_are_explainable(self) -> None:
        policy = evaluate_policy(PolicyInput(EntryCategory.LEGACY_REMOTE_ACCESS, DefensePosture.HARDENED, TargetCriticality.CRITICAL))
        self.assertEqual(len(policy.blocked_transition_classes), len(set(policy.blocked_transition_classes)))
        self.assertEqual(len(policy.decision_trace), 4)
        known_classes = {edge.transition_class for edge in load_topology(DEFAULT_TOPOLOGY_PATH).transitions}
        self.assertTrue(set(policy.blocked_transition_classes).issubset(known_classes))

class LinkCutTreeContractTests(unittest.TestCase):
    """L01–L10: fixed-root represented-forest operations and invariants."""

    def test_L01_singleton_forest(self) -> None:
        tree = LinkCutTree(["root"])
        self.assertEqual(tree.find_root("root"), "root")
        self.assertIsNone(tree.represented_parent("root"))
        tree.validate_structure()

    def test_L02_link_two_components(self) -> None:
        tree = LinkCutTree(["root", "child"])
        tree.link("child", "root")
        self.assertTrue(tree.connected("root", "child"))
        self.assertEqual(tree.find_root("child"), "root")

    def test_L03_cut_represented_parent_edge(self) -> None:
        tree = LinkCutTree(["root", "parent", "child"])
        tree.link("parent", "root")
        tree.link("child", "parent")
        tree.cut("child", "parent")
        self.assertEqual(tree.find_root("child"), "child")
        self.assertEqual(tree.find_root("parent"), "root")

    def test_L04_nested_links_preserve_root(self) -> None:
        tree = LinkCutTree(["r", "a", "b", "c", "d"])
        tree.link("a", "r")
        tree.link("b", "a")
        tree.link("c", "b")
        tree.link("d", "a")
        self.assertEqual(tree.find_root("c"), "r")
        self.assertEqual(tree.represented_parent("c"), "b")

    def test_L05_lca_of_siblings(self) -> None:
        tree = LinkCutTree(["r", "a", "b", "c"])
        tree.link("a", "r")
        tree.link("b", "a")
        tree.link("c", "a")
        self.assertEqual(tree.lca("b", "c"), "a")

    def test_L06_lca_across_branches(self) -> None:
        tree = LinkCutTree(["r", "a", "b", "c", "d"])
        tree.link("a", "r")
        tree.link("b", "a")
        tree.link("c", "r")
        tree.link("d", "c")
        self.assertEqual(tree.lca("b", "d"), "r")
        self.assertEqual(tree.lca("a", "d"), "r")

    def test_L07_disconnected_nodes_have_no_lca(self) -> None:
        tree = LinkCutTree(["a", "b"])
        with self.assertRaises(LinkCutTreeError):
            tree.lca("a", "b")

    def test_L08_repeated_access_preserves_structure(self) -> None:
        tree = LinkCutTree(["r", "a", "b", "c", "d"])
        tree.link("a", "r")
        tree.link("b", "a")
        tree.link("c", "a")
        tree.link("d", "c")
        for _ in range(30):
            self.assertEqual(tree.lca("b", "d"), "a")
            self.assertEqual(tree.find_root("d"), "r")
            tree.access("c")
        tree.validate_structure()

    def test_L09_relink_after_cut(self) -> None:
        tree = LinkCutTree(["r", "a", "b", "c"])
        tree.link("a", "r")
        tree.link("b", "a")
        tree.link("c", "r")
        tree.cut("b", "a")
        tree.link("b", "c")
        self.assertEqual(tree.lca("a", "b"), "r")
        self.assertEqual(tree.represented_parent("b"), "c")

    def test_L10_invalid_link_or_cut_does_not_corrupt_forest(self) -> None:
        tree = LinkCutTree(["r", "a", "b"])
        tree.link("a", "r")
        tree.link("b", "a")
        with self.assertRaises(LinkCutTreeError):
            tree.link("r", "b")
        with self.assertRaises(LinkCutTreeError):
            tree.cut("b", "r")
        tree.validate_structure()
        self.assertEqual(tree.represented_parent("b"), "a")

    def test_L11_seeded_lca_queries_match_naive_parent_walk(self) -> None:
        rng = random.Random(271828)
        node_count = 60
        node_ids = [f"n{index:03d}" for index in range(node_count)]
        parent = {node_ids[0]: None}
        tree = LinkCutTree(node_ids)
        for index in range(1, node_count):
            parent_id = node_ids[rng.randrange(index)]
            parent[node_ids[index]] = parent_id
            tree.link(node_ids[index], parent_id)

        def reference_lca(first: str, second: str) -> str:
            first_ancestors: set[str] = set()
            current: str | None = first
            while current is not None:
                first_ancestors.add(current)
                current = parent[current]
            current = second
            while current not in first_ancestors:
                current = parent[current]
                if current is None:
                    raise AssertionError("Generated rooted tree has no common ancestor.")
            return current

        for _ in range(300):
            first, second = rng.sample(node_ids, 2)
            self.assertEqual(tree.lca(first, second), reference_lca(first, second))
        tree.validate_structure()

class InitialDominatorContractTests(unittest.TestCase):
    """D01–D06: initial DAG construction against the independent oracle."""

    def test_D01_linear_chain(self) -> None:
        _, graph, engine = _make_engine(4, [(0, 1), (1, 2), (2, 3)], target_index=3)
        _assert_engine_matches_oracle(self, engine, graph, "node_000")
        self.assertEqual(engine.get_target_dominator_chain("node_003"), tuple(f"node_{i:03d}" for i in range(4)))

    def test_D02_diamond_graph(self) -> None:
        _, graph, engine = _make_engine(4, [(0, 1), (0, 2), (1, 3), (2, 3)])
        _assert_engine_matches_oracle(self, engine, graph, "node_000")
        self.assertEqual(engine.get_snapshot().immediate_dominators["node_003"], "node_000")

    def test_D03_multiple_predecessor_join(self) -> None:
        edges = [(0, 1), (0, 2), (0, 3), (1, 4), (2, 4), (3, 4)]
        _, graph, engine = _make_engine(5, edges)
        _assert_engine_matches_oracle(self, engine, graph, "node_000")
        self.assertEqual(engine.get_snapshot().immediate_dominators["node_004"], "node_000")

    def test_D04_nested_mandatory_dominators(self) -> None:
        edges = [(0, 1), (0, 2), (1, 3), (2, 3), (3, 4), (4, 5)]
        _, graph, engine = _make_engine(6, edges)
        _assert_engine_matches_oracle(self, engine, graph, "node_000")
        self.assertEqual(engine.get_target_dominator_chain("node_005"), ("node_000", "node_003", "node_004", "node_005"))

    def test_D05_source_only_graph(self) -> None:
        _, graph, engine = _make_engine(1, [])
        _assert_engine_matches_oracle(self, engine, graph, "node_000")
        self.assertEqual(engine.get_target_dominator_chain("node_000"), ("node_000",))

    def test_D06_unreachable_vertices_are_excluded(self) -> None:
        _, graph, engine = _make_engine(5, [(0, 1), (1, 2), (3, 4)])
        _assert_engine_matches_oracle(self, engine, graph, "node_000")
        self.assertEqual(engine.get_snapshot().reachable_asset_ids, frozenset({"node_000", "node_001", "node_002"}))
        self.assertNotIn("node_004", engine.get_snapshot().dominator_depths)

    def test_D07_join_uses_non_root_common_dominator(self) -> None:
        # Both incoming branches share node_001, so it—not the source—is idom(join).
        edges = [(0, 1), (1, 2), (1, 3), (2, 4), (3, 4), (4, 5)]
        _, graph, engine = _make_engine(6, edges, target_index=5)
        _assert_engine_matches_oracle(self, engine, graph, "node_000")
        self.assertEqual(engine.get_snapshot().immediate_dominators["node_004"], "node_001")
        self.assertEqual(
            engine.get_target_dominator_chain("node_005"),
            ("node_000", "node_001", "node_004", "node_005"),
        )

class DecrementalDominatorContractTests(unittest.TestCase):
    """U01–U08: deletion outcomes, affected regions, and oracle equivalence."""

    def test_U01_delete_edge_with_alternative_predecessor(self) -> None:
        _, graph, engine = _make_engine(4, [(0, 1), (0, 2), (1, 3), (2, 3)], target_index=3)
        deletion = graph.disable_transition("E00001", reason="remove one branch")
        result = engine.apply_edge_deletion(deletion)[0]
        _assert_engine_matches_oracle(self, engine, graph, "node_000")
        self.assertTrue(result.target_reachable_after)
        self.assertEqual(result.mutation_status, "applied")

    def test_U02_delete_edge_changes_immediate_dominator(self) -> None:
        _, graph, engine = _make_engine(5, [(0, 1), (0, 2), (1, 3), (2, 3), (3, 4)])
        before = dict(engine.get_snapshot().immediate_dominators)
        # Edge IDs are lexicographically assigned from sorted edge tuples:
        # E00003 is node_001 -> node_003; remove the alternate predecessor.
        deletion = graph.disable_transition("E00004", reason="remove alternate predecessor")
        result = engine.apply_edge_deletion(deletion)[0]
        _assert_engine_matches_oracle(self, engine, graph, "node_000")
        after = dict(engine.get_snapshot().immediate_dominators)
        self.assertNotEqual(before["node_003"], after["node_003"])
        self.assertIn("node_003", result.changed_immediate_dominators)

    def test_U03_delete_edge_disconnects_target(self) -> None:
        _, graph, engine = _make_engine(3, [(0, 1), (1, 2)], target_index=2)
        deletion = graph.disable_transition("E00002", reason="cut final target transition")
        result = engine.apply_edge_deletion(deletion)[0]
        _assert_engine_matches_oracle(self, engine, graph, "node_000")
        self.assertFalse(result.target_reachable_after)
        self.assertIsNone(engine.get_target_dominator_chain("node_002"))

    def test_U04_delete_edge_disconnects_dominator_subtree(self) -> None:
        _, graph, engine = _make_engine(5, [(0, 1), (1, 2), (2, 3), (3, 4)])
        deletion = graph.disable_transition("E00001", reason="disconnect downstream region")
        result = engine.apply_edge_deletion(deletion)[0]
        _assert_engine_matches_oracle(self, engine, graph, "node_000")
        self.assertEqual(set(result.disconnected_asset_ids), {f"node_{i:03d}" for i in range(1, 5)})

    def test_U05_process_outgoing_boundary_transition(self) -> None:
        # The deleted edge destination is in the affected region; node_003 is
        # reachable through node_002, so it must be rebuilt from an outside edge.
        _, graph, engine = _make_engine(4, [(0, 1), (0, 2), (1, 3), (2, 3)])
        deletion = graph.disable_transition("E00003", reason="delete one inbound edge to join")
        result = engine.apply_edge_deletion(deletion)[0]
        _assert_engine_matches_oracle(self, engine, graph, "node_000")
        self.assertIn("E00004", result.boundary_transition_ids)
        self.assertIn("node_003", result.snapshot.reachable_asset_ids)

    def test_U06_sequential_deletions_match_reference_oracle(self) -> None:
        _, graph, engine = _make_engine(6, [(0, 1), (0, 2), (1, 3), (2, 3), (3, 4), (2, 5), (5, 4)])
        _assert_engine_matches_oracle(self, engine, graph, "node_000")
        for edge_id in ("E00003", "E00001", "E00007", "E00005", "E00002"):
            deletion = graph.disable_transition(edge_id, reason="sequence validation")
            engine.apply_edge_deletion(deletion)
            _assert_engine_matches_oracle(self, engine, graph, "node_000")

    def test_U07_deletion_from_unreachable_source_has_no_reachable_effect(self) -> None:
        _, graph, engine = _make_engine(4, [(0, 1), (2, 3)])
        before = engine.get_snapshot()
        deletion = graph.disable_transition("E00002", reason="unreachable component")
        result = engine.apply_edge_deletion(deletion)[0]
        self.assertEqual(result.mutation_status, "no_reachable_effect")
        self.assertEqual(result.snapshot.reachable_asset_ids, before.reachable_asset_ids)
        _assert_engine_matches_oracle(self, engine, graph, "node_000")

    def test_U08_repeated_deletion_is_an_explicit_no_op(self) -> None:
        _, graph, engine = _make_engine(3, [(0, 1), (1, 2)])
        first = graph.disable_transition("E00001", reason="first request")
        engine.apply_edge_deletion(first)
        second = graph.disable_transition("E00001", reason="repeat request")
        result = engine.apply_edge_deletion(second)[0]
        self.assertEqual(result.mutation_status, "already_disabled")
        _assert_engine_matches_oracle(self, engine, graph, "node_000")

class EndToEndContractTests(unittest.TestCase):
    """E01–E04: scenario catalog, reproducible orchestration, and report schemas."""

    @staticmethod
    def _request(preset: ScenarioPreset, posture: DefensePosture) -> SimpleNamespace:
        return SimpleNamespace(
            scenario_id=preset.scenario_id,
            source_asset_id=preset.default_source_asset_id,
            target_asset_id=preset.default_target_asset_id,
            defense_posture=posture.value,
            target_criticality=preset.default_target_criticality.value,
        )

    def test_E01_baseline_and_hardened_scenario_run(self) -> None:
        application = LatticeBASApplication()
        application._load_bundled_inputs()
        preset = next(iter(application.scenarios.values()))
        with tempfile.TemporaryDirectory(prefix="latticebas-e2e-") as temp_dir:
            baseline = application.run_analysis(
                self._request(preset, DefensePosture.WEAK), reports_root=Path(temp_dir) / "weak"
            )
            hardened = application.run_analysis(
                self._request(preset, DefensePosture.HARDENED), reports_root=Path(temp_dir) / "hardened"
            )
            self.assertTrue(baseline["report_paths"].details_json.is_file())
            self.assertTrue(hardened["report_paths"].details_json.is_file())
            baseline_details = json.loads(
                baseline["report_paths"].details_json.read_text(encoding="utf-8")
            )
            self.assertEqual(baseline_details["run_id"], baseline["run_id"])
        self.assertEqual(
            dict(baseline["baseline"].immediate_dominators),
            dict(hardened["baseline"].immediate_dominators),
        )
        self.assertGreaterEqual(len(hardened["mutation_results"]), len(baseline["mutation_results"]))
        # Temporary directories have been removed; in-memory reports remain available.
        self.assertEqual(baseline["report_bundle"].details["run_status"], "completed")

    def test_E02_all_scenario_presets_load_and_reference_valid_assets(self) -> None:
        application = LatticeBASApplication()
        application._load_bundled_inputs()
        self.assertEqual(len(application.scenarios), 5)
        self.assertEqual(
            {preset.family_id for preset in application.scenarios.values()},
            {
                "F01_THIRD_PARTY", "F02_PAYMENT_SERVICE", "F03_TENANT_ISOLATION",
                "F04_PRIVILEGED_INFRASTRUCTURE",
            },
        )
        asset_ids = set(application.topology.assets_by_id)
        edge_sources = {edge.source for edge in application.topology.transitions}
        for preset in application.scenarios.values():
            self.assertIn(preset.default_source_asset_id, asset_ids)
            self.assertIn(preset.default_target_asset_id, asset_ids)
            self.assertNotEqual(preset.default_source_asset_id, preset.default_target_asset_id)
            self.assertIn(preset.default_source_asset_id, edge_sources)

    def test_E05_all_five_bundled_presets_run_end_to_end(self) -> None:
        application = LatticeBASApplication()
        application._load_bundled_inputs()
        with tempfile.TemporaryDirectory(prefix="latticebas-all-presets-") as temp_dir:
            for preset in application.scenarios.values():
                request = self._request(preset, DefensePosture.WEAK)
                result = application.run_analysis(
                    request, reports_root=Path(temp_dir) / preset.scenario_id
                )
                self.assertEqual(result["report_bundle"].details["run_status"], "completed")
                self.assertEqual(result["scenario_id"], preset.scenario_id)
                self.assertEqual(result["target_reachable"], result["target_dominator_chain"] is not None)
                self.assertEqual(len(result["view_snapshots"]), len(result["mutation_results"]) + 1)
                self.assertIn(preset.default_target_asset_id, result["baseline"].reachable_asset_ids)
                self.assertTrue(result["report_paths"].details_json.is_file())
                self.assertEqual(
                    result["report_bundle"].details["scenario"]["scenario_id"],
                    preset.scenario_id,
                )

                # The frozen v1 field applied_deletion_count counts transitions
                # actually removed from RunGraph. It must not exclude a valid
                # edge deletion merely because the source-rooted analysis had
                # no additional reachable-state work to perform.
                expected_removed = sum(
                    item.deletion.was_enabled for item in result["mutation_results"]
                )
                summary = result["report_bundle"].summary
                metrics = result["report_bundle"].details["metrics"]
                self.assertEqual(
                    summary["requested_deletion_count"],
                    len(result["mutation_results"]),
                )
                self.assertEqual(summary["applied_deletion_count"], expected_removed)
                self.assertEqual(metrics["applied_deletion_count"], expected_removed)
                self.assertEqual(
                    summary["applied_deletion_count"],
                    sum(
                        item.mutation_status != "already_disabled"
                        for item in result["mutation_results"]
                    ),
                )

    def test_E06_every_transition_has_explicit_synthetic_access_assumption(self) -> None:
        topology = load_topology(DEFAULT_TOPOLOGY_PATH)
        self.assertEqual(len(topology.transitions), 37)
        for transition in topology.transitions:
            self.assertTrue(transition.description.startswith("Synthetic assumption:" ) or
                            transition.description.startswith("Synthetic decoy transition:"))
            self.assertLessEqual(len(transition.description), 300)

    def test_E03_csv_and_json_reports_match_frozen_schemas(self) -> None:
        run_id = "20261210T000000Z_deadbeef"
        summary = {column: "" for column in SUMMARY_CSV_COLUMNS}
        summary.update({
            "schema_version": 1, "run_id": run_id,
            "created_at_utc": "2026-12-10T00:00:00Z", "application_version": APP_VERSION,
            "topology_id": "latticebas-synthetic-enterprise-v1",
            "topology_name": "Synthetic Validation Topology",
            "scenario_id": "S01_VENDOR_TRUST", "scenario_family_id": "F01_THIRD_PARTY",
            "entry_category": "third_party", "defense_posture": "standard",
            "target_criticality": "critical", "source_asset_id": "vendor_endpoint",
            "target_asset_id": "customer_data_store", "policy_id": "POLICY_TEST",
            "policy_name": "Validation Policy", "run_status": "completed",
            "target_status": "unreachable",
        })
        for column in SUMMARY_CSV_COLUMNS:
            if column.endswith("_count") or column.endswith("_duration_ns"):
                summary[column] = 0
        summary["schema_version"] = 1
        summary["run_id"] = run_id
        dominator_row = {column: "" for column in DOMINATORS_CSV_COLUMNS}
        dominator_row.update({
            "schema_version": 1, "run_id": run_id, "snapshot_id": "SNAP_0000",
            "snapshot_kind": "baseline", "mutation_index": 0, "asset_id": "vendor_endpoint",
            "dominator_depth": 0, "is_source": True, "is_target": False,
            "is_on_target_dominator_chain": False, "is_intermediate_chokepoint": False,
        })
        baseline_record = {
            "snapshot_id": "SNAP_0000", "snapshot_kind": "baseline", "mutation_index": 0,
            "source_asset_id": "vendor_endpoint", "active_transition_ids": ["E001"],
            "reachable_asset_ids": ["vendor_endpoint"], "immediate_dominators": {},
            "dominator_depths": {"vendor_endpoint": 0},
        }
        details = {
            "schema_version": 1, "run_id": run_id,
            "created_at_utc": "2026-12-10T00:00:00Z", "application_version": APP_VERSION,
            "topology": {"topology_id": "latticebas-synthetic-enterprise-v1", "name": "Synthetic Validation Topology", "asset_count": 1, "transition_count": 1},
            "scenario": {"scenario_id": "S01_VENDOR_TRUST", "family_id": "F01_THIRD_PARTY", "entry_category": "third_party", "defense_posture": "standard", "target_criticality": "critical", "source_asset_id": "vendor_endpoint", "target_asset_id": "customer_data_store"},
            "policy": {"policy_id": "POLICY_TEST", "policy_name": "Validation Policy", "blocked_transition_classes": [], "decision_trace": ["test"], "matched_edge_ids": [], "unmatched_transition_classes": []},
            "run_status": "completed", "baseline": baseline_record, "mutations": [], "snapshots": [baseline_record],
            "analysis": {"target_status": "unreachable", "target_dominator_chain": None, "intermediate_chokepoints": [], "witness_path": None},
            "metrics": {key: 0 for key in (
                "baseline_reachable_count", "final_reachable_count", "disconnected_asset_count",
                "baseline_dominator_count", "final_dominator_count", "final_intermediate_chokepoint_count",
                "requested_deletion_count", "applied_deletion_count", "changed_immediate_dominator_count",
                "initial_build_duration_ns", "total_update_duration_ns", "lct_link_count", "lct_cut_count", "lct_lca_count",
            )},
            "artifacts": {"summary_csv": f"{run_id}_summary.csv", "mutations_csv": f"{run_id}_mutations.csv", "dominators_csv": f"{run_id}_dominators.csv", "details_json": f"{run_id}_details.json", "graph_pngs": []},
            "diagnostics": [],
        }
        schema_path = PROJECT_ROOT / "Data" / "Schemas" / "RunDetails.schema.json"
        with tempfile.TemporaryDirectory(prefix="latticebas-report-test-") as temp_dir:
            paths = export_run_records(
                RunReportBundle(run_id, summary, [], [dominator_row], details), Path(temp_dir)
            )
            schema = json.loads(schema_path.read_text(encoding="utf-8"))
            record = json.loads(paths.details_json.read_text(encoding="utf-8"))
            Draft202012Validator(schema, format_checker=FormatChecker()).validate(record)
            import csv
            with paths.summary_csv.open("r", encoding="utf-8-sig", newline="") as handle:
                self.assertEqual(next(csv.reader(handle)), list(SUMMARY_CSV_COLUMNS))
            with paths.mutations_csv.open("r", encoding="utf-8-sig", newline="") as handle:
                self.assertEqual(next(csv.reader(handle)), list(MUTATIONS_CSV_COLUMNS))
            with paths.dominators_csv.open("r", encoding="utf-8-sig", newline="") as handle:
                rows = list(csv.DictReader(handle))
                self.assertEqual(list(rows[0]), list(DOMINATORS_CSV_COLUMNS))
                self.assertEqual(rows[0]["is_source"], "true")

    def test_E04_unreachable_target_still_exports_valid_reports(self) -> None:
        application = LatticeBASApplication()
        application._load_bundled_inputs()
        preset = next(iter(application.scenarios.values()))
        # Keep the same IDs required by the selected preset but omit all edges.
        assets = tuple(
            asset for asset in application.topology.assets
            if asset.asset_id in {preset.default_source_asset_id, preset.default_target_asset_id}
        )
        topology = Topology(
            topology_id="isolated-test-v1", name="Isolated target test",
            description="No transition exists between the selected assets.",
            assets=assets, transitions=(), topological_order=tuple(sorted(a.asset_id for a in assets)),
        )
        application.topology = topology
        request = self._request(preset, DefensePosture.WEAK)
        with tempfile.TemporaryDirectory(prefix="latticebas-no-path-") as temp_dir:
            result = application.run_analysis(request, reports_root=Path(temp_dir))
            self.assertIsNone(result["target_dominator_chain"])
            self.assertIsNone(result["witness_path"])
            self.assertEqual(result["report_bundle"].details["analysis"]["target_status"], "unreachable")

class ReportMetricSemanticsTests(unittest.TestCase):
    """Regression tests for the distinction between edge and analysis effects."""

    def test_applied_deletion_count_includes_no_reachable_effect_removals(self) -> None:
        results = (
            SimpleNamespace(
                deletion=SimpleNamespace(was_enabled=True),
                mutation_status="applied",
            ),
            SimpleNamespace(
                deletion=SimpleNamespace(was_enabled=True),
                mutation_status="no_reachable_effect",
            ),
            SimpleNamespace(
                deletion=SimpleNamespace(was_enabled=False),
                mutation_status="already_disabled",
            ),
        )
        self.assertEqual(_count_applied_deletions(results), 2)


class PropertyAndRandomizedTests(unittest.TestCase):
    """Additional high-value property tests beyond the 40-case contract set."""

    def test_R01_exhaustive_three_vertex_dags_and_deletion_orders(self) -> None:
        possible = [(0, 1), (0, 2), (1, 2)]
        for mask in range(1 << len(possible)):
            edges = [edge for index, edge in enumerate(possible) if mask & (1 << index)]
            orders = list(itertools.permutations(range(len(edges)))) if edges else [()]
            for deletion_order in orders:
                _, graph, engine = _make_engine(3, edges)
                _assert_engine_matches_oracle(self, engine, graph, "node_000")
                ordered_ids = [f"E{index + 1:05d}" for index in range(len(edges))]
                for edge_index in deletion_order:
                    deletion = graph.disable_transition(ordered_ids[edge_index], reason="exhaustive deletion")
                    engine.apply_edge_deletion(deletion)
                    _assert_engine_matches_oracle(self, engine, graph, "node_000")

    def test_R02_one_hundred_seeded_random_dags_match_after_every_deletion(self) -> None:
        for seed in range(100):
            rng = random.Random(seed)
            node_count = rng.randint(10, 30)
            edges = [
                (source, destination)
                for source in range(node_count)
                for destination in range(source + 1, node_count)
                if rng.random() < rng.uniform(0.08, 0.30)
            ]
            _, graph, engine = _make_engine(node_count, edges)
            _assert_engine_matches_oracle(self, engine, graph, "node_000")
            edge_ids = [edge.edge_id for edge in graph.topology.transitions]
            rng.shuffle(edge_ids)
            for edge_id in edge_ids:
                deletion = graph.disable_transition(edge_id, reason=f"seed={seed}")
                engine.apply_edge_deletion(deletion)
                try:
                    _assert_engine_matches_oracle(self, engine, graph, "node_000")
                except AssertionError as exc:
                    raise AssertionError(
                        f"Randomized DAG differential failure; seed={seed}, "
                        f"edge={edge_id}, graph_edges={edges}: {exc}"
                    ) from exc

def build_test_suite() -> unittest.TestSuite:
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    for test_case in (
        GraphModelContractTests,
        PolicyTreeContractTests,
        LinkCutTreeContractTests,
        InitialDominatorContractTests,
        DecrementalDominatorContractTests,
        EndToEndContractTests,
        PropertyAndRandomizedTests,
    ):
        suite.addTests(loader.loadTestsFromTestCase(test_case))
    return suite

def run_scalability_benchmark(
    sizes: Iterable[int] = (100, 250, 500, 1000), *, repeats: int = 5
) -> list[dict[str, int | float]]:
    """Run a diagnostic forward-cone update vs full-oracle benchmark.

    The generated workload is a chain augmented with two-step bypass edges.
    One chain transition near the midpoint is removed, leaving the destination
    reachable through its bypass while forcing the downstream forward cone to
    be reconsidered. This is a reproducible workload, not a universal DAG
    performance claim. Timings are reported, never used as pass/fail limits.
    """
    if repeats < 1:
        raise ValueError("Benchmark repeats must be at least one.")
    rows: list[dict[str, int | float]] = []
    for node_count in sizes:
        if node_count < 4:
            raise ValueError("Benchmark sizes must be at least four vertices.")
        edges = [(index, index + 1) for index in range(node_count - 1)]
        edges.extend((index, index + 2) for index in range(node_count - 2))
        topology = _make_topology(node_count, edges)
        cut_source = node_count // 2
        cut_destination = cut_source + 1
        deletion_edge = next(
            item for item in topology.transitions
            if item.source == f"node_{cut_source:03d}"
            and item.destination == f"node_{cut_destination:03d}"
        )

        build_samples: list[int] = []
        update_samples: list[int] = []
        oracle_samples: list[int] = []
        affected_count = 0
        for _ in range(repeats):
            run_graph = create_run_graph(topology)
            engine = DominatorEngine(run_graph, "node_000", f"node_{node_count - 1:03d}")
            engine.build_initial()
            build_samples.append(engine.build_duration_ns)

            deletion = run_graph.disable_transition(
                deletion_edge.edge_id, reason="benchmark midpoint chain-edge deletion"
            )
            started = time.perf_counter_ns()
            update = engine.apply_edge_deletion(deletion)[0]
            update_samples.append(time.perf_counter_ns() - started)
            affected_count = update.metrics.affected_candidate_count

            started = time.perf_counter_ns()
            reachable, immediate, dominator_sets = _reference_dominators(run_graph, "node_000")
            oracle_samples.append(time.perf_counter_ns() - started)
            if engine.get_snapshot().reachable_asset_ids != frozenset(reachable):
                raise AssertionError(f"Benchmark reachability mismatch at {node_count} vertices.")
            if dict(engine.get_snapshot().immediate_dominators) != immediate:
                raise AssertionError(f"Benchmark idom mismatch at {node_count} vertices.")
            if _dominator_sets_from_tree("node_000", reachable, immediate) != dominator_sets:
                raise AssertionError(f"Benchmark dominator-set mismatch at {node_count} vertices.")

        rows.append({
            "vertices": node_count,
            "edges": len(topology.transitions),
            "affected_candidates": affected_count,
            "repeats": repeats,
            "initial_build_median_ns": int(statistics.median(build_samples)),
            "incremental_update_median_ns": int(statistics.median(update_samples)),
            "full_oracle_median_ns": int(statistics.median(oracle_samples)),
            "update_to_oracle_ratio": round(
                statistics.median(update_samples) / max(1, statistics.median(oracle_samples)), 4
            ),
        })
    return rows

def main() -> int:
    parser = argparse.ArgumentParser(description="LatticeBAS validation and diagnostic benchmark.")
    parser.add_argument(
        "--benchmark", action="store_true",
        help="run diagnostic update/oracle benchmarks instead of the unit-test suite",
    )
    parser.add_argument(
        "--benchmark-sizes", type=int, nargs="+", default=[100, 250, 500, 1000],
        help="vertex counts for --benchmark (default: 100 250 500 1000)",
    )
    parser.add_argument(
        "--benchmark-repeats", type=int, default=5,
        help="number of independent repetitions per benchmark size (default: 5)",
    )
    args = parser.parse_args()
    if args.benchmark:
        print(json.dumps(
            run_scalability_benchmark(args.benchmark_sizes, repeats=args.benchmark_repeats),
            indent=2,
        ))
        return 0
    result = unittest.TextTestRunner(verbosity=2).run(build_test_suite())
    return 0 if result.wasSuccessful() else 1

if __name__ == "__main__":
    raise SystemExit(main())
