"""Minimal, fixed-size dark GUI shell for LatticeBAS.

Presentation responsibilities only:
    - Collect topology/scenario selections and invoke controller callbacks.
    - Display Enterprise Graph and Dominator Tree canvases.
    - Provide a mutation timeline and selected-asset/run inspector.
    - Support mouse-drag panning and pointer-centred scroll-wheel zoom.
    - Export graph PNGs to Reports/Graphs/ once real renderers are connected.

The GUI must not implement graph validation, policy evaluation, reachability,
dominator maintenance, or Link-Cut Tree operations. All algorithmic behavior
is supplied by LatticeBAS.py through GUIActions callbacks.

Visual direction: charcoal/graphite surfaces, slate panels, muted lavender,
dusty blue, amber, sage, and rose semantic accents. No neon colors, gradients,
glow effects, or animated backgrounds.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Any, Callable, Mapping, Sequence

import customtkinter as ctk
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

WINDOW_WIDTH = 1920
WINDOW_HEIGHT = 1080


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
    """Matplotlib canvas shell with implemented pan/zoom and placeholder render.

    Graph drawing and node hit-testing are intentionally not implemented in
    this scaffold. The navigation gestures are implemented independently so
    their event handling can be tested before the graph renderer is connected.
    """

    def __init__(self, master: Any, *, view_name: str) -> None:
        super().__init__(master, fg_color=COLORS["panel"], corner_radius=8)
        self.view_name = view_name
        self._drag_origin: tuple[float, float] | None = None
        self._drag_xlim: tuple[float, float] | None = None
        self._drag_ylim: tuple[float, float] | None = None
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
        """Clear the axes and show a neutral scaffold message."""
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
    ) -> None:
        """Set renderer-provided bounds for Fit to View and Reset View."""
        self._home_xlim = x_limits
        self._home_ylim = y_limits
        self.fit_to_view()

    def _on_mouse_press(self, event: Any) -> None:
        """Begin panning on a left-button press over the axes background."""
        if event.inaxes is not self.axes or event.button != 1:
            return
        if event.xdata is None or event.ydata is None:
            return
        self._drag_origin = (float(event.xdata), float(event.ydata))
        self._drag_xlim = self.axes.get_xlim()
        self._drag_ylim = self.axes.get_ylim()

    def _on_mouse_motion(self, event: Any) -> None:
        """Translate the visible bounds while the left button is held."""
        if self._drag_origin is None or event.inaxes is not self.axes:
            return
        if event.xdata is None or event.ydata is None:
            return
        if self._drag_xlim is None or self._drag_ylim is None:
            return
        delta_x = self._drag_origin[0] - float(event.xdata)
        delta_y = self._drag_origin[1] - float(event.ydata)
        self.axes.set_xlim(
            self._drag_xlim[0] + delta_x,
            self._drag_xlim[1] + delta_x,
        )
        self.axes.set_ylim(
            self._drag_ylim[0] + delta_y,
            self._drag_ylim[1] + delta_y,
        )
        self.canvas.draw_idle()

    def _on_mouse_release(self, event: Any) -> None:
        """End a pan gesture."""
        self._drag_origin = None
        self._drag_xlim = None
        self._drag_ylim = None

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


class LatticeBASGUI(ctk.CTk):
    """Fixed-size desktop window; all analysis operations are callback-driven."""

    def __init__(self, *, actions: GUIActions) -> None:
        ctk.set_appearance_mode("dark")
        super().__init__(fg_color=COLORS["window"])
        self.actions = actions
        self.title("LatticeBAS")
        self.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.resizable(False, False)
        self.minsize(WINDOW_WIDTH, WINDOW_HEIGHT)
        self.maxsize(WINDOW_WIDTH, WINDOW_HEIGHT)
        self.configure(fg_color=COLORS["window"])

        self._scenario_items: list[tuple[str, str, str, str, str, str]] = []
        self._asset_items: list[tuple[str, str]] = []
        self._scenario_display_to_id: dict[str, str] = {}
        self._asset_display_to_id: dict[str, str] = {}
        self._snapshot_index = 0
        self._snapshot_count = 1
        self._analysis_snapshots: tuple[Mapping[str, Any], ...] = ()

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        self._build_header()
        self._build_workspace()
        self._build_timeline()
        self.set_status("Design scaffold loaded. Analysis algorithms are pending implementation.")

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
        workspace.grid_columnconfigure(0, minsize=300, weight=0)
        workspace.grid_columnconfigure(1, minsize=1180, weight=1)
        workspace.grid_columnconfigure(2, minsize=380, weight=0)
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
        panel = ctk.CTkFrame(
            master, width=300, fg_color=COLORS["panel"],
            border_width=1, border_color=COLORS["border"], corner_radius=10,
        )
        panel.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        panel.grid_propagate(False)
        panel.grid_columnconfigure(0, weight=1)

        self._section_label(panel, "Topology").grid(
            row=0, column=0, padx=16, pady=(18, 8), sticky="ew"
        )
        self._topology_label = ctk.CTkLabel(
            panel,
            text="No topology loaded",
            text_color=COLORS["muted"],
            wraplength=260,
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
            wraplength=260,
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

    def _build_inspector_panel(self, master: Any) -> None:
        panel = ctk.CTkFrame(
            master, width=380, fg_color=COLORS["panel"], border_width=1,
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
            font=ctk.CTkFont(family="Consolas", size=12),
        )
        self._inspector_text.grid(row=1, column=0, padx=14, pady=(0, 14), sticky="nsew")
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
            panel, text="Snapshot 0 / 0 — Baseline", text_color=COLORS["text"]
        )
        self._timeline_label.grid(row=1, column=0, padx=16, pady=(0, 4), sticky="w")
        self._timeline_slider = ctk.CTkSlider(
            panel, from_=0, to=0, number_of_steps=0,
            command=self._on_timeline_changed,
            fg_color=COLORS["raised"], progress_color=COLORS["lavender"],
            button_color=COLORS["lavender"], button_hover_color=COLORS["blue"],
        )
        self._timeline_slider.grid(row=0, column=1, rowspan=2, padx=18, sticky="ew")
        button_frame = ctk.CTkFrame(panel, fg_color="transparent")
        button_frame.grid(row=0, column=2, rowspan=2, padx=14)
        ctk.CTkButton(
            button_frame, text="Previous", width=90, height=30,
            fg_color=COLORS["raised"], hover_color=COLORS["border"],
            command=lambda: self.select_snapshot(self._snapshot_index - 1),
        ).grid(row=0, column=0, padx=4)
        ctk.CTkButton(
            button_frame, text="Next", width=90, height=30,
            fg_color=COLORS["raised"], hover_color=COLORS["border"],
            command=lambda: self.select_snapshot(self._snapshot_index + 1),
        ).grid(row=0, column=1, padx=4)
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
        target_status = "REACHABLE" if result.get("target_reachable") else "UNREACHABLE"
        chain = result.get("target_dominator_chain") or ()
        text = (
            "RUN RESULT\n\n"
            f"Run ID: {result.get('run_id', '—')}\n"
            f"Target status: {target_status}\n\n"
            "TARGET DOMINATOR CHAIN\n\n"
            f"{'  >  '.join(chain) if chain else 'No reachable target chain'}\n\n"
            "WITNESS PATH (ILLUSTRATIVE)\n\n"
            f"{'  >  '.join(result.get('witness_path') or ()) or 'No witness path'}\n\n"
            "REPORTS\n\n"
            f"{result.get('report_paths', '—')}\n"
        )
        self._inspector_text.configure(state="normal")
        self._inspector_text.delete("1.0", "end")
        self._inspector_text.insert("1.0", text)
        self._inspector_text.configure(state="disabled")
        raw_snapshots = result.get("view_snapshots", ())
        self._analysis_snapshots = tuple(raw_snapshots)
        self.set_snapshot_count(len(self._analysis_snapshots) or 1)
        if self._analysis_snapshots:
            self.select_snapshot(len(self._analysis_snapshots) - 1)
        self.set_status("Analysis result received.")

    def render_enterprise_graph(self, view_state: Mapping[str, Any]) -> None:
        """Render the enterprise DAG for one immutable snapshot.

        TODO: Build a NetworkX DiGraph from the supplied Topology and the
        snapshot's active_transition_ids, assign the restrained semantic node
        and edge styles, draw directed arrows/labels, and register node picking.
        This method is presentation-only; it must not alter RunGraph or engine
        state.
        """
        raise NotImplementedError("Enterprise graph rendering is pending.")

    def render_dominator_tree(self, view_state: Mapping[str, Any]) -> None:
        """Render the snapshot's current immediate-dominator tree.

        TODO: Draw only reachable assets using snapshot.immediate_dominators;
        highlight the selected target chain and use muted chokepoint accents.
        Do not query or mutate the Link-Cut Tree from the GUI.
        """
        raise NotImplementedError("Dominator-tree rendering is pending.")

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
        self.render_enterprise_graph(state)
        self.render_dominator_tree(state)

    def clear_analysis_result(self) -> None:
        """Clear stale output when the user resets the current run."""
        self._enterprise_canvas.show_placeholder("Run an analysis to display the enterprise DAG.")
        self._dominator_canvas.show_placeholder("Run an analysis to display the dominator tree.")
        self._analysis_snapshots = ()
        self._inspector_text.configure(state="normal")
        self._inspector_text.delete("1.0", "end")
        self._inspector_text.insert("1.0", "No run selected.\n")
        self._inspector_text.configure(state="disabled")
        self.set_snapshot_count(1)

    def set_snapshot_count(self, count: int) -> None:
        """Set timeline bounds; index zero is always the baseline state."""
        self._snapshot_count = max(1, count)
        self._snapshot_index = 0
        self._timeline_slider.configure(
            from_=0,
            to=self._snapshot_count - 1,
            number_of_steps=(
                None if self._snapshot_count <= 1 else self._snapshot_count - 1
            ),
        )
        self._timeline_slider.set(0)
        self._timeline_label.configure(
            text=f"Snapshot 0 / {self._snapshot_count - 1} — Baseline"
        )

    def select_snapshot(self, index: int) -> None:
        """Select a historical snapshot without mutating algorithm state."""
        clamped = max(0, min(index, self._snapshot_count - 1))
        self._snapshot_index = clamped
        self._timeline_slider.set(clamped)
        label = "Baseline" if clamped == 0 else f"Mutation {clamped}"
        self._timeline_label.configure(
            text=f"Snapshot {clamped} / {self._snapshot_count - 1} — {label}"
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
