"""LatticeBAS application entry point and orchestration layer.

Project title:
    LatticeBAS: Automated Breach-and-Attack Simulator with Dynamic
    Dominator-Based Lateral Path & Defensive-Chokepoint Analysis

This is the sole application entry point. It wires the GUI to GraphModel,
PolicyTree, DominatorEngine, and LinkCutTree-backed maintenance. It owns the
simulation lifecycle and run-record export. The GUI owns presentation and PNG
graph rendering; Validation.py owns tests only.

The v0.1.0 implementation provides a DAG-only decremental analysis pipeline:
JSON topology validation, deterministic defensive policy selection, initial
and forward-cone dominator maintenance using a Link-Cut Tree, mutation history,
and CSV/JSON export. Validation.py contains an independent fixed-point oracle.
"""

from __future__ import annotations

import csv
import json
import os
import re
import shutil
import tempfile
import unittest
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from DominatorEngine import DominatorEngine, DominatorSnapshot, DominatorUpdateResult
from GraphModel import EdgeDeletion, RunGraph, Topology, load_topology
from PolicyTree import (
    ControlPolicy,
    DefensePosture,
    EntryCategory,
    PolicyInput,
    ScenarioPreset,
    TargetCriticality,
    evaluate_policy,
)

if TYPE_CHECKING:
    from GUI import GUIRunRequest

APP_NAME = "LatticeBAS"
APP_VERSION = "0.1.0"
CSV_SCHEMA_VERSION = 1
PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_TOPOLOGY_PATH = PROJECT_ROOT / "Data" / "EnterpriseDAG.json"
DEFAULT_SCENARIOS_PATH = PROJECT_ROOT / "Data" / "Scenarios.json"
REPORTS_ROOT = PROJECT_ROOT / "Reports"

# These tuples are the frozen CSV v1 header order. Do not reorder or rename
# columns without incrementing CSV_SCHEMA_VERSION and documenting migration.
SUMMARY_CSV_COLUMNS: tuple[str, ...] = (
    "schema_version",
    "run_id",
    "created_at_utc",
    "application_version",
    "topology_id",
    "topology_name",
    "scenario_id",
    "scenario_family_id",
    "entry_category",
    "defense_posture",
    "target_criticality",
    "source_asset_id",
    "target_asset_id",
    "policy_id",
    "policy_name",
    "run_status",
    "target_status",
    "baseline_reachable_count",
    "final_reachable_count",
    "disconnected_asset_count",
    "baseline_dominator_count",
    "final_dominator_count",
    "final_intermediate_chokepoint_count",
    "requested_deletion_count",
    "applied_deletion_count",
    "changed_immediate_dominator_count",
    "initial_build_duration_ns",
    "total_update_duration_ns",
    "lct_link_count",
    "lct_cut_count",
    "lct_lca_count",
)

MUTATIONS_CSV_COLUMNS: tuple[str, ...] = (
    "schema_version",
    "run_id",
    "mutation_index",
    "mutation_id",
    "edge_id",
    "source_asset_id",
    "destination_asset_id",
    "transition_class",
    "deletion_origin",
    "deletion_reason",
    "mutation_status",
    "target_status_before",
    "target_status_after",
    "reachable_count_before",
    "reachable_count_after",
    "disconnected_asset_count",
    "affected_candidate_count",
    "changed_immediate_dominator_count",
    "boundary_transition_count",
    "lct_link_count",
    "lct_cut_count",
    "lct_lca_count",
    "update_duration_ns",
)

DOMINATORS_CSV_COLUMNS: tuple[str, ...] = (
    "schema_version",
    "run_id",
    "snapshot_id",
    "snapshot_kind",
    "mutation_index",
    "asset_id",
    "immediate_dominator_asset_id",
    "dominator_depth",
    "is_source",
    "is_target",
    "is_on_target_dominator_chain",
    "is_intermediate_chokepoint",
)

DETAILS_JSON_REQUIRED_KEYS: frozenset[str] = frozenset(
    {
        "schema_version", "run_id", "created_at_utc", "application_version",
        "topology", "scenario", "policy", "run_status", "baseline",
        "mutations", "snapshots", "analysis", "metrics", "artifacts", "diagnostics",
    }
)

@dataclass(frozen=True, slots=True)
class RunReportBundle:
    """Normalized run data supplied to the CSV/JSON exporter."""

    run_id: str
    summary: Mapping[str, Any]
    mutations: Sequence[Mapping[str, Any]]
    dominators: Sequence[Mapping[str, Any]]
    details: Mapping[str, Any]

