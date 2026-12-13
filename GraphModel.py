"""Graph data model and topology-loading boundary for LatticeBAS v0.1.0.
This module owns the immutable enterprise topology, its run-local active-edge
state, JSON parsing, schema-level checks, directed-acyclic-graph validation,
and deterministic topological ordering. It deliberately contains no GUI,
policy, dominator, Link-Cut Tree, or report-writing logic.

Graph semantics:
    - A vertex is a synthetic enterprise asset or access state.
    - A directed edge is a modeled access/exposure transition.
    - The complete declared topology must be a DAG, even when an edge starts
      disabled. Runtime mutations are deletion-only.
    - A RunGraph is created afresh for every simulation; the Topology object
      remains unchanged.

Validation note:
    The topology loader implements strict runtime checks corresponding to
    Data/Schemas/EnterpriseDAG.schema.json and additional cross-record DAG
    invariants. Keep this implementation and the published JSON Schema in
    sync; every schema change must be accompanied by loader regression tests.
"""

from __future__ import annotations

import heapq
import json
import re
from collections import defaultdict, deque
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path


class GraphModelError(ValueError):
    """Raised when a topology or run-local graph operation is invalid."""

@dataclass(frozen=True, slots=True)
class AssetRecord:
    """Immutable asset metadata loaded from EnterpriseDAG.json."""

    asset_id: str
    label: str
    asset_type: str
    network_zone: str
    criticality: str
    is_decoy: bool = False
    description: str = ""

@dataclass(frozen=True, slots=True)
class TransitionRecord:
    """Immutable directed access-transition metadata."""

    edge_id: str
    source: str
    destination: str
    transition_class: str
    enabled: bool
    description: str = ""

@dataclass(frozen=True, slots=True)
class Topology:
    """Validated, immutable enterprise topology and deterministic DAG order."""

    topology_id: str
    name: str
    description: str
    assets: tuple[AssetRecord, ...]
    transitions: tuple[TransitionRecord, ...]
    topological_order: tuple[str, ...]

    @property
    def assets_by_id(self) -> dict[str, AssetRecord]:
        """Return an ID-indexed asset mapping."""
        return {asset.asset_id: asset for asset in self.assets}

    @property
    def transitions_by_id(self) -> dict[str, TransitionRecord]:
        """Return an ID-indexed transition mapping."""
        return {edge.edge_id: edge for edge in self.transitions}

@dataclass(frozen=True, slots=True)
class EdgeDeletion:
    """Auditable policy deletion event; origin supports future extensions."""

    sequence_index: int
    transition: TransitionRecord
    was_enabled: bool
    reason: str
    origin: str = "policy"
    caused_by_mutation_id: str | None = None

    @property
    def mutation_id(self) -> str:
        """Return the stable, one-based mutation identifier for this run."""
        return f"M{self.sequence_index:04d}"

    @property
    def applied(self) -> bool:
        """Whether this operation changed the active-edge set."""
        return self.was_enabled

