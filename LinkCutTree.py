"""Rooted Link-Cut Tree used to represent LatticeBAS dominator trees.

This implementation supports a fixed represented-root orientation.  It does
not expose makeroot/evert: the source of a simulation remains the root of its
reachable dominator tree.  The ``parent`` pointer is the standard Link-Cut Tree
pointer and may be either an auxiliary-splay parent or a represented-tree
path-parent.  It is a path-parent when the node is not one of that parent's
left/right auxiliary children.

Supported public operations are amortized O(log n) in the usual splay-based
Link-Cut Tree analysis.  This bound applies to these forest operations only;
it is not a complexity claim for the complete dynamic-dominator update.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Iterable


class LinkCutTreeError(ValueError):
    """Raised for invalid or unsupported dynamic-tree operations."""


@dataclass(slots=True)
class _LinkCutNode:
    """One internal splay node."""

    node_id: str
    parent: _LinkCutNode | None = None
    left: _LinkCutNode | None = None
    right: _LinkCutNode | None = None


class LinkCutTree:
    """Splay-based dynamic forest with fixed represented-root orientation."""

    def __init__(self, node_ids: Iterable[str]) -> None:
        identifiers = tuple(node_ids)
        if any(not isinstance(item, str) or not item for item in identifiers):
            raise LinkCutTreeError("Node IDs must be non-empty strings.")
        if len(set(identifiers)) != len(identifiers):
            raise LinkCutTreeError("Link-Cut Tree node IDs must be unique.")
        self._nodes = {item: _LinkCutNode(item) for item in identifiers}
        self.operation_counts: Counter[str] = Counter()

    def contains(self, node_id: str) -> bool:
        return node_id in self._nodes

    def _node(self, node_id: str) -> _LinkCutNode:
        try:
            return self._nodes[node_id]
        except KeyError as exc:
            raise LinkCutTreeError(f"Unknown Link-Cut Tree node: {node_id}") from exc

    @staticmethod
    def _is_aux_root(node: _LinkCutNode) -> bool:
        parent = node.parent
        return parent is None or (parent.left is not node and parent.right is not node)

    def _rotate(self, node: _LinkCutNode) -> None:
        parent = node.parent
        if parent is None:
            raise LinkCutTreeError("Cannot rotate an auxiliary root.")
        grandparent = parent.parent
        parent_is_aux_root = self._is_aux_root(parent)

        if node is parent.left:
            middle = node.right
            parent.left = middle
            if middle is not None:
                middle.parent = parent
            node.right = parent
        elif node is parent.right:
            middle = node.left
            parent.right = middle
            if middle is not None:
                middle.parent = parent
            node.left = parent
        else:
            raise LinkCutTreeError("Broken splay parent/child relationship.")

        parent.parent = node
        node.parent = grandparent
        if not parent_is_aux_root and grandparent is not None:
            if grandparent.left is parent:
                grandparent.left = node
            elif grandparent.right is parent:
                grandparent.right = node
            else:
                raise LinkCutTreeError("Broken grandparent/child relationship.")

    def _splay(self, node: _LinkCutNode) -> None:
        while not self._is_aux_root(node):
            parent = node.parent
            if parent is None:
                break
            if not self._is_aux_root(parent):
                grandparent = parent.parent
                if grandparent is None:
                    raise LinkCutTreeError("Missing grandparent during splay.")
                same_direction = (parent.left is node) == (grandparent.left is parent)
                self._rotate(parent if same_direction else node)
            self._rotate(node)
        self.operation_counts["splay"] += 1

    def _access_node(self, node: _LinkCutNode) -> _LinkCutNode | None:
        """Expose root-to-node path and return the highest node visited."""
        last: _LinkCutNode | None = None
        current: _LinkCutNode | None = node
        highest: _LinkCutNode | None = None
        while current is not None:
            self._splay(current)
            # The old right child becomes a virtual/path child.  Its parent
            # pointer intentionally remains current as a path-parent.
            current.right = last
            if last is not None:
                last.parent = current
            highest = current
            last = current
            current = current.parent
        self._splay(node)
        self.operation_counts["access"] += 1
        return highest

    def access(self, node_id: str) -> None:
        """Expose the represented root-to-node path."""
        self._access_node(self._node(node_id))

    def find_root(self, node_id: str) -> str:
        """Return the represented root of the component containing node_id."""
        node = self._node(node_id)
        self._access_node(node)
        root = node
        while root.left is not None:
            root = root.left
        self._splay(root)
        self.operation_counts["find_root"] += 1
        return root.node_id

    def connected(self, first_id: str, second_id: str) -> bool:
        self._node(first_id)
        self._node(second_id)
        result = self.find_root(first_id) == self.find_root(second_id)
        self.operation_counts["connected"] += 1
        return result

    def link(self, child_id: str, parent_id: str) -> None:
        """Attach a represented-tree root below a node in another component."""
        child = self._node(child_id)
        parent = self._node(parent_id)
        if child is parent:
            raise LinkCutTreeError("A node cannot be linked below itself.")
        if self.find_root(child_id) != child_id:
            raise LinkCutTreeError(f"{child_id} is not a represented-tree root.")
        if self.find_root(parent_id) == child_id:
            raise LinkCutTreeError("Link would create a represented-tree cycle.")
        self._access_node(parent)
        self._access_node(child)
        if child.parent is not None:
            raise LinkCutTreeError("Root node unexpectedly retains a path-parent.")
        child.parent = parent
        self.operation_counts["link"] += 1

    def _rightmost(self, node: _LinkCutNode) -> _LinkCutNode:
        current = node
        while current.right is not None:
            current = current.right
        return current

    def represented_parent(self, node_id: str) -> str | None:
        """Return the direct represented parent without exposing splay pointers."""
        node = self._node(node_id)
        self._access_node(node)
        if node.left is None:
            return None
        return self._rightmost(node.left).node_id

    def cut(self, child_id: str, parent_id: str | None = None) -> None:
        """Remove the represented edge from child to its direct parent."""
        child = self._node(child_id)
        self._access_node(child)
        if child.left is None:
            raise LinkCutTreeError(f"{child_id} is a represented-tree root and has no parent.")
        represented_parent = self._rightmost(child.left)
        if parent_id is not None and represented_parent.node_id != parent_id:
            raise LinkCutTreeError(
                f"{parent_id} is not the represented parent of {child_id}; "
                f"actual parent is {represented_parent.node_id}."
            )
        # Removing the entire exposed left auxiliary subtree separates the
        # direct represented edge; its internal path remains a valid tree.
        child.left.parent = None
        child.left = None
        self.operation_counts["cut"] += 1

    def lca(self, first_id: str, second_id: str) -> str:
        """Return the LCA in the fixed-root represented forest."""
        self._node(first_id)
        self._node(second_id)
        if self.find_root(first_id) != self.find_root(second_id):
            raise LinkCutTreeError("LCA is undefined for nodes in different represented trees.")
        self._access_node(self._node(first_id))
        result = self._access_node(self._node(second_id))
        if result is None:
            raise LinkCutTreeError("LCA operation failed to expose a common represented root.")
        self.operation_counts["lca"] += 1
        return result.node_id

    def validate_structure(self) -> None:
        """Validate pointer reciprocity and auxiliary-parent acyclicity.

        A node's parent pointer may be a path-parent, so reciprocity is required
        only when the parent names the node as its left or right child.
        """
        for node in self._nodes.values():
            if node.left is node or node.right is node or (node.left and node.left is node.right):
                raise LinkCutTreeError(f"Invalid self/duplicate child pointer at {node.node_id}.")
            if node.left is not None and node.left.parent is not node:
                raise LinkCutTreeError(f"Left-child parent mismatch at {node.node_id}.")
            if node.right is not None and node.right.parent is not node:
                raise LinkCutTreeError(f"Right-child parent mismatch at {node.node_id}.")

            seen: set[int] = set()
            current: _LinkCutNode | None = node
            while current is not None and not self._is_aux_root(current):
                marker = id(current)
                if marker in seen:
                    raise LinkCutTreeError("Auxiliary splay-parent cycle detected.")
                seen.add(marker)
                current = current.parent
        self.operation_counts["validate"] += 1