@dataclass(frozen=True, slots=True)
class ReportPaths:
    """Paths produced by one successful report export."""

    summary_csv: Path
    mutations_csv: Path
    dominators_csv: Path
    details_json: Path

class ReportExportError(RuntimeError):
    """Raised when a run-report bundle is incomplete or cannot be written."""


def _count_applied_deletions(
    mutation_results: Sequence[DominatorUpdateResult],
) -> int:
    """Count transitions removed from the active graph during this run.

    ``mutation_status`` describes the effect on source-rooted dominator
    analysis. A result marked ``no_reachable_effect`` can still correspond to
    a real graph mutation, so the report metric must use the deletion event's
    ``was_enabled`` flag instead.
    """
    return sum(1 for item in mutation_results if item.deletion.was_enabled)


def create_run_id() -> str:
    """Create a collision-resistant, filesystem-safe run identifier."""
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    return f"{timestamp}_{uuid.uuid4().hex[:8]}"

def _csv_safe_cell(value: Any) -> Any:
    """Normalize nullable/bool values and neutralize spreadsheet formulas.

    CSV is a human-facing export. Text beginning (after whitespace) with =, +,
    -, or @ is prefixed with an apostrophe to avoid formula interpretation by
    common spreadsheet applications. The details JSON remains the canonical,
    unmodified representation.
    """
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value