@dataclass(slots=True)
class RunGraph:
    """Mutable, run-local active-edge view over an immutable Topology."""
    topology: Topology
    _active_edge_ids: set[str] = field(init=False, repr=False)
    _edge_by_id: dict[str, TransitionRecord] = field(init=False, repr=False)
    _outgoing: dict[str, tuple[str, ...]] = field(init=False, repr=False)
    _incoming: dict[str, tuple[str, ...]] = field(init=False, repr=False)
    _deletion_count: int = field(init=False, default=0, repr=False)

    def __post_init__(self) -> None:
        self._edge_by_id = self.topology.transitions_by_id
        self._active_edge_ids = {
            edge.edge_id for edge in self.topology.transitions if edge.enabled
        }
        outgoing: dict[str, list[str]] = defaultdict(list)
        incoming: dict[str, list[str]] = defaultdict(list)
        for edge in self.topology.transitions:
            outgoing[edge.source].append(edge.edge_id)
            incoming[edge.destination].append(edge.edge_id)
        self._outgoing = {
            node_id: tuple(sorted(edge_ids)) for node_id, edge_ids in outgoing.items()
        }
        self._incoming = {
            node_id: tuple(sorted(edge_ids)) for node_id, edge_ids in incoming.items()
        }

    @property
    def active_edge_ids(self) -> frozenset[str]:
        """Expose a read-only snapshot of active transition IDs."""
        return frozenset(self._active_edge_ids)

    @property
    def deletion_count(self) -> int:
        """Number of deletion requests processed by this run graph."""
        return self._deletion_count

    def get_asset(self, asset_id: str) -> AssetRecord:
        """Return an asset by ID or raise GraphModelError."""
        try:
            return self.topology.assets_by_id[asset_id]
        except KeyError as exc:
            raise GraphModelError(f"Unknown asset ID: {asset_id}") from exc

    def get_transition(self, edge_id: str) -> TransitionRecord:
        """Return a transition by ID or raise GraphModelError."""
        try:
            return self._edge_by_id[edge_id]
        except KeyError as exc:
            raise GraphModelError(f"Unknown edge ID: {edge_id}") from exc

    def active_outgoing_edges(self, asset_id: str) -> tuple[TransitionRecord, ...]:
        """Return enabled outgoing transitions in deterministic edge-ID order."""
        self.get_asset(asset_id)
        return tuple(
            self._edge_by_id[edge_id]
            for edge_id in self._outgoing.get(asset_id, ())
            if edge_id in self._active_edge_ids
        )

    def active_incoming_edges(self, asset_id: str) -> tuple[TransitionRecord, ...]:
        """Return enabled incoming transitions in deterministic edge-ID order."""
        self.get_asset(asset_id)
        return tuple(
            self._edge_by_id[edge_id]
            for edge_id in self._incoming.get(asset_id, ())
            if edge_id in self._active_edge_ids
        )

    def active_edges_for_class(self, transition_class: str) -> tuple[TransitionRecord, ...]:
        """Return enabled edges of one policy-addressable class in stable order."""
        return tuple(
            self._edge_by_id[edge_id]
            for edge_id in sorted(self._active_edge_ids)
            if self._edge_by_id[edge_id].transition_class == transition_class
        )

    def active_successors(self, asset_id: str) -> tuple[str, ...]:
        """Return unique active successor IDs in deterministic order."""
        return tuple(
            edge.destination for edge in self.active_outgoing_edges(asset_id)
        )

    def active_predecessors(self, asset_id: str) -> tuple[str, ...]:
        """Return unique active predecessor IDs in deterministic order."""
        return tuple(
            edge.source for edge in self.active_incoming_edges(asset_id)
        )

    def disable_transition(
        self,
        edge_id: str,
        *,
        reason: str,
        origin: str = "policy",
        caused_by_mutation_id: str | None = None,
    ) -> EdgeDeletion:
        """Disable one transition and return an auditable deletion event.
        ``origin`` is ``policy`` for v0.1.0 policy-selected transitions. The
        ``induced`` value remains reserved for a possible future update method;
        the v0.1.0 dominator engine does not synthesize additional deletions.
        Repeated deletion is an explicit no-op. The graph is mutated before the
        event is passed to DominatorEngine.
        """
        if origin not in {"policy", "induced"}:
            raise GraphModelError("Deletion origin must be 'policy' or 'induced'.")
        if origin == "policy" and caused_by_mutation_id is not None:
            raise GraphModelError("Policy-origin deletions cannot have a parent mutation ID.")
        if origin == "induced" and not caused_by_mutation_id:
            raise GraphModelError("Induced deletions require caused_by_mutation_id.")
        transition = self.get_transition(edge_id)
        was_enabled = edge_id in self._active_edge_ids
        self._deletion_count += 1
        if was_enabled:
            self._active_edge_ids.remove(edge_id)
        return EdgeDeletion(
            sequence_index=self._deletion_count,
            transition=transition,
            was_enabled=was_enabled,
            reason=reason,
            origin=origin,
            caused_by_mutation_id=caused_by_mutation_id,
        )

    def find_witness_path(self, source: str, target: str) -> tuple[str, ...] | None:
        """Return one deterministic BFS witness path, or ``None`` if unreachable.
        This helper is for visualization only. It does not rank routes, compute
        a shortest-risk path, or predict an adversary's route choice.
        """
        self.get_asset(source)
        self.get_asset(target)
        if source == target:
            return (source,)

        queue: deque[str] = deque([source])
        predecessor: dict[str, str | None] = {source: None}
        while queue:
            current = queue.popleft()
            for successor in self.active_successors(current):
                if successor in predecessor:
                    continue
                predecessor[successor] = current
                if successor == target:
                    path: list[str] = [target]
                    cursor = target
                    while predecessor[cursor] is not None:
                        previous = predecessor[cursor]
                        if previous is None:
                            break
                        cursor = previous
                        path.append(cursor)
                    path.reverse()
                    return tuple(path)
                queue.append(successor)
        return None

