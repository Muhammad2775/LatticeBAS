"""Initial and decremental dominator analysis for LatticeBAS v0.1.0.

Algorithm implemented here: *topology-descendant recomputation for DAG edge
 deletions*.  Given a deleted edge u->v, only v and vertices reachable from v
in the immutable declared DAG can possibly have their source reachability or
immediate dominator changed.  The engine detaches the old dominator-tree links
for that affected forward region, then recomputes that region in the preserved
topological order.  For each still-reachable vertex x, idom(x) is the LCA in
the partially rebuilt dominator tree of all active, source-reachable
predecessors of x.

This is a DAG-specialized decremental algorithm, not a claim to implement the
full Ramalingam-Reps algorithm.  It does not rebuild the entire dominator tree
after every deletion unless the affected region itself is the entire reachable
DAG.  Its update cost is proportional to the affected region and its incoming
boundary edges, multiplied by the dynamic-tree operations it performs.

The independent fixed-point oracle belongs to Validation.py.  Production
updates deliberately do not call that oracle.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from time import perf_counter_ns
from types import MappingProxyType
from typing import Mapping

from GraphModel import EdgeDeletion, RunGraph
from LinkCutTree import LinkCutTree, LinkCutTreeError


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
    """Counters and timing for one edge-deletion update."""

    affected_candidate_count: int = 0
    changed_immediate_dominator_count: int = 0
    boundary_transition_count: int = 0
    link_count: int = 0
    cut_count: int = 0
    lca_count: int = 0
    update_duration_ns: int = 0


@dataclass(frozen=True, slots=True)
class DominatorUpdateResult:
    """Result of one explicit edge-deletion event."""

    deletion: EdgeDeletion
    mutation_status: str
    target_reachable_before: bool | None
    target_reachable_after: bool | None
    reachable_count_before: int
    reachable_count_after: int
    disconnected_asset_ids: tuple[str, ...]
    changed_immediate_dominators: tuple[str, ...]
    metrics: DominatorUpdateMetrics
    boundary_transition_ids: tuple[str, ...]
    snapshot: DominatorSnapshot


@dataclass(slots=True)
class DominatorEngine:
    """Maintain source reachability and its dominator tree for a deletion-only DAG."""

    run_graph: RunGraph
    source_asset_id: str
    target_asset_id: str | None = None
    _link_cut_tree: LinkCutTree | None = field(init=False, default=None, repr=False)
    _snapshot: DominatorSnapshot | None = field(init=False, default=None, repr=False)
    _built: bool = field(init=False, default=False, repr=False)
    _reachable: set[str] = field(init=False, default_factory=set, repr=False)
    _idom: dict[str, str] = field(init=False, default_factory=dict, repr=False)
    _depth: dict[str, int] = field(init=False, default_factory=dict, repr=False)
    _children: dict[str, set[str]] = field(init=False, default_factory=dict, repr=False)
    _topological_index: dict[str, int] = field(init=False, default_factory=dict, repr=False)
    _static_outgoing: dict[str, tuple[str, ...]] = field(init=False, default_factory=dict, repr=False)
    build_duration_ns: int = field(init=False, default=0)

    def __post_init__(self) -> None:
        assets = set(self.run_graph.topology.assets_by_id)
        if self.source_asset_id not in assets:
            raise DominatorError(f"Unknown source asset: {self.source_asset_id}")
        if self.target_asset_id is not None and self.target_asset_id not in assets:
            raise DominatorError(f"Unknown target asset: {self.target_asset_id}")
        order = self.run_graph.topology.topological_order
        self._topological_index = {node: index for index, node in enumerate(order)}
        outgoing: dict[str, set[str]] = {node: set() for node in assets}
        for edge in self.run_graph.topology.transitions:
            outgoing[edge.source].add(edge.destination)
        # Store only immutable adjacency, not a transitive-closure table: an
        # all-pairs descendant cache would require O(V^2) memory on chains.
        self._static_outgoing = {node: tuple(sorted(children)) for node, children in outgoing.items()}

    def _reachable_from_source(self) -> set[str]:
        seen = {self.source_asset_id}
        stack = [self.source_asset_id]
        while stack:
            current = stack.pop()
            for successor in self.run_graph.active_successors(current):
                if successor not in seen:
                    seen.add(successor)
                    stack.append(successor)
        return seen

    def _make_snapshot(self, mutation_index: int, kind: str) -> DominatorSnapshot:
        return DominatorSnapshot(
            snapshot_id=f"SNAP_{mutation_index:04d}",
            mutation_index=mutation_index,
            snapshot_kind=kind,
            source_asset_id=self.source_asset_id,
            active_transition_ids=self.run_graph.active_edge_ids,
            reachable_asset_ids=frozenset(self._reachable),
            immediate_dominators=MappingProxyType(dict(self._idom)),
            dominator_depths=MappingProxyType(dict(self._depth)),
        )

    def _active_reachable_predecessors(self, asset_id: str) -> tuple[str, ...]:
        return tuple(
            edge.source
            for edge in self.run_graph.active_incoming_edges(asset_id)
            if edge.source in self._reachable
        )

    def _lca_of_predecessors(self, predecessors: tuple[str, ...]) -> str:
        if not predecessors:
            raise DominatorError("A reachable non-source vertex has no reachable predecessor.")
        if self._link_cut_tree is None:
            raise DominatorError("Link-Cut Tree has not been initialized.")
        result = predecessors[0]
        for predecessor in predecessors[1:]:
            result = self._link_cut_tree.lca(result, predecessor)
        return result

    def _attach(self, child: str, parent: str) -> None:
        if self._link_cut_tree is None:
            raise DominatorError("Link-Cut Tree has not been initialized.")
        self._link_cut_tree.link(child, parent)
        self._idom[child] = parent
        self._depth[child] = self._depth[parent] + 1
        self._children[parent].add(child)

    def build_initial(self) -> DominatorSnapshot:
        """Build the baseline dominator tree by topological predecessor LCAs."""
        started = perf_counter_ns()
        if self._built:
            raise DominatorError("Initial dominator tree has already been built.")
        assets = tuple(asset.asset_id for asset in self.run_graph.topology.assets)
        self._link_cut_tree = LinkCutTree(assets)
        self._reachable = self._reachable_from_source()
        self._idom.clear()
        self._depth = {self.source_asset_id: 0}
        self._children = {asset_id: set() for asset_id in assets}
        for asset_id in self.run_graph.topology.topological_order:
            if asset_id == self.source_asset_id or asset_id not in self._reachable:
                continue
            predecessors = self._active_reachable_predecessors(asset_id)
            parent = self._lca_of_predecessors(predecessors)
            self._attach(asset_id, parent)
        self._built = True
        snapshot = self._make_snapshot(0, "baseline")
        self._snapshot = snapshot
        self.build_duration_ns = perf_counter_ns() - started
        self.validate_invariants()
        return snapshot

    def _affected_region(self, start: str) -> frozenset[str]:
        """Return the forward closure in the immutable declared DAG."""
        seen: set[str] = set()
        stack = [start]
        while stack:
            current = stack.pop()
            if current in seen:
                continue
            seen.add(current)
            stack.extend(
                successor for successor in self._static_outgoing[current]
                if successor not in seen
            )
        return frozenset(seen)

    def apply_edge_deletion(self, deletion: EdgeDeletion) -> tuple[DominatorUpdateResult, ...]:
        """Apply one already-executed graph deletion and update its forward region."""
        if not self._built or self._snapshot is None or self._link_cut_tree is None:
            raise DominatorError("Build the initial dominator tree before applying deletions.")
        edge = deletion.transition
        if edge.edge_id not in self.run_graph.topology.transitions_by_id:
            raise DominatorError(f"Deletion references an unknown edge: {edge.edge_id}")
        if edge.edge_id in self.run_graph.active_edge_ids:
            raise DominatorError("RunGraph must disable the transition before engine update.")

        target_before = (
            self.target_asset_id in self._reachable if self.target_asset_id is not None else None
        )
        reachable_count_before = len(self._reachable)
        counts_before = self._link_cut_tree.operation_counts.copy()
        started = perf_counter_ns()

        if not deletion.was_enabled:
            snapshot = self._make_snapshot(deletion.sequence_index, "mutation")
            self._snapshot = snapshot
            metrics = DominatorUpdateMetrics(update_duration_ns=perf_counter_ns() - started)
            result = DominatorUpdateResult(
                deletion=deletion,
                mutation_status="already_disabled",
                target_reachable_before=target_before,
                target_reachable_after=target_before,
                reachable_count_before=reachable_count_before,
                reachable_count_after=reachable_count_before,
                disconnected_asset_ids=(),
                changed_immediate_dominators=(),
                metrics=metrics,
                boundary_transition_ids=(),
                snapshot=snapshot,
            )
            return (result,)

        # Deleting an edge whose source is not source-reachable, or whose
        # destination is already unreachable, cannot affect source dominators.
        if edge.source not in self._reachable or edge.destination not in self._reachable:
            snapshot = self._make_snapshot(deletion.sequence_index, "mutation")
            self._snapshot = snapshot
            metrics = DominatorUpdateMetrics(update_duration_ns=perf_counter_ns() - started)
            result = DominatorUpdateResult(
                deletion=deletion,
                mutation_status="no_reachable_effect",
                target_reachable_before=target_before,
                target_reachable_after=target_before,
                reachable_count_before=reachable_count_before,
                reachable_count_after=reachable_count_before,
                disconnected_asset_ids=(),
                changed_immediate_dominators=(),
                metrics=metrics,
                boundary_transition_ids=(),
                snapshot=snapshot,
            )
            return (result,)

        affected = self._affected_region(edge.destination)
        affected_reachable_before = affected.intersection(self._reachable)
        old_idom_in_affected = {vertex: self._idom.get(vertex) for vertex in affected}
        boundary_ids = {
            incoming.edge_id
            for vertex in affected
            for incoming in self.run_graph.active_incoming_edges(vertex)
            if incoming.source not in affected
        }

        # Detach every old represented parent edge in the affected region.
        # The LCT keeps each cut subtree intact; processing order is immaterial.
        for vertex in sorted(affected_reachable_before):
            old_parent = self._idom.get(vertex)
            if old_parent is not None:
                self._link_cut_tree.cut(vertex, old_parent)
                self._children[old_parent].discard(vertex)
                del self._idom[vertex]
                self._depth.pop(vertex, None)

        self._reachable.difference_update(affected)

        # Sort only the affected candidates by the immutable topological rank.
        # Scanning the complete topology order here would impose O(V) work even
        # for a small forward cone and would defeat the update-locality claim.
        ordered_affected = sorted(affected, key=self._topological_index.__getitem__)
        for vertex in ordered_affected:
            if vertex == self.source_asset_id:
                continue
            predecessors = self._active_reachable_predecessors(vertex)
            if not predecessors:
                continue
            parent = self._lca_of_predecessors(predecessors)
            self._reachable.add(vertex)
            self._attach(vertex, parent)

        disconnected = tuple(sorted(affected_reachable_before.difference(self._reachable)))
        changed = tuple(
            sorted(
                vertex for vertex in affected
                if old_idom_in_affected[vertex] != self._idom.get(vertex)
            )
        )
        target_after = (
            self.target_asset_id in self._reachable if self.target_asset_id is not None else None
        )
        snapshot = self._make_snapshot(deletion.sequence_index, "mutation")
        self._snapshot = snapshot
        counts_after = self._link_cut_tree.operation_counts
        metrics = DominatorUpdateMetrics(
            affected_candidate_count=len(affected),
            changed_immediate_dominator_count=len(changed),
            boundary_transition_count=len(boundary_ids),
            link_count=counts_after["link"] - counts_before["link"],
            cut_count=counts_after["cut"] - counts_before["cut"],
            lca_count=counts_after["lca"] - counts_before["lca"],
            update_duration_ns=perf_counter_ns() - started,
        )
        result = DominatorUpdateResult(
            deletion=deletion,
            mutation_status="applied",
            target_reachable_before=target_before,
            target_reachable_after=target_after,
            reachable_count_before=reachable_count_before,
            reachable_count_after=len(self._reachable),
            disconnected_asset_ids=disconnected,
            changed_immediate_dominators=changed,
            metrics=metrics,
            boundary_transition_ids=tuple(sorted(boundary_ids)),
            snapshot=snapshot,
        )
        self.validate_affected_invariants(affected)
        return (result,)

    @property
    def lct_operation_counts(self) -> Mapping[str, int]:
        """Return a detached snapshot of Link-Cut Tree operation counters."""
        if self._link_cut_tree is None:
            return MappingProxyType({})
        return MappingProxyType(dict(self._link_cut_tree.operation_counts))

    def get_snapshot(self) -> DominatorSnapshot:
        if self._snapshot is None:
            raise DominatorError("Initial dominator state has not been built.")
        return self._snapshot

    def get_target_dominator_chain(self, target_asset_id: str) -> tuple[str, ...] | None:
        if target_asset_id not in self.run_graph.topology.assets_by_id:
            raise DominatorError(f"Unknown target asset: {target_asset_id}")
        if target_asset_id not in self._reachable:
            return None
        chain = [target_asset_id]
        current = target_asset_id
        while current != self.source_asset_id:
            parent = self._idom.get(current)
            if parent is None:
                raise DominatorError(f"Broken dominator chain at {current}.")
            chain.append(parent)
            current = parent
            if len(chain) > len(self.run_graph.topology.assets):
                raise DominatorError("Cycle detected in immediate-dominator mapping.")
        chain.reverse()
        return tuple(chain)

    def get_dominator_subtree(self, root_asset_id: str) -> frozenset[str]:
        if root_asset_id not in self._reachable:
            return frozenset()
        result: set[str] = set()
        stack = [root_asset_id]
        while stack:
            current = stack.pop()
            if current in result:
                continue
            result.add(current)
            stack.extend(self._children[current] - result)
        return frozenset(result)

    def validate_affected_invariants(self, affected: frozenset[str]) -> None:
        """Validate only the region touched by the most recent update.

        This deliberately avoids a whole-graph or whole-dominator-tree scan on
        every production deletion.  The consolidated Validation.py suite
        performs the full-graph oracle and full structural checks after every
        tested mutation.
        """
        if self._link_cut_tree is None:
            raise DominatorError("Link-Cut Tree is missing.")
        for vertex in affected:
            if vertex not in self._reachable:
                if vertex in self._idom or vertex in self._depth:
                    raise DominatorError(f"Unreachable vertex {vertex} retains dominator state.")
                if any(
                    self._idom.get(child) == vertex
                    for child in self._children[vertex]
                ):
                    raise DominatorError(f"Unreachable vertex {vertex} retains a reachable child.")
                continue
            if vertex == self.source_asset_id:
                if self._depth.get(vertex) != 0:
                    raise DominatorError("Source dominator depth must remain zero.")
                continue
            parent = self._idom.get(vertex)
            if parent is None or parent not in self._reachable:
                raise DominatorError(f"Reachable vertex {vertex} has no valid immediate dominator.")
            if self._depth.get(vertex) != self._depth.get(parent, -2) + 1:
                raise DominatorError(f"Dominator depth mismatch for {vertex}.")
            if self._link_cut_tree.represented_parent(vertex) != parent:
                raise DominatorError(f"LCT represented parent disagrees for {vertex}.")
            if vertex not in self._children[parent]:
                raise DominatorError(f"Dominator child index missing {parent}->{vertex}.")
        for parent in affected:
            for child in self._children[parent]:
                if child not in self._reachable or self._idom.get(child) != parent:
                    raise DominatorError(f"Stale dominator child entry {parent}->{child}.")

    def validate_invariants(self, *, check_graph_reachability: bool = True) -> None:
        """Check represented-parent mapping, depths, LCT shape and optionally reachability.

        The full graph reachability comparison is intentionally optional during
        production updates because it scans the complete graph. Validation.py
        invokes it after every mutation in differential tests.
        """
        if not self._built and self._link_cut_tree is None:
            return
        if self._link_cut_tree is None:
            raise DominatorError("Link-Cut Tree is missing.")
        if check_graph_reachability:
            expected_reachable = self._reachable_from_source()
            if expected_reachable != self._reachable:
                raise DominatorError(
                    f"Reachability invariant failed: expected={sorted(expected_reachable)}, "
                    f"actual={sorted(self._reachable)}"
                )
        if set(self._depth) != self._reachable:
            raise DominatorError("Dominator depth keys must exactly equal reachable vertices.")
        if self._depth.get(self.source_asset_id) != 0:
            raise DominatorError("Source dominator depth must be zero.")
        if set(self._idom) != self._reachable.difference({self.source_asset_id}):
            raise DominatorError("Every reachable non-source vertex must have exactly one idom.")
        for vertex, parent in self._idom.items():
            if parent not in self._reachable or self._depth[vertex] != self._depth[parent] + 1:
                raise DominatorError(f"Invalid immediate-dominator parent/depth for {vertex}.")
            if self._link_cut_tree.represented_parent(vertex) != parent:
                raise DominatorError(f"LCT represented parent disagrees for {vertex}.")
            if vertex not in self._children[parent]:
                raise DominatorError(f"Dominator child index missing {parent}->{vertex}.")
        if self._link_cut_tree.find_root(self.source_asset_id) != self.source_asset_id:
            raise DominatorError("Source must remain the represented root of the dominator tree.")
        self._link_cut_tree.validate_structure()
