"""Minimal, resizable dark GUI shell for LatticeBAS.
Presentation responsibilities only:
    - Collect topology/scenario selections and invoke controller callbacks.
    - Display Enterprise Graph and Dominator Tree canvases.
    - Provide a mutation timeline and selected-asset/run inspector.
    - Support mouse-drag panning and pointer-centred scroll-wheel zoom.
    - Export baseline/final graph PNGs to Reports/Graphs/.

The GUI must not implement graph validation, policy evaluation, reachability,
dominator maintenance, or Link-Cut Tree operations. All algorithmic behavior
is supplied by LatticeBAS.py through GUIActions callbacks.

Visual direction: charcoal/graphite surfaces, slate panels, muted lavender,
dusty blue, amber, sage, and rose semantic accents. No neon colors, gradients,
glow effects, or animated backgrounds.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Any

import customtkinter as ctk
import networkx as nx
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

COLORS: dict[str, str] = {
    "window": "#171A20",
    "panel": "#20252D",
    "raised": "#282F39",
    "border": "#343C47",
    "text": "#E4E7EC",
    "muted": "#A6AFBC",
    "lavender": "#9B91B7",
    "blue": "#748CA8",
    "amber": "#B99A68",
    "sage": "#789884",
    "rose": "#B4777C",
    "disabled": "#626B76",
}

WINDOW_WIDTH = 1600
WINDOW_HEIGHT = 900
WINDOW_MIN_WIDTH = 1280
WINDOW_MIN_HEIGHT = 720

@dataclass(frozen=True, slots=True)
class GUIRunRequest:
    """UI selections passed to the application controller without domain logic."""

    scenario_id: str
    source_asset_id: str
    target_asset_id: str
    defense_posture: str
    target_criticality: str

@dataclass(frozen=True, slots=True)
class GUIActions:
    """Callbacks injected by LatticeBAS.py; GUI has no controller import."""

    on_load_topology: Callable[[Path], None]
    on_run_analysis: Callable[[GUIRunRequest], None]
    on_guided_demo: Callable[[], None]
    on_run_validation: Callable[[], Any]
    on_reset: Callable[[], Any]

class InteractiveGraphCanvas(ctk.CTkFrame):
    """Matplotlib graph canvas with restrained styling and pan/zoom navigation."""

    def __init__(self, master: Any, *, view_name: str) -> None:
        super().__init__(master, fg_color=COLORS["panel"], corner_radius=8)
        self.view_name = view_name
        self._drag_origin: tuple[float, float] | None = None
        self._drag_xlim: tuple[float, float] | None = None
        self._drag_ylim: tuple[float, float] | None = None
        self._press_pixel: tuple[float, float] | None = None
        self._drag_moved = False
        self._node_positions: dict[str, tuple[float, float]] = {}
        self._node_select_callback: Callable[[str | None], None] | None = None
        self._home_xlim = (-1.0, 1.0)
        self._home_ylim = (-1.0, 1.0)

        self.figure = Figure(figsize=(11.2, 7.2), dpi=100, facecolor=COLORS["panel"])
        self.axes = self.figure.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.figure, master=self)
        self.canvas_widget = self.canvas.get_tk_widget()
        self.canvas_widget.configure(background=COLORS["panel"], highlightthickness=0)
        self.canvas_widget.pack(fill="both", expand=True, padx=4, pady=4)

        self.canvas.mpl_connect("button_press_event", self._on_mouse_press)
        self.canvas.mpl_connect("motion_notify_event", self._on_mouse_motion)
        self.canvas.mpl_connect("button_release_event", self._on_mouse_release)
        self.canvas.mpl_connect("scroll_event", self._on_mouse_scroll)
        self.show_placeholder("Load a topology and run an analysis to render this view.")

    def show_placeholder(self, message: str) -> None:
        """Clear the axes and show an instruction or empty-state message."""
        self.axes.clear()
        self.axes.set_facecolor(COLORS["panel"])
        self.axes.text(
            0.5,
            0.5,
            message,
            color=COLORS["muted"],
            fontsize=11,
            ha="center",
            va="center",
            wrap=True,
            transform=self.axes.transAxes,
        )
        self.axes.set_axis_off()
        self.axes.set_xlim(self._home_xlim)
        self.axes.set_ylim(self._home_ylim)
        self.canvas.draw_idle()

    def set_node_positions(self, positions: Mapping[str, Any]) -> bool:
        """Publish node coordinates and report whether the layout changed."""
        updated = {
            node_id: (float(position[0]), float(position[1]))
            for node_id, position in positions.items()
        }
        changed = updated != self._node_positions
        self._node_positions = updated
        return changed

    def set_node_select_callback(
        self, callback: Callable[[str | None], None] | None
    ) -> None:
        """Set the controller callback invoked by a node click or blank click."""
        self._node_select_callback = callback

    def fit_to_view(self) -> None:
        """Fit the current graph to its renderer-defined home bounds."""
        self.axes.set_xlim(self._home_xlim)
        self.axes.set_ylim(self._home_ylim)
        self.canvas.draw_idle()

    def reset_view(self) -> None:
        """Restore the initial camera bounds."""
        self.fit_to_view()

    def set_home_bounds(
        self,
        x_limits: tuple[float, float],
        y_limits: tuple[float, float],
        *,
        force_fit: bool = False,
    ) -> None:
        """Set renderer-provided bounds for Fit to View and Reset View."""
        changed = x_limits != self._home_xlim or y_limits != self._home_ylim
        self._home_xlim = x_limits
        self._home_ylim = y_limits
        # Re-rendering an unchanged topology should not reset the user's
        # viewport. A changed node layout, however, must be fitted even when
        # the outer coordinate bounds happen to remain numerically identical.
        if changed or force_fit:
            self.fit_to_view()

    def _on_mouse_press(self, event: Any) -> None:
        """Capture a potential pan or click gesture on the graph axes."""
        if event.inaxes is not self.axes or event.button != 1:
            return
        if event.x is None or event.y is None:
            return
        self._drag_origin = (float(event.xdata or 0.0), float(event.ydata or 0.0))
        self._press_pixel = (float(event.x), float(event.y))
        self._drag_moved = False
        self._drag_xlim = self.axes.get_xlim()
        self._drag_ylim = self.axes.get_ylim()

    def _on_mouse_motion(self, event: Any) -> None:
        """Pan only after a small movement threshold, preserving node clicks."""
        if self._press_pixel is None or self._drag_origin is None:
            return
        if event.x is None or event.y is None:
            return
        if self._drag_xlim is None or self._drag_ylim is None:
            return
        pixel_dx = float(event.x) - self._press_pixel[0]
        pixel_dy = float(event.y) - self._press_pixel[1]
        if not self._drag_moved and pixel_dx * pixel_dx + pixel_dy * pixel_dy < 16.0:
            return
        self._drag_moved = True
        pixel_width = max(float(self.axes.bbox.width), 1.0)
        pixel_height = max(float(self.axes.bbox.height), 1.0)
        data_dx = -pixel_dx / pixel_width * (self._drag_xlim[1] - self._drag_xlim[0])
        data_dy = -pixel_dy / pixel_height * (self._drag_ylim[1] - self._drag_ylim[0])
        self.axes.set_xlim(
            self._drag_xlim[0] + data_dx,
            self._drag_xlim[1] + data_dx,
        )
        self.axes.set_ylim(
            self._drag_ylim[0] + data_dy,
            self._drag_ylim[1] + data_dy,
        )
        self.canvas.draw_idle()

    def _nearest_node(self, event: Any, *, tolerance_pixels: float = 22.0) -> str | None:
        """Return the closest rendered node within a pixel-space hit radius."""
        if event.x is None or event.y is None or not self._node_positions:
            return None
        pixel_x, pixel_y = float(event.x), float(event.y)
        best_id: str | None = None
        best_distance_squared = tolerance_pixels * tolerance_pixels
        for node_id, coordinates in self._node_positions.items():
            x_display, y_display = self.axes.transData.transform(coordinates)
            delta_x = float(x_display) - pixel_x
            delta_y = float(y_display) - pixel_y
            distance_squared = delta_x * delta_x + delta_y * delta_y
            if distance_squared <= best_distance_squared:
                best_id = node_id
                best_distance_squared = distance_squared
        return best_id

    def _on_mouse_release(self, event: Any) -> None:
        """Finish a pan; treat a sub-threshold press/release as a node click."""
        was_click = self._press_pixel is not None and not self._drag_moved
        selected_node: str | None = None
        if was_click and event.inaxes is self.axes:
            selected_node = self._nearest_node(event)
        self._drag_origin = None
        self._drag_xlim = None
        self._drag_ylim = None
        self._press_pixel = None
        self._drag_moved = False
        if was_click and self._node_select_callback is not None:
            self._node_select_callback(selected_node)

    def _on_mouse_scroll(self, event: Any) -> None:
        """Zoom around the pointer rather than the centre of the axes."""
        if event.inaxes is not self.axes or event.xdata is None or event.ydata is None:
            return
        step = getattr(event, "step", 0)
        if not step:
            step = 1 if event.button == "up" else -1
        scale = 1.2 ** (-float(step))
        center_x = float(event.xdata)
        center_y = float(event.ydata)
        x_low, x_high = self.axes.get_xlim()
        y_low, y_high = self.axes.get_ylim()
        self.axes.set_xlim(
            center_x + (x_low - center_x) * scale,
            center_x + (x_high - center_x) * scale,
        )
        self.axes.set_ylim(
            center_y + (y_low - center_y) * scale,
            center_y + (y_high - center_y) * scale,
        )
        self.canvas.draw_idle()

def _snapshot_target_chain(snapshot: Any, target_id: str, source_id: str) -> tuple[str, ...] | None:
    """Reconstruct a target chain using snapshot data only."""
    if target_id not in snapshot.reachable_asset_ids:
        return None
    chain = [target_id]
    current = target_id
    while current != source_id:
        parent = snapshot.immediate_dominators.get(current)
        if parent is None:
            return None
        chain.append(parent)
        current = parent
        if len(chain) > len(snapshot.reachable_asset_ids):
            return None
    chain.reverse()
    return tuple(chain)

def _set_canvas_bounds(
    canvas: InteractiveGraphCanvas,
    positions: Mapping[str, Any],
    *,
    force_fit: bool = False,
) -> None:
    """Set safe plot limits and remember them for Fit/Reset View."""
    if not positions:
        canvas.set_home_bounds((-1.0, 1.0), (-1.0, 1.0), force_fit=force_fit)
        return
    xs = [float(position[0]) for position in positions.values()]
    ys = [float(position[1]) for position in positions.values()]
    x_span = max(max(xs) - min(xs), 0.25)
    y_span = max(max(ys) - min(ys), 0.25)
    x_pad = max(x_span * 0.12, 0.45)
    y_pad = max(y_span * 0.16, 0.45)
    canvas.set_home_bounds(
        (min(xs) - x_pad, max(xs) + x_pad),
        (min(ys) - y_pad, max(ys) + y_pad),
        force_fit=force_fit,
    )


def _layered_dag_positions(
    graph: nx.DiGraph,
    *,
    order_key: Callable[[str], str] | None = None,
) -> dict[str, tuple[float, float]]:
    """Return stable left-to-right positions from longest-path DAG layers.

    The layout is derived from the immutable topology, not the active-edge
    snapshot. Consequently, nodes keep the same coordinates while mutations
    disable transitions and the user moves through the timeline.
    """
    if not graph:
        return {}
    key = order_key or (lambda node_id: node_id)
    layer_by_node: dict[str, int] = {}
    for node_id in nx.topological_sort(graph):
        predecessors = tuple(graph.predecessors(node_id))
        layer_by_node[node_id] = (
            max(layer_by_node[parent] + 1 for parent in predecessors)
            if predecessors else 0
        )

    nodes_by_layer: dict[int, list[str]] = {}
    for node_id, layer in layer_by_node.items():
        nodes_by_layer.setdefault(layer, []).append(node_id)

    positions: dict[str, tuple[float, float]] = {}
    horizontal_gap = 3.4
    vertical_gap = 2.15
    for layer, node_ids in sorted(nodes_by_layer.items()):
        ordered_nodes = sorted(node_ids, key=key)
        vertical_center = (len(ordered_nodes) - 1) / 2.0
        for index, node_id in enumerate(ordered_nodes):
            positions[node_id] = (
                float(layer) * horizontal_gap,
                (vertical_center - index) * vertical_gap,
            )
    return positions


def _rooted_tree_positions(
    graph: nx.DiGraph,
    root_id: str,
    *,
    order_key: Callable[[str], str] | None = None,
) -> dict[str, tuple[float, float]]:
    """Lay out a rooted dominator tree deterministically, leaves left-to-right."""
    if not graph:
        return {}
    if root_id not in graph:
        return _layered_dag_positions(graph, order_key=order_key)

    key = order_key or (lambda node_id: node_id)
    positions: dict[str, tuple[float, float]] = {}
    next_leaf_x = 0.0
    visited: set[str] = set()

    def place(node_id: str, depth: int) -> float:
        nonlocal next_leaf_x
        visited.add(node_id)
        children = sorted(graph.successors(node_id), key=key)
        child_x = [place(child_id, depth + 1) for child_id in children]
        if child_x:
            x_position = sum(child_x) / len(child_x)
        else:
            x_position = next_leaf_x
            next_leaf_x += 1.0
        positions[node_id] = (x_position, -float(depth))
        return x_position

    place(root_id, 0)

    # A valid dominator tree is rooted at the source. Keep this defensive path
    # so a malformed presentation snapshot remains drawable rather than hiding
    # orphaned nodes; the engine's validation remains responsible for truth.
    orphaned = sorted(set(graph.nodes).difference(visited), key=key)
    for index, node_id in enumerate(orphaned):
        positions[node_id] = (next_leaf_x + index, -0.5)
    return positions


def _draw_asset_labels(
    axes: Any,
    positions: Mapping[str, tuple[float, float]],
    labels: Mapping[str, str],
    *,
    font_size: float,
) -> None:
    """Place labels just above nodes instead of across their markers."""
    for node_id in sorted(positions):
        label = labels.get(node_id, node_id)
        axes.annotate(
            label,
            positions[node_id],
            xytext=(0, 10),
            textcoords="offset points",
            ha="center",
            va="bottom",
            color=COLORS["text"],
            fontsize=font_size,
            zorder=6,
            bbox={
                "boxstyle": "round,pad=1.2",
                "facecolor": COLORS["panel"],
                "edgecolor": "none",
                "alpha": 0.88,
            },
        )

class LatticeBASGUI(ctk.CTk):
    """Resizable desktop window; all analysis operations are callback-driven."""

    def __init__(self, *, actions: GUIActions) -> None:
        ctk.set_appearance_mode("dark")
        super().__init__(fg_color=COLORS["window"])
        self.actions = actions
        self.title("LatticeBAS")
        self.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        # Keep the native Windows title bar and window-manager controls. The
        # user can resize, maximize, and restore the application normally.
        self.resizable(True, True)
        self.minsize(WINDOW_MIN_WIDTH, WINDOW_MIN_HEIGHT)
        self.configure(fg_color=COLORS["window"])

        self._scenario_items: list[tuple[str, str, str, str, str, str]] = []
        self._asset_items: list[tuple[str, str]] = []
        self._scenario_display_to_id: dict[str, str] = {}
        self._asset_display_to_id: dict[str, str] = {}
        self._snapshot_index = 0
        self._snapshot_count = 1
        self._analysis_snapshots: tuple[Mapping[str, Any], ...] = ()
        self._active_view_state: Mapping[str, Any] | None = None
        self._latest_result: Mapping[str, Any] | None = None
        self._selected_asset_id: str | None = None

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        self._build_header()
        self._build_workspace()
        self._build_timeline()
        self.set_status("Ready. Synthetic DAG analysis is local; no live network actions are performed.")

    def _build_header(self) -> None:
        header = ctk.CTkFrame(
            self, fg_color=COLORS["panel"], corner_radius=0, height=58
        )
        header.grid(row=0, column=0, sticky="ew")
        header.grid_propagate(False)
        header.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            header,
            text="LatticeBAS",
            text_color=COLORS["text"],
            font=ctk.CTkFont(family="Segoe UI", size=21, weight="bold"),
        ).grid(row=0, column=0, padx=(20, 18), pady=10, sticky="w")
        ctk.CTkLabel(
            header,
            text="DYNAMIC DOMINATOR ANALYSIS  /  v0.1.0",
            text_color=COLORS["muted"],
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
        ).grid(row=0, column=1, sticky="w")
        self._header_status = ctk.CTkLabel(
            header,
            text="LOCAL SIMULATION",
            text_color=COLORS["sage"],
            font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"),
        )
        self._header_status.grid(row=0, column=2, padx=22, sticky="e")

    def _build_workspace(self) -> None:
        workspace = ctk.CTkFrame(self, fg_color=COLORS["window"], corner_radius=0)
        workspace.grid(row=1, column=0, sticky="nsew", padx=14, pady=(12, 8))
        # Reserve compact sidebars and give the graph workspace the remaining
        # width. These constraints fit the 1600 px default and the 1280 px
        # minimum window without forcing the old 1860 px three-panel minimum.
        workspace.grid_columnconfigure(0, minsize=250, weight=0)
        workspace.grid_columnconfigure(1, minsize=620, weight=1)
        workspace.grid_columnconfigure(2, minsize=310, weight=0)
        workspace.grid_rowconfigure(0, weight=1)

        self._build_left_panel(workspace)
        self._build_graph_panel(workspace)
        self._build_inspector_panel(workspace)

    def _section_label(self, master: Any, text: str) -> ctk.CTkLabel:
        return ctk.CTkLabel(
            master,
            text=text.upper(),
            text_color=COLORS["muted"],
            font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"),
            anchor="w",
        )

    def _build_left_panel(self, master: Any) -> None:
        panel = ctk.CTkScrollableFrame(
            master,
            width=250,
            fg_color=COLORS["panel"],
            border_width=1,
            border_color=COLORS["border"],
            corner_radius=10,
            scrollbar_button_color=COLORS["border"],
            scrollbar_button_hover_color=COLORS["blue"],
        )
        panel.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        panel.grid_columnconfigure(0, weight=1)

        self._section_label(panel, "Topology").grid(
            row=0, column=0, padx=16, pady=(18, 8), sticky="ew"
        )
        self._topology_label = ctk.CTkLabel(
            panel,
            text="No topology loaded",
            text_color=COLORS["muted"],
            wraplength=215,
            justify="left",
            anchor="w",
        )
        self._topology_label.grid(row=1, column=0, padx=16, pady=(0, 8), sticky="ew")
        ctk.CTkButton(
            panel,
            text="Load JSON Topology",
            command=self._on_load_topology,
            fg_color=COLORS["raised"], hover_color=COLORS["border"],
            text_color=COLORS["text"], border_width=1, border_color=COLORS["border"],
        ).grid(row=2, column=0, padx=16, pady=(0, 14), sticky="ew")

        self._section_label(panel, "Scenario").grid(
            row=3, column=0, padx=16, pady=(4, 8), sticky="ew"
        )
        self._scenario_menu = self._option_menu(
            panel, ["Load scenario catalog"], command=self._on_scenario_selected
        )
        self._scenario_menu.grid(row=4, column=0, padx=16, pady=(0, 9), sticky="ew")

        self._section_label(panel, "Initial Foothold").grid(
            row=5, column=0, padx=16, pady=(1, 4), sticky="ew"
        )
        self._source_menu = self._option_menu(panel, ["Select source asset"])
        self._source_menu.grid(row=6, column=0, padx=16, pady=(0, 8), sticky="ew")

        self._section_label(panel, "Target Asset").grid(
            row=7, column=0, padx=16, pady=(1, 4), sticky="ew"
        )
        self._target_menu = self._option_menu(panel, ["Select target asset"])
        self._target_menu.grid(row=8, column=0, padx=16, pady=(0, 8), sticky="ew")

        self._section_label(panel, "Defense Posture").grid(
            row=9, column=0, padx=16, pady=(1, 4), sticky="ew"
        )
        self._posture_menu = self._option_menu(panel, ["standard", "weak", "hardened"])
        self._posture_menu.set("standard")
        self._posture_menu.grid(row=10, column=0, padx=16, pady=(0, 8), sticky="ew")

        self._section_label(panel, "Target Criticality").grid(
            row=11, column=0, padx=16, pady=(1, 4), sticky="ew"
        )
        self._criticality_menu = self._option_menu(panel, ["business", "high", "critical"])
        self._criticality_menu.set("critical")
        self._criticality_menu.grid(row=12, column=0, padx=16, pady=(0, 11), sticky="ew")

        self._section_label(panel, "Actions").grid(
            row=13, column=0, padx=16, pady=(2, 6), sticky="ew"
        )
        self._action_button(panel, "Run Analysis", self._on_run_analysis, COLORS["lavender"]).grid(
            row=14, column=0, padx=16, pady=3, sticky="ew"
        )
        self._action_button(panel, "Guided Demo", self._invoke_demo, COLORS["raised"]).grid(
            row=15, column=0, padx=16, pady=3, sticky="ew"
        )
        self._action_button(panel, "Run Validation", self._invoke_validation, COLORS["raised"]).grid(
            row=16, column=0, padx=16, pady=3, sticky="ew"
        )
        self._action_button(panel, "Reset Run", self._invoke_reset, COLORS["raised"]).grid(
            row=17, column=0, padx=16, pady=3, sticky="ew"
        )

        ctk.CTkLabel(
            panel,
            text="DAG-only model · deletion-only updates · synthetic assets",
            text_color=COLORS["muted"],
            wraplength=215,
            justify="left",
            font=ctk.CTkFont(size=10),
        ).grid(row=18, column=0, padx=16, pady=(10, 10), sticky="sw")

    def _option_menu(
        self,
        master: Any,
        values: Sequence[str],
        *,
        command: Callable[[str], None] | None = None,
    ) -> ctk.CTkOptionMenu:
        return ctk.CTkOptionMenu(
            master,
            values=list(values),
            command=command,
            fg_color=COLORS["raised"],
            button_color=COLORS["border"],
            button_hover_color=COLORS["blue"],
            dropdown_fg_color=COLORS["panel"],
            dropdown_hover_color=COLORS["raised"],
            text_color=COLORS["text"],
            dropdown_text_color=COLORS["text"],
        )

    def _action_button(
        self, master: Any, label: str, command: Callable[[], None], color: str
    ) -> ctk.CTkButton:
        text_color = COLORS["window"] if color == COLORS["lavender"] else COLORS["text"]
        return ctk.CTkButton(
            master,
            text=label,
            command=command,
            fg_color=color,
            hover_color=COLORS["blue"] if color != COLORS["lavender"] else "#AAA1C3",
            text_color=text_color,
            height=34,
        )

    def _build_graph_panel(self, master: Any) -> None:
        panel = ctk.CTkFrame(
            master, fg_color=COLORS["panel"], border_width=1,
            border_color=COLORS["border"], corner_radius=10,
        )
        panel.grid(row=0, column=1, sticky="nsew", padx=5)
        panel.grid_columnconfigure(0, weight=1)
        panel.grid_rowconfigure(1, weight=1)

        toolbar = ctk.CTkFrame(panel, fg_color=COLORS["panel"], corner_radius=0, height=42)
        toolbar.grid(row=0, column=0, sticky="ew", padx=12, pady=(8, 4))
        toolbar.grid_columnconfigure(0, weight=1)
        self._section_label(toolbar, "Network Analysis Workspace").grid(
            row=0, column=0, sticky="w", padx=4
        )
        ctk.CTkButton(
            toolbar, text="Fit to View", width=100, height=28,
            fg_color=COLORS["raised"], hover_color=COLORS["border"],
            command=self.fit_active_view,
        ).grid(row=0, column=1, padx=4)
        ctk.CTkButton(
            toolbar, text="Reset View", width=100, height=28,
            fg_color=COLORS["raised"], hover_color=COLORS["border"],
            command=self.reset_active_view,
        ).grid(row=0, column=2, padx=(4, 0))

        self._tabs = ctk.CTkTabview(
            panel,
            fg_color=COLORS["panel"],
            segmented_button_fg_color=COLORS["raised"],
            segmented_button_selected_color=COLORS["lavender"],
            segmented_button_selected_hover_color=COLORS["lavender"],
            segmented_button_unselected_color=COLORS["raised"],
            segmented_button_unselected_hover_color=COLORS["border"],
            text_color=COLORS["text"],
        )
        self._tabs.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 10))
        self._tabs.add("Enterprise Graph")
        self._tabs.add("Dominator Tree")
        self._enterprise_tab = self._tabs.tab("Enterprise Graph")
        self._dominator_tab = self._tabs.tab("Dominator Tree")
        self._enterprise_canvas = InteractiveGraphCanvas(
            self._enterprise_tab, view_name="Enterprise Graph"
        )
        self._enterprise_canvas.pack(fill="both", expand=True)
        self._dominator_canvas = InteractiveGraphCanvas(
            self._dominator_tab, view_name="Dominator Tree"
        )
        self._dominator_canvas.pack(fill="both", expand=True)
        self._enterprise_canvas.set_node_select_callback(self._on_node_selected)
        self._dominator_canvas.set_node_select_callback(self._on_node_selected)

    def _build_inspector_panel(self, master: Any) -> None:
        panel = ctk.CTkFrame(
            master, width=310, fg_color=COLORS["panel"], border_width=1,
            border_color=COLORS["border"], corner_radius=10,
        )
        panel.grid(row=0, column=2, sticky="nsew", padx=(10, 0))
        panel.grid_propagate(False)
        panel.grid_columnconfigure(0, weight=1)
        self._section_label(panel, "Analysis Inspector").grid(
            row=0, column=0, padx=18, pady=(18, 12), sticky="ew"
        )
        self._inspector_text = ctk.CTkTextbox(
            panel,
            fg_color=COLORS["raised"],
            text_color=COLORS["text"],
            border_width=0,
            corner_radius=8,
            wrap="word",
            font=ctk.CTkFont(family="Consolas", size=11),
        )
        self._inspector_text.grid(row=1, column=0, padx=12, pady=(0, 12), sticky="nsew")
        panel.grid_rowconfigure(1, weight=1)
        self._inspector_text.insert(
            "1.0",
            "RUN SUMMARY\n\n"
            "Topology: not loaded\n"
            "Scenario: not selected\n"
            "Source: —\n"
            "Target: —\n"
            "Target status: —\n\n"
            "TARGET DOMINATORS\n\n—\n\n"
            "SELECTED ASSET\n\nClick a rendered node to inspect its metadata.\n",
        )
        self._inspector_text.configure(state="disabled")

    def _build_timeline(self) -> None:
        panel = ctk.CTkFrame(
            self, fg_color=COLORS["panel"], border_width=1,
            border_color=COLORS["border"], corner_radius=10, height=118,
        )
        panel.grid(row=2, column=0, sticky="ew", padx=14, pady=(0, 12))
        panel.grid_propagate(False)
        panel.grid_columnconfigure(1, weight=1)

        self._section_label(panel, "Mutation Timeline").grid(
            row=0, column=0, padx=16, pady=(12, 4), sticky="w"
        )
        self._timeline_label = ctk.CTkLabel(
            panel, text="No run loaded", text_color=COLORS["text"]
        )
        self._timeline_label.grid(row=1, column=0, padx=16, pady=(0, 4), sticky="w")
        # CustomTkinter's slider normalizes against (to - from). Keep a valid
        # range even when there is no run; disable it until there are snapshots.
        self._timeline_slider = ctk.CTkSlider(
            panel, from_=0, to=1, number_of_steps=1, state="disabled",
            command=self._on_timeline_changed,
            fg_color=COLORS["raised"], progress_color=COLORS["lavender"],
            button_color=COLORS["lavender"], button_hover_color=COLORS["blue"],
        )
        self._timeline_slider.grid(row=0, column=1, rowspan=2, padx=18, sticky="ew")
        button_frame = ctk.CTkFrame(panel, fg_color="transparent")
        button_frame.grid(row=0, column=2, rowspan=2, padx=14)
        self._previous_button = ctk.CTkButton(
            button_frame, text="Previous", width=90, height=30,
            fg_color=COLORS["raised"], hover_color=COLORS["border"],
            command=lambda: self.select_snapshot(self._snapshot_index - 1),
            state="disabled",
        )
        self._previous_button.grid(row=0, column=0, padx=4)
        self._next_button = ctk.CTkButton(
            button_frame, text="Next", width=90, height=30,
            fg_color=COLORS["raised"], hover_color=COLORS["border"],
            command=lambda: self.select_snapshot(self._snapshot_index + 1),
            state="disabled",
        )
        self._next_button.grid(row=0, column=1, padx=4)
        self._status_label = ctk.CTkLabel(
            panel,
            text="Ready",
            text_color=COLORS["muted"],
            anchor="w",
            font=ctk.CTkFont(size=10),
        )
        self._status_label.grid(row=2, column=0, columnspan=3, padx=16, pady=(4, 8), sticky="ew")

    def set_input_choices(
        self,
        *,
        scenario_items: Sequence[tuple[str, str, str, str, str, str]],
        asset_items: Sequence[tuple[str, str]],
    ) -> None:
        """Populate scenario IDs, defaults, and selectable topology asset IDs.

        Each scenario tuple is: (scenario_id, name, source_id, target_id,
        defense_posture, target_criticality).
        """
        self._scenario_items = list(scenario_items)
        self._asset_items = list(asset_items)
        self._scenario_display_to_id = {
            f"{name}  [{scenario_id}]": scenario_id
            for scenario_id, name, *_ in scenario_items
        }
        self._asset_display_to_id = {
            f"{label}  ({asset_id})": asset_id for asset_id, label in asset_items
        }
        scenario_values = list(self._scenario_display_to_id) or ["No scenarios available"]
        asset_values = list(self._asset_display_to_id) or ["No assets available"]
        self._scenario_menu.configure(values=scenario_values)
        self._source_menu.configure(values=asset_values)
        self._target_menu.configure(values=asset_values)
        self._scenario_menu.set(scenario_values[0])
        self._source_menu.set(asset_values[0])
        self._target_menu.set(asset_values[-1])
        if self._scenario_items:
            self._on_scenario_selected(scenario_values[0])

    def _on_scenario_selected(self, scenario_id: str) -> None:
        """Apply a preset's source, target, posture, and criticality defaults."""
        selected_id = self._scenario_display_to_id.get(scenario_id, scenario_id)
        selected = next(
            (item for item in self._scenario_items if item[0] == selected_id), None
        )
        if selected is None:
            return
        _, _, source_id, target_id, defense_posture, target_criticality = selected
        asset_id_to_display = {
            asset_id: display for display, asset_id in self._asset_display_to_id.items()
        }
        if source_id in asset_id_to_display:
            self._source_menu.set(asset_id_to_display[source_id])
        if target_id in asset_id_to_display:
            self._target_menu.set(asset_id_to_display[target_id])
        self._posture_menu.set(defense_posture)
        self._criticality_menu.set(target_criticality)

    def set_status(self, message: str) -> None:
        """Display a short application status message."""
        self._status_label.configure(text=message)

    def display_analysis_result(self, result: Mapping[str, Any]) -> None:
        """Display a run summary and activate its immutable snapshot timeline."""
        self._latest_result = dict(result)
        self._selected_asset_id = None
        raw_snapshots = result.get("view_snapshots", ())
        self._analysis_snapshots = tuple(raw_snapshots)
        self.set_snapshot_count(len(self._analysis_snapshots) or 1)
        if self._analysis_snapshots:
            # A new run starts from a clean, fully fitted viewport. Subsequent
            # timeline navigation preserves the user's view when the layout
            # itself has not changed.
            self._enterprise_canvas.fit_to_view()
            self._dominator_canvas.fit_to_view()
            self.select_snapshot(len(self._analysis_snapshots) - 1)
        else:
            self._show_run_summary()
        self.set_status("Analysis result received.")

    def _show_run_summary(self) -> None:
        """Render the run summary using the currently selected snapshot."""
        result = self._latest_result
        state = self._active_view_state
        if result is None or state is None:
            return

        snapshot = state["snapshot"]
        source_id = state["source_asset_id"]
        target_id = state["target_asset_id"]
        target_reachable = target_id in snapshot.reachable_asset_ids
        chain = _snapshot_target_chain(snapshot, target_id, source_id) or ()
        policy = result.get("policy")
        policy_name = getattr(policy, "policy_name", "—")
        policy_classes = getattr(policy, "blocked_transition_classes", ())
        report_paths = result.get("report_paths", "—")
        witness_path = state.get("witness_path")
        is_endpoint_snapshot = self._snapshot_index in {
            0, max(0, len(self._analysis_snapshots) - 1)
        }
        if witness_path:
            witness_text = "  >  ".join(witness_path)
        elif not target_reachable:
            witness_text = "No witness path (target is unreachable)"
        elif is_endpoint_snapshot:
            witness_text = "No witness path was returned for this endpoint snapshot"
        else:
            witness_text = "Not recorded for intermediate snapshots"

        text = (
            "RUN SUMMARY\n\n"
            f"Run ID: {result.get('run_id', '—')}\n"
            f"Scenario: {result.get('scenario_id', '—')}\n"
            f"Snapshot: {snapshot.snapshot_id} ({snapshot.snapshot_kind})\n"
            f"Mutation index: {snapshot.mutation_index}\n"
            f"Source: {source_id}\n"
            f"Target: {target_id}\n"
            f"Target status: {'REACHABLE' if target_reachable else 'UNREACHABLE'}\n"
            f"Reachable assets: {len(snapshot.reachable_asset_ids)}\n"
            f"Policy: {policy_name}\n"
            f"Restricted transition classes: {len(policy_classes)}\n\n"
            "TARGET DOMINATOR CHAIN (CURRENT SNAPSHOT)\n\n"
            f"{'  >  '.join(chain) if chain else 'No reachable target chain'}\n\n"
            "WITNESS PATH (ILLUSTRATIVE)\n\n"
            f"{witness_text}\n\n"
            "REPORTS\n\n"
            f"{report_paths}\n\n"
            "SELECTED ASSET\n\n"
            "Click a rendered node to inspect its metadata."
        )
        self._inspector_text.configure(state="normal")
        self._inspector_text.delete("1.0", "end")
        self._inspector_text.insert("1.0", text)
        self._inspector_text.configure(state="disabled")

    def _on_node_selected(self, asset_id: str | None) -> None:
        """Update the inspector for a clicked node without changing analysis state."""
        state = self._active_view_state
        if asset_id is None or state is None:
            self._selected_asset_id = None
            self._show_run_summary()
            return
        topology = state["topology"]
        asset = topology.assets_by_id.get(asset_id)
        if asset is None:
            return
        self._selected_asset_id = asset_id
        snapshot = state["snapshot"]
        reachable = asset_id in snapshot.reachable_asset_ids
        immediate_dominator = snapshot.immediate_dominators.get(asset_id, "—")
        source_id = state["source_asset_id"]
        target_id = state["target_asset_id"]
        target_chain = _snapshot_target_chain(snapshot, target_id, source_id) or ()
        on_target_chain = asset_id in target_chain
        asset_role = []
        if asset_id == source_id:
            asset_role.append("Initial foothold")
        if asset_id == target_id:
            asset_role.append("Selected target")
        if asset.is_decoy:
            asset_role.append("Decoy asset")
        if on_target_chain and asset_id not in {source_id, target_id}:
            asset_role.append("Intermediate dominator / chokepoint")
        run_id = self._latest_result.get("run_id", "—") if self._latest_result else "—"
        text = (
            "SELECTED ASSET\n\n"
            f"Asset ID: {asset.asset_id}\n"
            f"Label: {asset.label}\n"
            f"Type: {asset.asset_type}\n"
            f"Zone: {asset.network_zone}\n"
            f"Criticality: {asset.criticality}\n"
            f"Reachable: {'Yes' if reachable else 'No'}\n"
            f"Immediate dominator: {immediate_dominator}\n"
            f"On target dominator chain: {'Yes' if on_target_chain else 'No'}\n"
            f"Role: {', '.join(asset_role) if asset_role else 'Ordinary modeled asset'}\n\n"
            f"Description: {asset.description or '—'}\n\n"
            "CURRENT ANALYSIS\n\n"
            f"Run ID: {run_id}\n"
            f"Snapshot: {snapshot.snapshot_id} ({snapshot.snapshot_kind})\n"
            f"Source: {source_id}\n"
            f"Target: {target_id}\n"
            f"Target status: {'Reachable' if target_id in snapshot.reachable_asset_ids else 'Unreachable'}\n"
            f"Target chain: {'  >  '.join(target_chain) if target_chain else 'No reachable target chain'}"
        )
        self._inspector_text.configure(state="normal")
        self._inspector_text.delete("1.0", "end")
        self._inspector_text.insert("1.0", text)
        self._inspector_text.configure(state="disabled")

    def render_enterprise_graph(self, view_state: Mapping[str, Any]) -> None:
        """Render all modeled assets and distinguish active/disabled transitions."""
        topology = view_state["topology"]
        snapshot = view_state["snapshot"]
        source_id = view_state["source_asset_id"]
        target_id = view_state["target_asset_id"]
        witness_path = view_state.get("witness_path") or ()
        reachable = set(snapshot.reachable_asset_ids)
        target_chain = _snapshot_target_chain(snapshot, target_id, source_id)
        chain_set = set(target_chain or ())
        witness_edges = set(zip(witness_path, witness_path[1:]))

        graph = nx.DiGraph()
        for asset in topology.assets:
            graph.add_node(asset.asset_id)
        for edge in topology.transitions:
            graph.add_edge(edge.source, edge.destination, edge_id=edge.edge_id)
        asset_labels = {asset.asset_id: asset.label for asset in topology.assets}
        positions = _layered_dag_positions(
            graph,
            order_key=lambda node_id: asset_labels.get(node_id, node_id).casefold(),
        )

        canvas = self._enterprise_canvas
        positions_changed = canvas.set_node_positions(positions)
        axes = canvas.axes
        axes.clear()
        axes.set_facecolor(COLORS["panel"])
        axes.set_title(
            f"Enterprise access-transition graph  |  mutation {snapshot.mutation_index}",
            color=COLORS["text"], fontsize=12, pad=16,
        )

        for edge in topology.transitions:
            pair = (edge.source, edge.destination)
            active = edge.edge_id in snapshot.active_transition_ids
            highlight = pair in witness_edges and active
            nx.draw_networkx_edges(
                graph, positions, edgelist=[pair], ax=axes,
                edge_color=COLORS["rose"] if highlight else (COLORS["blue"] if active else COLORS["disabled"]),
                width=2.0 if highlight else (1.15 if active else 0.9),
                style="solid" if active else "dashed",
                alpha=0.95 if active else 0.45,
                arrows=True, arrowsize=13, arrowstyle="-|>",
                connectionstyle="arc3,rad=0.035",
                min_source_margin=10, min_target_margin=12,
            )

        groups: dict[str, list[str]] = {
            "ordinary": [], "unreachable": [], "source": [], "target": [],
            "chokepoint": [], "decoy": [],
        }
        for asset in topology.assets:
            node_id = asset.asset_id
            if node_id == source_id:
                groups["source"].append(node_id)
            elif node_id == target_id:
                groups["target"].append(node_id)
            elif node_id in chain_set:
                groups["chokepoint"].append(node_id)
            elif node_id not in reachable:
                groups["unreachable"].append(node_id)
            elif asset.is_decoy:
                groups["decoy"].append(node_id)
            else:
                groups["ordinary"].append(node_id)
        styles = {
            "ordinary": (COLORS["blue"], 620),
            "unreachable": ("#49515C", 500),
            "source": (COLORS["sage"], 920),
            "target": (COLORS["lavender"], 920),
            "chokepoint": (COLORS["amber"], 780),
            "decoy": ("#8A8790", 620),
        }
        for group, node_ids in groups.items():
            if node_ids:
                color, size = styles[group]
                nx.draw_networkx_nodes(
                    graph, positions, nodelist=node_ids, node_color=color,
                    node_size=size, edgecolors=COLORS["border"], linewidths=1.1, ax=axes,
                )
        _draw_asset_labels(axes, positions, asset_labels, font_size=7.3)
        axes.text(
            0.01, 0.01,
            "Sage: source  ·  Lavender: target  ·  Amber: target dominator  ·  Dashed: disabled",
            transform=axes.transAxes, color=COLORS["muted"], fontsize=8,
            ha="left", va="bottom",
        )
        axes.set_axis_off()
        _set_canvas_bounds(canvas, positions, force_fit=positions_changed)
        canvas.canvas.draw_idle()

    def render_dominator_tree(self, view_state: Mapping[str, Any]) -> None:
        """Render the current immediate-dominator tree from the saved snapshot."""
        topology = view_state["topology"]
        snapshot = view_state["snapshot"]
        source_id = view_state["source_asset_id"]
        target_id = view_state["target_asset_id"]
        reachable = set(snapshot.reachable_asset_ids)
        chain = _snapshot_target_chain(snapshot, target_id, source_id)
        chain_set = set(chain or ())
        graph = nx.DiGraph()
        graph.add_nodes_from(sorted(reachable))
        for child, parent in snapshot.immediate_dominators.items():
            if child in reachable and parent in reachable:
                graph.add_edge(parent, child)
        labels_by_id = topology.assets_by_id
        positions = _rooted_tree_positions(
            graph,
            source_id,
            order_key=lambda node_id: labels_by_id[node_id].label.casefold(),
        )

        canvas = self._dominator_canvas
        positions_changed = canvas.set_node_positions(positions)
        axes = canvas.axes
        axes.clear()
        axes.set_facecolor(COLORS["panel"])
        axes.set_title(
            f"Dominator tree  |  {len(reachable)} reachable assets",
            color=COLORS["text"], fontsize=12, pad=16,
        )
        nx.draw_networkx_edges(
            graph, positions, ax=axes, edge_color=COLORS["blue"],
            width=1.5, arrows=True, arrowsize=14, arrowstyle="-|>",
        )
        groups: dict[str, list[str]] = {
            "ordinary": [], "source": [], "target": [], "chokepoint": [],
        }
        for node_id in reachable:
            if node_id == source_id:
                groups["source"].append(node_id)
            elif node_id == target_id:
                groups["target"].append(node_id)
            elif node_id in chain_set:
                groups["chokepoint"].append(node_id)
            else:
                groups["ordinary"].append(node_id)
        styles = {
            "ordinary": (COLORS["blue"], 700),
            "source": (COLORS["sage"], 960),
            "target": (COLORS["lavender"], 960),
            "chokepoint": (COLORS["amber"], 820),
        }
        for group, node_ids in groups.items():
            if node_ids:
                color, size = styles[group]
                nx.draw_networkx_nodes(
                    graph, positions, nodelist=node_ids, node_color=color,
                    node_size=size, edgecolors=COLORS["border"], linewidths=1.1, ax=axes,
                )
        _draw_asset_labels(
            axes,
            positions,
            {node: labels_by_id[node].label for node in reachable},
            font_size=7.5,
        )
        if not reachable:
            axes.text(0.5, 0.5, "No assets reachable from source", color=COLORS["muted"],
                      ha="center", va="center", transform=axes.transAxes)
        axes.set_axis_off()
        _set_canvas_bounds(canvas, positions, force_fit=positions_changed)
        canvas.canvas.draw_idle()

    def export_graph_images(
        self,
        run_id: str,
        baseline_state: Mapping[str, Any],
        final_state: Mapping[str, Any],
        reports_root: Path,
    ) -> tuple[Path, ...]:
        """Render and export baseline/final PNGs for both graph views.

        The renderer methods are deliberately separate so image export uses
        exactly the same presentation logic as the interactive canvas.
        """
        if not run_id.replace("_", "").isalnum():
            raise ValueError("run_id contains unsupported filename characters.")
        graph_dir = reports_root / "Graphs"
        graph_dir.mkdir(parents=True, exist_ok=True)
        outputs: list[Path] = []
        render_jobs = (
            ("enterprise", "baseline", self.render_enterprise_graph, baseline_state, self._enterprise_canvas),
            ("dominator", "baseline", self.render_dominator_tree, baseline_state, self._dominator_canvas),
            ("enterprise", "final", self.render_enterprise_graph, final_state, self._enterprise_canvas),
            ("dominator", "final", self.render_dominator_tree, final_state, self._dominator_canvas),
        )
        for view_name, state_name, renderer, state, graph_canvas in render_jobs:
            renderer(state)
            graph_canvas.fit_to_view()
            output = graph_dir / f"{run_id}_{view_name}_{state_name}.png"
            graph_canvas.figure.savefig(
                output, dpi=140, bbox_inches="tight", facecolor=COLORS["panel"]
            )
            outputs.append(output)
        return tuple(outputs)

    def _render_snapshot(self, index: int) -> None:
        """Render one saved state in both tabs without mutating simulation data."""
        if not self._analysis_snapshots:
            return
        state = self._analysis_snapshots[index]
        self._active_view_state = state
        self.render_enterprise_graph(state)
        self.render_dominator_tree(state)
        if self._selected_asset_id is not None:
            self._on_node_selected(self._selected_asset_id)
        else:
            self._show_run_summary()

    def clear_analysis_result(self) -> None:
        """Clear stale output when the user resets the current run."""
        self._enterprise_canvas.show_placeholder("Run an analysis to display the enterprise DAG.")
        self._dominator_canvas.show_placeholder("Run an analysis to display the dominator tree.")
        self._analysis_snapshots = ()
        self._active_view_state = None
        self._latest_result = None
        self._selected_asset_id = None
        self._tabs.set("Enterprise Graph")
        self._enterprise_canvas.set_node_positions({})
        self._dominator_canvas.set_node_positions({})
        self._inspector_text.configure(state="normal")
        self._inspector_text.delete("1.0", "end")
        self._inspector_text.insert("1.0", "No run selected.\n")
        self._inspector_text.configure(state="disabled")
        self.set_snapshot_count(1)

    def set_snapshot_count(self, count: int) -> None:
        """Configure a valid timeline range for the current run state."""
        self._snapshot_count = max(1, count)
        self._snapshot_index = 0
        has_analysis = bool(self._analysis_snapshots)
        can_navigate = has_analysis and self._snapshot_count > 1

        if can_navigate:
            self._timeline_slider.configure(
                from_=0,
                to=self._snapshot_count - 1,
                number_of_steps=self._snapshot_count - 1,
                state="normal",
            )
        else:
            # Never configure a zero-width slider range. CustomTkinter's
            # rendering math divides by (to - from); a disabled 0..1 range is
            # the stable empty/single-snapshot representation.
            self._timeline_slider.configure(
                from_=0,
                to=1,
                number_of_steps=1,
                state="disabled",
            )

        self._timeline_slider.set(0)
        if has_analysis:
            self._timeline_label.configure(
                text=f"Snapshot 0 / {self._snapshot_count - 1} — Baseline"
            )
        else:
            self._timeline_label.configure(text="No run loaded")

        self._previous_button.configure(state="disabled")
        self._next_button.configure(
            state="normal" if can_navigate else "disabled"
        )

    def select_snapshot(self, index: int) -> None:
        """Select a historical snapshot without mutating simulation state."""
        if not self._analysis_snapshots:
            return
        clamped = max(0, min(index, len(self._analysis_snapshots) - 1))
        self._snapshot_index = clamped
        self._timeline_slider.set(clamped)
        label = "Baseline" if clamped == 0 else f"Mutation {clamped}"
        self._timeline_label.configure(
            text=f"Snapshot {clamped} / {self._snapshot_count - 1} — {label}"
        )
        self._previous_button.configure(
            state="normal" if clamped > 0 else "disabled"
        )
        self._next_button.configure(
            state="normal" if clamped < self._snapshot_count - 1 else "disabled"
        )
        self._render_snapshot(clamped)
        self.set_status("Snapshot selected.")

    def fit_active_view(self) -> None:
        """Fit whichever graph tab is active."""
        active = self._active_canvas()
        active.fit_to_view()

    def reset_active_view(self) -> None:
        """Reset whichever graph tab is active."""
        self._active_canvas().reset_view()

    def _active_canvas(self) -> InteractiveGraphCanvas:
        return (
            self._dominator_canvas
            if self._tabs.get() == "Dominator Tree"
            else self._enterprise_canvas
        )

    def _on_load_topology(self) -> None:
        filename = filedialog.askopenfilename(
            title="Select LatticeBAS Enterprise DAG",
            filetypes=[("JSON topology", "*.json"), ("All files", "*.*")],
        )
        if not filename:
            return
        if self._invoke(lambda: self.actions.on_load_topology(Path(filename))):
            self._topology_label.configure(text=Path(filename).name)

    def _on_run_analysis(self) -> None:
        selected_scenario = self._scenario_menu.get()
        selected_source = self._source_menu.get()
        selected_target = self._target_menu.get()
        request = GUIRunRequest(
            scenario_id=self._scenario_display_to_id.get(selected_scenario, selected_scenario),
            source_asset_id=self._asset_display_to_id.get(selected_source, selected_source),
            target_asset_id=self._asset_display_to_id.get(selected_target, selected_target),
            defense_posture=self._posture_menu.get(),
            target_criticality=self._criticality_menu.get(),
        )
        self._invoke(lambda: self.actions.on_run_analysis(request))

    def _invoke_demo(self) -> None:
        self._invoke(self.actions.on_guided_demo)

    def _invoke_validation(self) -> None:
        self._invoke(self.actions.on_run_validation)

    def _invoke_reset(self) -> None:
        self._invoke(self.actions.on_reset)

    def _invoke(self, callback: Callable[[], Any]) -> bool:
        """Centralize callback exceptions; return success for UI state updates."""
        try:
            callback()
            return True
        except Exception as exc:  # noqa: BLE001 - UI callback boundary
            self.set_status(f"Operation not completed: {exc}")
            messagebox.showerror("LatticeBAS", str(exc), parent=self)
            return False

    def _on_timeline_changed(self, value: float) -> None:
        self.select_snapshot(round(value))