def _write_csv(path: Path, columns: Sequence[str], rows: Sequence[Mapping[str, Any]]) -> None:
    """Write one stable UTF-8 CSV table with CRLF record separators."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=list(columns),
            extrasaction="raise",
            restval="",
            delimiter=",",
            quotechar='"',
            quoting=csv.QUOTE_MINIMAL,
            lineterminator="\r\n",
        )
        writer.writeheader()
        for row in rows:
            if set(row) != set(columns):
                missing = sorted(set(columns).difference(row))
                unexpected = sorted(set(row).difference(columns))
                raise ReportExportError(
                    f"CSV row fields mismatch for {path.name}; "
                    f"missing={missing}, unexpected={unexpected}."
                )
            writer.writerow({key: _csv_safe_cell(row[key]) for key in columns})

def export_run_records(
    bundle: RunReportBundle,
    reports_root: Path = REPORTS_ROOT,
) -> ReportPaths:
    """Validate and export the frozen CSV v1 tables plus canonical details JSON.

    Row grains:
        - summary CSV: exactly one record per run.
        - mutations CSV: one record per requested policy deletion.
        - dominators CSV: one record per reachable asset per saved snapshot.
        - details JSON: canonical full-fidelity run record.

    All payloads are validated and serialized before any destination is
    published. Files are first written into a run-local staging directory and
    moved into place only after every staged write succeeds.
    """
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,64}", bundle.run_id):
        raise ReportExportError("run_id contains unsupported filename characters.")
    if (
        set(bundle.summary) != set(SUMMARY_CSV_COLUMNS)
        or bundle.summary.get("schema_version") != CSV_SCHEMA_VERSION
        or bundle.summary.get("run_id") != bundle.run_id
    ):
        raise ReportExportError("Summary row does not match CSV schema v1 or this run_id.")
    for row in bundle.mutations:
        if (
            set(row) != set(MUTATIONS_CSV_COLUMNS)
            or row.get("schema_version") != CSV_SCHEMA_VERSION
            or row.get("run_id") != bundle.run_id
        ):
            raise ReportExportError("Mutation row does not match CSV schema v1 or this run_id.")
    for row in bundle.dominators:
        if (
            set(row) != set(DOMINATORS_CSV_COLUMNS)
            or row.get("schema_version") != CSV_SCHEMA_VERSION
            or row.get("run_id") != bundle.run_id
        ):
            raise ReportExportError("Dominator row does not match CSV schema v1 or this run_id.")
    if (
        set(bundle.details) != DETAILS_JSON_REQUIRED_KEYS
        or bundle.details.get("schema_version") != 1
        or isinstance(bundle.details.get("schema_version"), bool)
        or bundle.details.get("run_id") != bundle.run_id
    ):
        raise ReportExportError(
            "details.json must match RunDetails.schema.json, schema_version=1, and this run_id."
        )
    try:
        serialized_details = json.dumps(
            bundle.details, indent=2, ensure_ascii=False, allow_nan=False
        ) + "\n"
    except (TypeError, ValueError) as exc:
        raise ReportExportError(f"Run details are not strict JSON data: {exc}") from exc

    run_dir = reports_root / "Runs"
    run_dir.mkdir(parents=True, exist_ok=True)
    paths = ReportPaths(
        summary_csv=run_dir / f"{bundle.run_id}_summary.csv",
        mutations_csv=run_dir / f"{bundle.run_id}_mutations.csv",
        dominators_csv=run_dir / f"{bundle.run_id}_dominators.csv",
        details_json=run_dir / f"{bundle.run_id}_details.json",
    )
    destinations = (
        paths.summary_csv, paths.mutations_csv, paths.dominators_csv, paths.details_json
    )
    if any(path.exists() for path in destinations):
        raise ReportExportError(f"A report already exists for run_id {bundle.run_id}.")

    published: list[Path] = []
    staging_dir = Path(tempfile.mkdtemp(prefix=f".{bundle.run_id}.staging-", dir=run_dir))
    try:
        staged = (
            staging_dir / paths.summary_csv.name,
            staging_dir / paths.mutations_csv.name,
            staging_dir / paths.dominators_csv.name,
            staging_dir / paths.details_json.name,
        )
        _write_csv(staged[0], SUMMARY_CSV_COLUMNS, [bundle.summary])
        _write_csv(staged[1], MUTATIONS_CSV_COLUMNS, bundle.mutations)
        _write_csv(staged[2], DOMINATORS_CSV_COLUMNS, bundle.dominators)
        staged[3].write_text(serialized_details, encoding="utf-8")

        for source, destination in zip(staged, destinations, strict=True):
            if destination.exists():
                raise ReportExportError(
                    f"A report already exists for run_id {bundle.run_id}."
                )
            os.replace(source, destination)
            published.append(destination)
    except Exception:
        for path in published:
            path.unlink(missing_ok=True)
        raise
    finally:
        shutil.rmtree(staging_dir, ignore_errors=True)

    return paths

def _chain_from_snapshot(snapshot: DominatorSnapshot, target_id: str) -> tuple[str, ...] | None:
    """Build a source-to-target idom chain using immutable snapshot data."""
    if target_id not in snapshot.reachable_asset_ids:
        return None
    chain = [target_id]
    current = target_id
    while current != snapshot.source_asset_id:
        parent = snapshot.immediate_dominators.get(current)
        if parent is None:
            raise ReportExportError(f"Snapshot contains an incomplete idom chain at {current}.")
        chain.append(parent)
        current = parent
        if len(chain) > len(snapshot.reachable_asset_ids):
            raise ReportExportError("Snapshot contains a cycle in its idom mapping.")
    chain.reverse()
    return tuple(chain)

class LatticeBASApplication:
    """Application controller and composition root for all runtime components."""

    def __init__(self) -> None:
        self.topology: Topology | None = None
        self.scenarios: dict[str, ScenarioPreset] = {}
        self._gui: Any | None = None

    def start(self) -> None:
        """Load bundled input data, construct the GUI, and enter its event loop."""
        from GUI import GUIActions, LatticeBASGUI

        actions = GUIActions(
            on_load_topology=self.load_topology_from_path,
            on_run_analysis=self.run_analysis,
            on_guided_demo=self.run_guided_demo,
            on_run_validation=self.run_validation,
            on_reset=self.reset_run,
        )
        self._gui = LatticeBASGUI(actions=actions)
        try:
            self._load_bundled_inputs()
            self._refresh_gui_inputs()
            self._gui.set_status("Bundled topology and scenarios loaded. Ready for local analysis.")
        except Exception as exc:  # noqa: BLE001 - startup input boundary
            self._gui.set_status(f"Bundled input loading failed: {exc}")
        self._gui.mainloop()

    def _load_bundled_inputs(self) -> None:
        """Load the default topology and scenario catalog for the first launch."""
        self.topology = load_topology(DEFAULT_TOPOLOGY_PATH)
        self.scenarios = self._read_scenario_catalog(DEFAULT_SCENARIOS_PATH)

    def _read_scenario_catalog(self, path: Path) -> dict[str, ScenarioPreset]:
        """Parse scenario JSON and enforce cross-file IDs/enums.

        The structural rules mirror Data/Schemas/Scenarios.schema.json. Cross-
        file checks (topology ID and referenced assets) are enforced here.
        """
        if self.topology is None:
            raise RuntimeError("A validated topology must be loaded first.")
        try:
            raw_value = json.loads(path.read_text(encoding="utf-8"))
        except OSError as exc:
            raise RuntimeError(f"Unable to read scenario catalog: {path}") from exc
        except json.JSONDecodeError as exc:
            raise RuntimeError(
                f"Malformed scenario JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}"
            ) from exc
        if not isinstance(raw_value, dict):
            raise RuntimeError("Scenario catalog must be a JSON object.")
        required_top = {"schema_version", "topology_id", "scenarios"}
        if (
            set(raw_value) != required_top
            or raw_value.get("schema_version") != 1
            or isinstance(raw_value.get("schema_version"), bool)
        ):
            raise RuntimeError("Scenario catalog fields or schema_version are invalid.")
        if raw_value.get("topology_id") != self.topology.topology_id:
            raise RuntimeError("Scenario catalog topology_id does not match the loaded topology.")
        raw_scenarios = raw_value.get("scenarios")
        if not isinstance(raw_scenarios, list) or not raw_scenarios:
            raise RuntimeError("Scenario catalog must contain a non-empty scenarios array.")

        expected_keys = {
            "scenario_id", "family_id", "name", "entry_category",
            "default_source_asset_id", "default_target_asset_id",
            "default_defense_posture", "default_target_criticality",
            "incident_references", "description",
        }
        asset_ids = set(self.topology.assets_by_id)
        parsed: dict[str, ScenarioPreset] = {}
        for index, item in enumerate(raw_scenarios):
            if not isinstance(item, dict) or set(item) != expected_keys:
                raise RuntimeError(f"scenarios[{index}] does not match the frozen schema.")
            scenario_id = item["scenario_id"]
            family_id = item["family_id"]
            name = item["name"]
            source_id = item["default_source_asset_id"]
            target_id = item["default_target_asset_id"]
            references = item["incident_references"]
            description = item["description"]
            if (
                not isinstance(scenario_id, str)
                or not re.fullmatch(r"S[0-9]{2}[A-Z]?_[A-Z0-9_]+", scenario_id)
                or scenario_id in parsed
            ):
                raise RuntimeError(f"scenarios[{index}] has a missing, invalid, or duplicate scenario_id.")
            if not isinstance(family_id, str) or not re.fullmatch(
                r"F[0-9]{2}_[A-Z0-9_]+", family_id
            ):
                raise RuntimeError(f"Scenario {scenario_id} has an invalid family_id.")
            if not isinstance(name, str) or not name or len(name) > 120:
                raise RuntimeError(f"Scenario {scenario_id} has an invalid name.")
            if (
                not isinstance(source_id, str)
                or not isinstance(target_id, str)
                or source_id not in asset_ids
                or target_id not in asset_ids
                or source_id == target_id
            ):
                raise RuntimeError(f"Scenario {scenario_id} has invalid source/target asset references.")
            if (
                not isinstance(references, list)
                or not all(
                    isinstance(reference, str)
                    and re.fullmatch(r"(I|II|III|IV|V)-[0-9]+", reference)
                    for reference in references
                )
                or len(set(references)) != len(references)
                or not isinstance(description, str)
                or not description
                or len(description) > 500
            ):
                raise RuntimeError(f"Scenario {scenario_id} has invalid reference/description fields.")
            try:
                preset = ScenarioPreset(
                    scenario_id=scenario_id,
                    family_id=family_id,
                    name=name,
                    entry_category=EntryCategory(item["entry_category"]),
                    default_source_asset_id=source_id,
                    default_target_asset_id=target_id,
                    default_defense_posture=DefensePosture(item["default_defense_posture"]),
                    default_target_criticality=TargetCriticality(
                        item["default_target_criticality"]
                    ),
                    incident_references=tuple(references),
                    description=description,
                )
            except (TypeError, ValueError) as exc:
                raise RuntimeError(f"Scenario {scenario_id} contains an unsupported enum value.") from exc
            parsed[scenario_id] = preset
        return parsed

    def _refresh_gui_inputs(self) -> None:
        """Push the currently loaded topology and scenario choices to the GUI."""
        if self._gui is None:
            return
        scenario_items = [
            (
                item.scenario_id,
                item.name,
                item.default_source_asset_id,
                item.default_target_asset_id,
                item.default_defense_posture.value,
                item.default_target_criticality.value,
            )
            for item in self.scenarios.values()
        ]
        asset_items = (
            [(asset.asset_id, asset.label) for asset in self.topology.assets]
            if self.topology is not None
            else []
        )
        self._gui.set_input_choices(scenario_items=scenario_items, asset_items=asset_items)

    def load_topology_from_path(self, path: Path) -> None:
        """Load and validate a user-selected topology without overwriting it."""
        candidate_topology = load_topology(path)
        previous_topology = self.topology
        self.topology = candidate_topology
        try:
            candidate_scenarios = self._read_scenario_catalog(DEFAULT_SCENARIOS_PATH)
        except Exception:
            self.topology = previous_topology
            raise
        self.scenarios = candidate_scenarios
        if self._gui is not None:
            # A completed run is tied to the topology snapshot from which it
            # was produced. Clear that view only after the replacement topology
            # and its scenario references have both validated successfully.
            self._gui.clear_analysis_result()
        self._refresh_gui_inputs()
        if self._gui is not None:
            self._gui.set_status(f"Loaded compatible topology: {self.topology.name}")

    def run_analysis(
        self, request: GUIRunRequest, *, reports_root: Path | None = None
    ) -> Mapping[str, Any]:
        """Run one full scenario through policy, graph, dominator, and export stages.

        This method is the only production orchestration path. Guided Demo
        calls this same method with a bundled preset; it does not use a second
        simulator implementation.
        """
        if self.topology is None:
            raise RuntimeError("Load a valid enterprise topology before running analysis.")
        preset = self.scenarios.get(request.scenario_id)
        if preset is None:
            raise RuntimeError(f"Unknown scenario preset: {request.scenario_id}")

        policy_input = PolicyInput(
            entry_category=preset.entry_category,
            defense_posture=DefensePosture(request.defense_posture),
            target_criticality=TargetCriticality(request.target_criticality),
        )
        policy: ControlPolicy = evaluate_policy(policy_input)
        effective_reports_root = reports_root or REPORTS_ROOT
        run_graph: RunGraph = RunGraph(self.topology)
        baseline_witness_path = run_graph.find_witness_path(
            request.source_asset_id, request.target_asset_id
        )
        dominator_engine = DominatorEngine(
            run_graph, request.source_asset_id, request.target_asset_id
        )
        baseline: DominatorSnapshot = dominator_engine.build_initial()

        mutation_results: list[DominatorUpdateResult] = []
        matched_policy_edge_ids: list[str] = []
        matched_policy_classes: set[str] = set()
        for transition_class in policy.blocked_transition_classes:
            matched_edges = run_graph.active_edges_for_class(transition_class)
            if matched_edges:
                matched_policy_classes.add(transition_class)
            for edge in matched_edges:
                matched_policy_edge_ids.append(edge.edge_id)
                deletion: EdgeDeletion = run_graph.disable_transition(
                    edge.edge_id,
                    reason=f"Policy {policy.policy_id} disabled class {transition_class}",
                )
                mutation_results.extend(dominator_engine.apply_edge_deletion(deletion))

        final_snapshot = dominator_engine.get_snapshot()
        target_chain = dominator_engine.get_target_dominator_chain(request.target_asset_id)
        witness_path = run_graph.find_witness_path(
            request.source_asset_id, request.target_asset_id
        )
        run_id = create_run_id()
        view_snapshots = tuple(
            {
                "topology": self.topology,
                "snapshot": snapshot,
                "source_asset_id": request.source_asset_id,
                "target_asset_id": request.target_asset_id,
                "witness_path": (
                    baseline_witness_path if index == 0
                    else witness_path if index == len(mutation_results)
                    else None
                ),
            }
            for index, snapshot in enumerate([baseline, *(item.snapshot for item in mutation_results)])
        )
        graph_png_paths: tuple[Path, ...] = ()
        if self._gui is not None:
            graph_png_paths = self._gui.export_graph_images(
                run_id, view_snapshots[0], view_snapshots[-1], effective_reports_root
            )
        report_bundle = self._build_report_bundle(
            run_id=run_id,
            preset=preset,
            request=request,
            policy=policy,
            baseline=baseline,
            final_snapshot=final_snapshot,
            mutation_results=mutation_results,
            dominator_engine=dominator_engine,
            matched_policy_edge_ids=matched_policy_edge_ids,
            unmatched_transition_classes=tuple(
                item for item in policy.blocked_transition_classes
                if item not in matched_policy_classes
            ),
            target_chain=target_chain,
            witness_path=witness_path,
            graph_png_paths=graph_png_paths,
        )
        report_paths = export_run_records(
            report_bundle, reports_root=effective_reports_root
        )
        if self._gui is not None:
            self._gui.display_analysis_result(
                {
                    "run_id": report_bundle.run_id,
                    "scenario_id": preset.scenario_id,
                    "target_reachable": target_chain is not None,
                    "target_dominator_chain": target_chain,
                    "witness_path": witness_path,
                    "policy": policy,
                    "report_paths": report_paths,
                    "snapshot": final_snapshot,
                    "view_snapshots": view_snapshots,
                }
            )
        return {
            "run_id": run_id,
            "scenario_id": preset.scenario_id,
            "baseline": baseline,
            "final_snapshot": final_snapshot,
            "mutation_results": tuple(mutation_results),
            "target_reachable": target_chain is not None,
            "target_dominator_chain": target_chain,
            "witness_path": witness_path,
            "policy": policy,
            "view_snapshots": view_snapshots,
            "report_paths": report_paths,
            "report_bundle": report_bundle,
        }

    def _build_report_bundle(
        self,
        *,
        run_id: str,
        preset: ScenarioPreset,
        request: GUIRunRequest,
        policy: ControlPolicy,
        baseline: DominatorSnapshot,
        final_snapshot: DominatorSnapshot,
        mutation_results: Sequence[DominatorUpdateResult],
        dominator_engine: DominatorEngine,
        matched_policy_edge_ids: Sequence[str],
        unmatched_transition_classes: Sequence[str],
        target_chain: tuple[str, ...] | None,
        witness_path: tuple[str, ...] | None,
        graph_png_paths: Sequence[Path],
    ) -> RunReportBundle:
        """Translate engine state into the frozen CSV v1 and details JSON schemas."""
        if self.topology is None:
            raise RuntimeError("Topology is unavailable while assembling the run report.")
        created_at = datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
        snapshots = [baseline, *(item.snapshot for item in mutation_results)]
        intermediate = tuple(target_chain[1:-1]) if target_chain and len(target_chain) > 2 else ()
        operation_counts = dominator_engine.lct_operation_counts
        total_update_ns = sum(item.metrics.update_duration_ns for item in mutation_results)
        changed_total = sum(
            item.metrics.changed_immediate_dominator_count for item in mutation_results
        )
        disconnected_final = baseline.reachable_asset_ids.difference(
            final_snapshot.reachable_asset_ids
        )

        def snapshot_record(snapshot: DominatorSnapshot) -> dict[str, Any]:
            return {
                "snapshot_id": snapshot.snapshot_id,
                "snapshot_kind": snapshot.snapshot_kind,
                "mutation_index": snapshot.mutation_index,
                "source_asset_id": snapshot.source_asset_id,
                "reachable_asset_ids": sorted(snapshot.reachable_asset_ids),
                "immediate_dominators": dict(sorted(snapshot.immediate_dominators.items())),
                "dominator_depths": dict(sorted(snapshot.dominator_depths.items())),
                "active_transition_ids": sorted(snapshot.active_transition_ids),
            }

        mutation_details: list[dict[str, Any]] = []
        mutation_rows: list[dict[str, Any]] = []
        for item in mutation_results:
            deletion = item.deletion
            metrics = item.metrics
            target_before = (
                "unknown" if item.target_reachable_before is None
                else "reachable" if item.target_reachable_before else "unreachable"
            )
            target_after = (
                "unknown" if item.target_reachable_after is None
                else "reachable" if item.target_reachable_after else "unreachable"
            )
            detail = {
                "mutation_id": deletion.mutation_id,
                "mutation_index": deletion.sequence_index,
                "edge_id": deletion.transition.edge_id,
                "source_asset_id": deletion.transition.source,
                "destination_asset_id": deletion.transition.destination,
                "transition_class": deletion.transition.transition_class,
                "deletion_origin": deletion.origin,
                "caused_by_mutation_id": deletion.caused_by_mutation_id,
                "deletion_reason": deletion.reason,
                "mutation_status": item.mutation_status,
                "target_status_before": target_before,
                "target_status_after": target_after,
                "reachable_count_before": item.reachable_count_before,
                "reachable_count_after": item.reachable_count_after,
                "disconnected_asset_ids": list(item.disconnected_asset_ids),
                "affected_candidate_count": metrics.affected_candidate_count,
                "changed_immediate_dominator_asset_ids": list(item.changed_immediate_dominators),
                "boundary_transition_ids": list(item.boundary_transition_ids),
                "lct_link_count": metrics.link_count,
                "lct_cut_count": metrics.cut_count,
                "lct_lca_count": metrics.lca_count,
                "update_duration_ns": metrics.update_duration_ns,
                "snapshot_id": item.snapshot.snapshot_id,
            }
            mutation_details.append(detail)
            mutation_rows.append({
                "schema_version": CSV_SCHEMA_VERSION,
                "run_id": run_id,
                "mutation_index": deletion.sequence_index,
                "mutation_id": deletion.mutation_id,
                "edge_id": deletion.transition.edge_id,
                "source_asset_id": deletion.transition.source,
                "destination_asset_id": deletion.transition.destination,
                "transition_class": deletion.transition.transition_class,
                "deletion_origin": deletion.origin,
                "deletion_reason": deletion.reason,
                "mutation_status": item.mutation_status,
                "target_status_before": target_before,
                "target_status_after": target_after,
                "reachable_count_before": item.reachable_count_before,
                "reachable_count_after": item.reachable_count_after,
                "disconnected_asset_count": len(item.disconnected_asset_ids),
                "affected_candidate_count": metrics.affected_candidate_count,
                "changed_immediate_dominator_count": metrics.changed_immediate_dominator_count,
                "boundary_transition_count": metrics.boundary_transition_count,
                "lct_link_count": metrics.link_count,
                "lct_cut_count": metrics.cut_count,
                "lct_lca_count": metrics.lca_count,
                "update_duration_ns": metrics.update_duration_ns,
            })

        dominator_rows: list[dict[str, Any]] = []
        for snapshot in snapshots:
            chain = _chain_from_snapshot(snapshot, request.target_asset_id)
            chain_set = set(chain or ())
            middle = set(chain[1:-1]) if chain and len(chain) > 2 else set()
            for asset_id in sorted(snapshot.reachable_asset_ids):
                dominator_rows.append({
                    "schema_version": CSV_SCHEMA_VERSION,
                    "run_id": run_id,
                    "snapshot_id": snapshot.snapshot_id,
                    "snapshot_kind": snapshot.snapshot_kind,
                    "mutation_index": snapshot.mutation_index,
                    "asset_id": asset_id,
                    "immediate_dominator_asset_id": snapshot.immediate_dominators.get(asset_id),
                    "dominator_depth": snapshot.dominator_depths[asset_id],
                    "is_source": asset_id == snapshot.source_asset_id,
                    "is_target": asset_id == request.target_asset_id,
                    "is_on_target_dominator_chain": asset_id in chain_set,
                    "is_intermediate_chokepoint": asset_id in middle,
                })

        target_status = "reachable" if target_chain is not None else "unreachable"
        metrics_record = {
            "baseline_reachable_count": len(baseline.reachable_asset_ids),
            "final_reachable_count": len(final_snapshot.reachable_asset_ids),
            "disconnected_asset_count": len(disconnected_final),
            "baseline_dominator_count": len(baseline.immediate_dominators),
            "final_dominator_count": len(final_snapshot.immediate_dominators),
            "final_intermediate_chokepoint_count": len(intermediate),
            "requested_deletion_count": len(matched_policy_edge_ids),
            # Count graph-edge state changes, not whether the deleted edge
            # caused a reachable-region dominator recomputation. A deletion
            # with status "no_reachable_effect" still removed an active edge.
            "applied_deletion_count": _count_applied_deletions(mutation_results),
            "changed_immediate_dominator_count": changed_total,
            "initial_build_duration_ns": dominator_engine.build_duration_ns,
            "total_update_duration_ns": total_update_ns,
            "lct_link_count": int(operation_counts.get("link", 0)),
            "lct_cut_count": int(operation_counts.get("cut", 0)),
            "lct_lca_count": int(operation_counts.get("lca", 0)),
        }
        summary = {
            "schema_version": CSV_SCHEMA_VERSION,
            "run_id": run_id,
            "created_at_utc": created_at,
            "application_version": APP_VERSION,
            "topology_id": self.topology.topology_id,
            "topology_name": self.topology.name,
            "scenario_id": preset.scenario_id,
            "scenario_family_id": preset.family_id,
            "entry_category": preset.entry_category.value,
            "defense_posture": request.defense_posture,
            "target_criticality": request.target_criticality,
            "source_asset_id": request.source_asset_id,
            "target_asset_id": request.target_asset_id,
            "policy_id": policy.policy_id,
            "policy_name": policy.policy_name,
            "run_status": "completed",
            "target_status": target_status,
            "baseline_reachable_count": metrics_record["baseline_reachable_count"],
            "final_reachable_count": metrics_record["final_reachable_count"],
            "disconnected_asset_count": metrics_record["disconnected_asset_count"],
            "baseline_dominator_count": metrics_record["baseline_dominator_count"],
            "final_dominator_count": metrics_record["final_dominator_count"],
            "final_intermediate_chokepoint_count": metrics_record["final_intermediate_chokepoint_count"],
            "requested_deletion_count": metrics_record["requested_deletion_count"],
            "applied_deletion_count": metrics_record["applied_deletion_count"],
            "changed_immediate_dominator_count": metrics_record["changed_immediate_dominator_count"],
            "initial_build_duration_ns": metrics_record["initial_build_duration_ns"],
            "total_update_duration_ns": metrics_record["total_update_duration_ns"],
            "lct_link_count": metrics_record["lct_link_count"],
            "lct_cut_count": metrics_record["lct_cut_count"],
            "lct_lca_count": metrics_record["lct_lca_count"],
        }
        details = {
            "schema_version": 1,
            "run_id": run_id,
            "created_at_utc": created_at,
            "application_version": APP_VERSION,
            "topology": {
                "topology_id": self.topology.topology_id,
                "name": self.topology.name,
                "asset_count": len(self.topology.assets),
                "transition_count": len(self.topology.transitions),
            },
            "scenario": {
                "scenario_id": preset.scenario_id,
                "family_id": preset.family_id,
                "entry_category": preset.entry_category.value,
                "defense_posture": request.defense_posture,
                "target_criticality": request.target_criticality,
                "source_asset_id": request.source_asset_id,
                "target_asset_id": request.target_asset_id,
            },
            "policy": {
                "policy_id": policy.policy_id,
                "policy_name": policy.policy_name,
                "blocked_transition_classes": list(policy.blocked_transition_classes),
                "decision_trace": list(policy.decision_trace),
                "matched_edge_ids": sorted(matched_policy_edge_ids),
                "unmatched_transition_classes": list(unmatched_transition_classes),
            },
            "run_status": "completed",
            "baseline": snapshot_record(baseline),
            "mutations": mutation_details,
            "snapshots": [snapshot_record(snapshot) for snapshot in snapshots],
            "analysis": {
                "target_status": target_status,
                "target_dominator_chain": list(target_chain) if target_chain is not None else None,
                "intermediate_chokepoints": list(intermediate),
                "witness_path": list(witness_path) if witness_path is not None else None,
            },
            "metrics": metrics_record,
            "artifacts": {
                "summary_csv": f"{run_id}_summary.csv",
                "mutations_csv": f"{run_id}_mutations.csv",
                "dominators_csv": f"{run_id}_dominators.csv",
                "details_json": f"{run_id}_details.json",
                "graph_pngs": [path.name for path in graph_png_paths],
            },
            "diagnostics": [],
        }
        return RunReportBundle(
            run_id=run_id,
            summary=summary,
            mutations=mutation_rows,
            dominators=dominator_rows,
            details=details,
        )

    def run_guided_demo(self) -> None:
        """Run the first bundled preset through the ordinary application pipeline."""
        from GUI import GUIRunRequest

        if not self.scenarios:
            raise RuntimeError("No bundled scenario presets are loaded.")
        preset = next(iter(self.scenarios.values()))
        self.run_analysis(
            GUIRunRequest(
                scenario_id=preset.scenario_id,
                source_asset_id=preset.default_source_asset_id,
                target_asset_id=preset.default_target_asset_id,
                defense_posture=preset.default_defense_posture.value,
                target_criticality=preset.default_target_criticality.value,
            )
        )

    def run_validation(self) -> unittest.result.TestResult:
        """Run the consolidated Validation.py suite and return its TestResult."""
        from Validation import build_test_suite

        suite = build_test_suite()
        runner = unittest.TextTestRunner(verbosity=2)
        result = runner.run(suite)
        if self._gui is not None:
            self._gui.set_status(
                f"Validation complete: {result.testsRun} tests, "
                f"{len(result.failures)} failures, {len(result.errors)} errors, "
                f"{len(result.skipped)} skipped."
            )
        return result

    def reset_run(self) -> None:
        """Discard only the in-memory run view; never modify source JSON files."""
        if self._gui is not None:
            self._gui.clear_analysis_result()
            self._gui.set_status("Run state reset. Topology and scenario catalog retained.")

def main() -> int:
    """Start LatticeBAS as a desktop application."""
    application = LatticeBASApplication()
    try:
        application.start()
    except Exception as exc:  # noqa: BLE001 - top-level UI startup boundary
        print(f"LatticeBAS startup error: {exc}")
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
