"""Initial and decremental dominator analysis for LatticeBAS v0.1.0.

This module owns the dominator semantics and integrates the rooted Link-Cut
Tree. The enterprise DAG remains owned by GraphModel.py. The Link-Cut Tree
represents only the current immediate-dominator tree.

For a DAG, the initial immediate dominator of a reachable non-source vertex v
can be obtained as the LCA in the already-built dominator tree of all reachable
active predecessors of v. Process vertices in the stable topological order.

After initialization, only edge deletions are supported. The implementation
must follow the DAG/reducible-flowgraph deletion procedure selected in the
Design & Specification Document and validate every result against the
independent fixed-point oracle in Validation.py. Do not replace the dynamic
update with a full dominator rebuild after each deletion.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping

from GraphModel import EdgeDeletion, RunGraph
from LinkCutTree import LinkCutTree


class DominatorError(RuntimeError):
    """Raised when dominator state or a dynamic update is inconsistent."""


@dataclass(frozen=True, slots=True)
class DominatorSnapshot:
    """Immutable structural state at baseline or after one mutation."""

    snapshot_id: str
    mutation_index: int
    snapshot_kind: str
    source_asset_id: str
    active_transition_ids: frozenset[str]
    reachable_asset_ids: frozenset[str]
    immediate_dominators: Mapping[str, str]
    dominator_depths: Mapping[str, int]


@dataclass(frozen=True, slots=True)
class DominatorUpdateMetrics:
    """Counters and timing for one requested/induced edge deletion."""

    affected_candidate_count: int = 0
    changed_immediate_dominator_count: int = 0
    boundary_transition_count: int = 0
    link_count: int = 0
    cut_count: int = 0
    lca_count: int = 0
    update_duration_ns: int = 0


@dataclass(frozen=True, slots=True)
class DominatorUpdateResult:
    """Result of one edge-deletion event and its dominator-state transition."""

    deletion: EdgeDeletion
    mutation_status: str
    target_reachable_before: bool | None
    target_reachable_after: bool | None
    reachable_count_before: int
    reachable_count_after: int
    disconnected_asset_ids: tuple[str, ...]
    changed_immediate_dominators: tuple[str, ...]
    metrics: DominatorUpdateMetrics
    snapshot: DominatorSnapshot


@dataclass(slots=True)
class DominatorEngine:
    """Maintain source reachability and the corresponding dominator tree."""

    run_graph: RunGraph
    source_asset_id: str
    target_asset_id: str | None = None
    _link_cut_tree: LinkCutTree | None = field(init=False, default=None, repr=False)
    _snapshot: DominatorSnapshot | None = field(init=False, default=None, repr=False)
    _built: bool = field(init=False, default=False, repr=False)

    def build_initial(self) -> DominatorSnapshot:
        """Build the baseline dominator tree and initialize its Link-Cut Tree.

        Required implementation stages:
            1. Compute source reachability using active graph transitions.
            2. Create LCT nodes for the initially reachable assets.
            3. Visit reachable non-source vertices in the graph topological
               order; query the LCA of all reachable active predecessors in
               the partially constructed dominator tree.
            4. Store idom(v), link v below idom(v), and compute tree depth.
            5. Verify the source/root and one-parent-per-reachable-vertex rules.
            6. Return an immutable baseline snapshot.

        Timing must use perf_counter_ns and exclude GUI drawing/report export.
        """
        raise NotImplementedError("Initial dominator construction is pending.")

    def apply_edge_deletion(
        self, deletion: EdgeDeletion
    ) -> tuple[DominatorUpdateResult, ...]:
        """Apply one deletion and return its primary plus induced event results.

        The RunGraph mutation for ``deletion`` has already occurred. This method
        must process the primary event and any algorithm-induced boundary-edge
        deletions in deterministic order. For each induced deletion it calls
        ``run_graph.disable_transition(..., origin="induced",
        caused_by_mutation_id=<primary-or-parent-mutation-id>)`` before updating
        dominator state for that event. The return tuple contains one result per
        explicit or induced deletion, each with its own snapshot and metrics.

        Already-disabled and no-reachable-effect events are explicit outcomes.
        A failed update must abort the run or restore from its immutable baseline;
        it must never return a plausible-looking partial snapshot.
        """
        raise NotImplementedError("Decremental dominator maintenance is pending.")

    def get_snapshot(self) -> DominatorSnapshot:
        """Return the latest immutable state; fail before initial construction."""
        if self._snapshot is None:
            raise DominatorError("Initial dominator state has not been built.")
        return self._snapshot

    def get_target_dominator_chain(self, target_asset_id: str) -> tuple[str, ...] | None:
        """Return source-to-target immediate-dominator chain or None if unreachable.

        The returned chain includes source and target. Intermediate chokepoints
        are derived by excluding those two endpoints at the reporting layer.
        """
        raise NotImplementedError("Target dominator-chain extraction is pending.")

    def get_dominator_subtree(self, root_asset_id: str) -> frozenset[str]:
        """Return represented dominator-tree descendants including root_asset_id.

        The deletion algorithm uses this to identify vertices detached when a
        transition deletion makes a vertex unreachable. The implementation
        must not enumerate splay auxiliary children as if they were represented
        dominator-tree children.
        """
        raise NotImplementedError("Dominator subtree enumeration is pending.")

    def validate_invariants(self) -> None:
        """Check graph reachability, idom mapping, and LCT/tree consistency."""
        raise NotImplementedError("Dominator engine invariant checks are pending.")