_ASSET_ID_RE = re.compile(r"^[a-z][a-z0-9_]{1,63}$")
_EDGE_ID_RE = re.compile(r"^[A-Z][A-Z0-9_-]{1,31}$")
_CLASS_ID_RE = re.compile(r"^[a-z][a-z0-9_]{1,63}$")
_ALLOWED_ZONES = {
    "third_party", "dmz", "tenant", "engineering", "remote_access",
    "corporate", "restricted", "management", "deception",
}
_ALLOWED_CRITICALITIES = {"low", "medium", "high", "critical"}
_TOPOLOGY_KEYS = {
    "schema_version", "topology_id", "name", "description", "assets", "transitions"
}
_ASSET_KEYS = {
    "asset_id", "label", "asset_type", "network_zone", "criticality",
    "is_decoy", "description",
}
_TRANSITION_KEYS = {
    "edge_id", "source", "destination", "transition_class", "enabled", "description"
}

def _require_mapping(value: object, context: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise GraphModelError(f"{context} must be a JSON object.")
    return value

def _require_string(
    record: dict[str, object],
    field_name: str,
    context: str,
    *,
    max_length: int | None = None,
) -> str:
    value = record.get(field_name)
    if not isinstance(value, str) or not value:
        raise GraphModelError(f"{context}.{field_name} must be a non-empty string.")
    if max_length is not None and len(value) > max_length:
        raise GraphModelError(
            f"{context}.{field_name} must contain at most {max_length} characters."
        )
    return value

def load_topology(path: Path) -> Topology:
    """Load, validate, and freeze a user-selected topology JSON file.

    The checks implemented here mirror Data/Schemas/EnterpriseDAG.schema.json
    and enforce cross-record graph invariants that JSON Schema cannot express.
    No third-party JSON-schema package is required at runtime.
    """
    try:
        raw_value = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise GraphModelError(f"Unable to read topology file: {path}") from exc
    except json.JSONDecodeError as exc:
        raise GraphModelError(
            f"Malformed topology JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}"
        ) from exc

    raw = _require_mapping(raw_value, "topology")
    if set(raw) != _TOPOLOGY_KEYS:
        missing = sorted(_TOPOLOGY_KEYS.difference(raw))
        extra = sorted(set(raw).difference(_TOPOLOGY_KEYS))
        raise GraphModelError(f"Topology fields mismatch; missing={missing}, extra={extra}.")
    if raw.get("schema_version") != 1 or isinstance(raw.get("schema_version"), bool):
        raise GraphModelError("Unsupported topology schema_version; expected integer 1.")

    topology_id = _require_string(raw, "topology_id", "topology")
    if not re.fullmatch(r"^[a-z][a-z0-9-]{2,63}$", topology_id):
        raise GraphModelError("topology.topology_id must be a lowercase slug (3–64 characters).")
    name = _require_string(raw, "name", "topology", max_length=120)
    description_value = raw.get("description")
    if not isinstance(description_value, str) or len(description_value) > 500:
        raise GraphModelError("topology.description must be a string of at most 500 characters.")

    raw_assets = raw.get("assets")
    raw_edges = raw.get("transitions")
    if not isinstance(raw_assets, list) or not raw_assets:
        raise GraphModelError("topology.assets must be a non-empty array.")
    if not isinstance(raw_edges, list):
        raise GraphModelError("topology.transitions must be an array.")

    assets: list[AssetRecord] = []
    asset_ids: set[str] = set()
    for index, raw_asset in enumerate(raw_assets):
        context = f"assets[{index}]"
        item = _require_mapping(raw_asset, context)
        if set(item) != _ASSET_KEYS:
            raise GraphModelError(f"{context} fields must be exactly {sorted(_ASSET_KEYS)}.")
        asset_id = _require_string(item, "asset_id", context)
        if not _ASSET_ID_RE.fullmatch(asset_id):
            raise GraphModelError(f"{context}.asset_id has an invalid identifier format.")
        if asset_id in asset_ids:
            raise GraphModelError(f"Duplicate asset_id: {asset_id}")
        asset_ids.add(asset_id)
        label = _require_string(item, "label", context, max_length=100)
        asset_type = _require_string(item, "asset_type", context)
        if not _CLASS_ID_RE.fullmatch(asset_type):
            raise GraphModelError(f"{context}.asset_type has an invalid identifier format.")
        network_zone = _require_string(item, "network_zone", context)
        if network_zone not in _ALLOWED_ZONES:
            raise GraphModelError(f"Unsupported network_zone in {context}: {network_zone}")
        criticality = _require_string(item, "criticality", context)
        if criticality not in _ALLOWED_CRITICALITIES:
            raise GraphModelError(f"Unsupported criticality in {context}: {criticality}")
        is_decoy = item.get("is_decoy")
        asset_description = item.get("description")
        if not isinstance(is_decoy, bool):
            raise GraphModelError(f"{context}.is_decoy must be a Boolean.")
        if not isinstance(asset_description, str) or len(asset_description) > 300:
            raise GraphModelError(f"{context}.description must be a string of at most 300 characters.")
        assets.append(
            AssetRecord(
                asset_id=asset_id,
                label=label,
                asset_type=asset_type,
                network_zone=network_zone,
                criticality=criticality,
                is_decoy=is_decoy,
                description=asset_description,
            )
        )

    transitions: list[TransitionRecord] = []
    edge_ids: set[str] = set()
    endpoint_pairs: set[tuple[str, str]] = set()
    for index, raw_edge in enumerate(raw_edges):
        context = f"transitions[{index}]"
        item = _require_mapping(raw_edge, context)
        if set(item) != _TRANSITION_KEYS:
            raise GraphModelError(f"{context} fields must be exactly {sorted(_TRANSITION_KEYS)}.")
        edge_id = _require_string(item, "edge_id", context)
        if not _EDGE_ID_RE.fullmatch(edge_id):
            raise GraphModelError(f"{context}.edge_id has an invalid identifier format.")
        if edge_id in edge_ids:
            raise GraphModelError(f"Duplicate edge_id: {edge_id}")
        edge_ids.add(edge_id)
        source = _require_string(item, "source", context)
        destination = _require_string(item, "destination", context)
        if source not in asset_ids or destination not in asset_ids:
            raise GraphModelError(
                f"{context} references unknown endpoint(s): {source} -> {destination}."
            )
        if source == destination:
            raise GraphModelError(f"Self-loop is not valid in a DAG: {edge_id}")
        pair = (source, destination)
        if pair in endpoint_pairs:
            raise GraphModelError(f"Duplicate ordered endpoint pair: {source} -> {destination}")
        endpoint_pairs.add(pair)
        transition_class = _require_string(item, "transition_class", context)
        if not _CLASS_ID_RE.fullmatch(transition_class):
            raise GraphModelError(f"{context}.transition_class has an invalid identifier format.")
        enabled = item.get("enabled")
        edge_description = item.get("description")
        if not isinstance(enabled, bool):
            raise GraphModelError(f"{context}.enabled must be a Boolean.")
        if not isinstance(edge_description, str) or len(edge_description) > 300:
            raise GraphModelError(f"{context}.description must be a string of at most 300 characters.")
        transitions.append(
            TransitionRecord(
                edge_id=edge_id,
                source=source,
                destination=destination,
                transition_class=transition_class,
                enabled=enabled,
                description=edge_description,
            )
        )

    order = topological_order(asset_ids, transitions)
    return Topology(
        topology_id=topology_id,
        name=name,
        description=description_value,
        assets=tuple(assets),
        transitions=tuple(transitions),
        topological_order=order,
    )

def topological_order(
    asset_ids: Iterable[str], transitions: Iterable[TransitionRecord]
) -> tuple[str, ...]:
    """Return a deterministic Kahn topological order or reject a cyclic graph.

    Every declared transition participates, including initially disabled ones.
    The heap provides a stable asset-ID tie-breaker independent of JSON order.
    """
    nodes = tuple(asset_ids)
    if len(set(nodes)) != len(nodes):
        raise GraphModelError("Asset IDs supplied to topological_order must be unique.")
    indegree = {node_id: 0 for node_id in nodes}
    outgoing: dict[str, list[str]] = {node_id: [] for node_id in nodes}
    for edge in transitions:
        if edge.source not in indegree or edge.destination not in indegree:
            raise GraphModelError(f"Transition {edge.edge_id} references an unknown asset.")
        outgoing[edge.source].append(edge.destination)
        indegree[edge.destination] += 1
    for successors in outgoing.values():
        successors.sort()

    ready = [node_id for node_id, degree in indegree.items() if degree == 0]
    heapq.heapify(ready)
    ordered: list[str] = []
    while ready:
        current = heapq.heappop(ready)
        ordered.append(current)
        for successor in outgoing[current]:
            indegree[successor] -= 1
            if indegree[successor] == 0:
                heapq.heappush(ready, successor)

    if len(ordered) != len(nodes):
        cyclic = sorted(node_id for node_id, degree in indegree.items() if degree > 0)
        raise GraphModelError(f"Topology contains a directed cycle involving: {cyclic}")
    return tuple(ordered)

def create_run_graph(topology: Topology) -> RunGraph:
    """Create an isolated active-edge state for one simulation run."""
    return RunGraph(topology=topology)
