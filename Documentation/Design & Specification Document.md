# LatticeBAS — Design & Specification Document

**Project:** LatticeBAS  
**Document:** Master Design & Engineering Specification  
**Baseline:** v0.1.0  
**Status:** Implemented proof of concept; validation and machine-side evaluation completed  
**Implementation language:** CPython 3.14.5  
**Application type:** Local desktop simulation and graph-analysis application  
**Repository:** [github.com/Muhammad2775/LatticeBAS](https://github.com/Muhammad2775/LatticeBAS)

---

## Document Control

| Field | Value |
|---|---|
| Document owner | Project author |
| Project baseline | v0.1.0 |
| Last updated | 16 December 2026 |
| Primary implementation constraint | Python-only proof of concept |
| Normative language | **MUST** denotes a required invariant; **SHOULD** denotes a recommended engineering practice; **MAY** denotes an optional behaviour. |

### Revision history

| Revision | Date | Description |
|---|---|---|
| 0.1.0 | 16 December 2026 | Finalized specification aligned with the implemented and evaluated v0.1.0 repository. |

## 1. Purpose and document organization

This document is the authoritative engineering description of LatticeBAS v0.1.0. It combines the high-level design (HLD), low-level design (LLD), software design description (SDD), component architecture, algorithmic model, data contracts, interface behaviour, correctness invariants, validation methodology, observed evaluation evidence, and known limitations.

It describes the implementation that exists in the repository rather than an aspirational scaffold. Setup, environment creation, dependency installation, IDE configuration, launch commands, and troubleshooting are intentionally excluded. Those instructions are maintained separately in [Project Setup & Build Guide](Project%20Setup%20%26%20Build%20Guide.md).

The specification is scoped to the v0.1.0 implementation. Any future change to graph semantics, source/target model, supported mutation types, policy meaning, dominator-maintenance procedure, or serialized output contract should be reflected in the relevant specification and schema before being treated as part of a later baseline.

## 2. Executive overview

LatticeBAS is a deterministic, BAS-inspired enterprise access-transition analysis tool. It models a fictional enterprise as a directed acyclic graph (DAG), evaluates scenario inputs through a multi-branch symbolic decision tree, and applies a DAG-specialized decremental dominator-maintenance procedure as defensive policies disable modeled transitions.

For one selected initial foothold and one target, the application determines which assets are reachable and which vertices are present on every active source-to-target path. It then records how those properties change after each individual edge deletion. The GUI presents both the enterprise transition graph and the derived dominator tree, while the reporting pipeline exports structured run records and graph images.

Three structures and responsibilities must remain conceptually separate:

1. **Enterprise access-transition graph:** the directed DAG describing modeled assets/access states and permitted or exposed transitions.
2. **Dominator tree:** the derived rooted tree encoding immediate-dominator relationships relative to the selected source.
3. **Link-Cut Tree (LCT):** the dynamic-tree representation used by the dominator engine to support operations on the current dominator tree.

The LCT is not the enterprise graph, does not perform the enterprise graph's reachability traversal, and is not by itself a complete dynamic dominator algorithm. The dominator engine owns the algorithm that determines affected vertices and updates their immediate-dominator relationships.

LatticeBAS is a controlled graph-analysis proof of concept. It does not execute exploits, scan live networks, harvest credentials, deploy controls, interact with endpoints, integrate with cloud identity systems, or measure actual EDR/SIEM detection.

## 3. Problem definition

### 3.1 Problem statement

Enterprise environments contain access relationships between employee endpoints, vendors, SaaS integrations, application services, cloud roles, identity infrastructure, build systems, management planes, shared platforms, and sensitive data stores. A compromise of one asset may create further exposure when trust relationships or permissions permit transitions into other parts of the environment.

A list of assets and controls does not necessarily reveal which intermediate components are structurally unavoidable when moving from an assumed foothold to a selected target. Nor does a simple before/after reachability check show every important structural change: a target can remain reachable while its mandatory dependencies change.

LatticeBAS addresses this bounded problem using a synthetic access-transition model. Given a source, target, scenario context, and defensive posture, it answers:

- Which assets are reachable from the selected source?
- Which vertices dominate the selected target?
- Which intermediate assets are mandatory on every modeled source-to-target path?
- How do reachability and immediate-dominator relationships change as defensive restrictions disable individual transitions?
- Which mutation caused a change, and what did the graph and dominator state look like immediately afterwards?

### 3.2 Primary analytical question

> Given an initial foothold in a modeled enterprise access graph, which assets remain reachable, which intermediate assets are unavoidable on every active path to a selected target, and how do those properties change as defensive controls disable individual transitions?

### 3.3 Objectives

1. Classify scenario characteristics with a deterministic, multi-branch symbolic decision tree.
2. Produce a transparent defensive policy identifying transition classes to restrict.
3. Load and validate a user-selected JSON topology.
4. Determine source-rooted reachability in the active graph.
5. Construct and maintain the immediate-dominator tree for the reachable DAG.
6. Use a Link-Cut Tree as the dynamic-tree representation for dominator-tree operations.
7. Record the impact of each deletion, including reachability changes, disconnected assets, and changed immediate dominators.
8. Present graph and dominator states through an interactive desktop interface.
9. Export reproducible CSV/JSON run evidence and graph images.
10. Verify component and end-to-end behaviour using deterministic tests and an independent dominator oracle.

### 3.4 Positioning and claims boundary

A commercial Breach and Attack Simulation platform may execute controlled attack techniques in connected environments and evaluate actual security-control responses. LatticeBAS does not perform those activities. The term *BAS-inspired* describes the problem framing and scenario-driven simulation, not feature equivalence with a commercial BAS platform.

The application MUST NOT claim that it prevents a breach, proves exploitability, predicts attacker intent, establishes real-world attack probability, or confirms that a defensive control will detect or stop an actual adversary. Its conclusions are conditional on the supplied synthetic graph and policy assumptions.

## 4. Incident inspirations and modeling relevance

The bundled scenarios are motivated by public reporting and research concerning third-party trust, payment-service exposure, tenant isolation, software supply-chain compromise, and legacy remote access. The incidents motivate classes of relationships to represent; they are not exact reconstructions of victim networks.

| Reference case | Modeling relevance | Important qualification |
|---|---|---|
| Visa, Mastercard, and JPMorgan third-party disclosures (November 2026) | Vendor-hosted data, third-party trust, cross-account access, integration roles, shared-provider exposure | Public reporting did not establish that every disclosure had the same vendor or intrusion chain. Extortion-posted data was not independently verified, and the payment networks said payment-card data was not affected. |
| Qubole cross-account access abuse (October 2026; disclosed November 2026) | Third-party cloud identity, customer-created IAM integration roles, cross-account trust | This is a separately documented Qubole-related event; it should not be conflated with every November payment-company disclosure. |
| AI-assisted payment-card data theft reporting (December 2026) | Exposed payment services, credential/data-store reachability, automated reconnaissance pressure | AI is an incident inspiration only. LatticeBAS itself does not use AI or reproduce automated exploitation. |
| Cloudflare Containers cross-tenant disclosure (September 2026) | Tenant isolation, shared-host/storage boundaries, cross-tenant exposure | Cloudflare described a residual disk-block exposure vulnerability, said it was remediated, and reported no evidence of customer data compromise. This is not a conventional network lateral-movement case. |
| SolarWinds Orion compromise (2020) | Build/distribution trust, management infrastructure, privileged identity relationships | The synthetic topology does not reproduce SolarWinds' actual network or compromise sequence. |
| Colonial Pipeline legacy VPN access (2021) | Legacy remote access, stale identity, IT/OT segmentation | CISA/FBI reported impact to IT and no indication of lateral movement to OT; certain OT systems were proactively disconnected. LatticeBAS must not imply OT compromise. |

The scenario catalogue contains four broad families, with separate SolarWinds-inspired and Colonial-inspired presets within privileged infrastructure/remote access. The exact scenario identifiers and configuration values are defined by `Data/Scenarios.json`; that data file, rather than this prose, is authoritative for executable preset values.

## 5. Scope and constraints

### 5.1 Included in v0.1.0

- Local desktop application with a resizable dark GUI.
- Default window size of 1600×900, with standard resizing and maximize/restore behaviour.
- User-selected JSON topology loading.
- Bundled enterprise topology and scenario catalogue.
- One selected source and one selected target per analysis run.
- Directed acyclic access-transition graphs.
- Identifier/reference validation, cycle rejection, and topological ordering.
- Deterministic multi-branch policy evaluation.
- Initial dominator construction for a reachable DAG.
- Rooted Link-Cut Tree implementation and integration.
- Sequential edge deletions only during a run.
- Reachability and dominator snapshots after each mutation.
- Target dominator-chain and mandatory-asset inspection.
- Illustrative BFS witness path when the target remains reachable.
- Enterprise Graph and Dominator Tree visualizations.
- Mutation timeline, selected-asset inspector, run/reset and guided-demo interactions.
- CSV/JSON report export and graph PNG output.
- Consolidated validation suite with deterministic and randomized checks.

### 5.2 Explicitly excluded

- Live network discovery, port scanning, packet capture, or automatic asset inventory.
- Exploit execution, payload delivery, malware, credential harvesting, or credential manipulation.
- Firewall, EDR, SIEM, endpoint, cloud IAM, or identity-provider integrations.
- Actual detection-efficacy measurement or remediation deployment.
- Arbitrary cyclic directed graphs.
- Edge insertions during a run.
- Node insertion or deletion during a run.
- Multiple simultaneous initial footholds.
- Weighted shortest-path optimization, A*, or route-risk scoring.
- ML, SLM, LLM, model training, or inference.
- Use of the Link-Cut Tree as the enterprise graph representation.

### 5.3 Constraints

- The graph is a directed acyclic abstraction of access/exposure transitions, not a packet-level network topology.
- Each run starts from an immutable baseline topology and uses run-local active-edge state.
- A run applies deletions only; the original topological ordering remains valid after edge removals.
- One source and one target are selected for each run.
- Policy outcomes are deterministic for the same scenario inputs and topology.
- The production algorithms are implemented in project modules; NetworkX is used for visualization/layout assistance, not as the authority for reachability or dominator results.

## 6. Domain model and graph semantics

### 6.1 Enterprise access-transition DAG

The modeled enterprise is a directed graph:

\[
G=(V,E)
\]

where:

- `V` is the set of modeled assets or abstract access states;
- `E` is the set of directed transitions between those vertices.

The v0.1.0 graph is constrained to be a DAG. A directed edge `u → v` means that the model permits or exposes a specified transition from state/asset `u` to state/asset `v` under the assumptions encoded by that edge. It does not necessarily mean that a physical network connection exists, that exploitation is possible, or that an attacker can traverse it without additional conditions.

Edges carry transition-class metadata. The policy engine operates on those classes, allowing a defensive policy to identify which classes should be disabled. The graph model validates that referenced assets and transition endpoints exist and rejects cycles.

### 6.2 Source and target

Each run selects:

- `s`: one initial foothold/source asset;
- `t`: one target asset.

Reachability and dominator relationships are defined relative to `s`. The target is an analytical focus, not a special graph vertex type. If source and target are the same asset, the target is trivially reachable and its dominator chain consists only of the source. This is valid graph behaviour and may occur in custom configurations.

A scenario preset provides a coherent entry category and default source/target context. If a user manually changes the source while retaining a scenario preset, the resulting run is a custom source/policy combination. The selected source does not silently rewrite the scenario's entry category; reports and UI should make custom combinations distinguishable from untouched presets.

### 6.3 Reachability

A vertex `v` is reachable from source `s` if at least one active directed path exists from `s` to `v`:

\[
Reachable(s,v) \iff \exists P_{s\rightarrow v}
\]

The source is reachable from itself. Vertices outside the source-reachable set are excluded from the current dominator tree.

### 6.4 Dominators

A vertex `d` dominates `v` relative to source `s` if every active directed path from `s` to `v` contains `d`:

\[
d\ dom_s\ v \iff \forall P_{s\rightarrow v},\ d\in P
\]

The source dominates every reachable vertex. Every reachable vertex dominates itself. The strict dominators of a reachable non-source vertex form an ancestor chain, and the closest strict dominator is its immediate dominator.

The immediate-dominator relation defines a rooted dominator tree. The target's dominator chain therefore identifies the vertices that every active source-to-target path must traverse. A vertex can dominate the target without being the only possible predecessor at every intermediate stage; the property is defined over all complete source-to-target paths.

### 6.5 Defensive mutation semantics

A mutation disables one currently active directed transition `e`:

\[
G_{i+1}=(V,E_i\setminus\{e_i\})
\]

No transition or vertex is inserted during a run. Every run begins with a fresh run-local copy/view of the immutable baseline topology. Deleting an edge whose source is already unreachable may have no additional effect on source-rooted reachability or dominators, but the edge deletion is still an auditable graph mutation. A request for an already-disabled edge is a no-op and must be represented distinctly.

The mutation status describes the dominator-analysis update outcome; it must not be confused with whether the graph edge was actually removed. Report fields that count actual removed transitions must derive from the deletion record's prior enabled state, not solely from whether the dominator engine performed an affected-region update.

## 7. Policy model — symbolic decision tree

### 7.1 Inputs

The decision tree evaluates three scenario dimensions:

1. **Initial-access category:** for example, third-party/vendor, exposed application, employee endpoint, or build infrastructure.
2. **Defensive posture:** Weak, Standard, or Hardened.
3. **Target criticality:** Business, High, or Critical.

The supported values and branches are defined in `PolicyTree.py` and the bundled scenario catalogue.

### 7.2 Output

The decision tree returns a deterministic `ControlPolicy` containing:

- a policy identifier;
- blocked/restricted transition classes;
- any restricted asset-class information represented by the implementation;
- a human-readable explanation/decision trace.

The policy does not select an attacker route or calculate attack cost, stealth, probability, or risk-weighted path length. The retired A* attacker-cost/stealth design is not part of v0.1.0.

### 7.3 Policy application

The application maps the policy's blocked transition classes to matching active edges in the loaded topology. Matching transitions are disabled individually in a deterministic sequence. A policy class with no corresponding topology transition is a mapping/configuration concern and must be visible through validation or run diagnostics rather than silently represented as a successful restriction.

A policy is a synthetic control scenario. It is not a claim that a real organization has deployed that exact control or that disabling the modeled class is operationally sufficient in a live environment.

### 7.4 Why symbolic AI

The project uses classical symbolic AI because the decision task is explicit classification and rule evaluation. A deterministic decision tree provides inspectable branches, repeatable outcomes, and a human-readable explanation trace. Training data or probabilistic inference would not improve the transparency or correctness of this narrowly defined policy-selection problem. No ML/SLM/LLM is included.

## 8. Algorithmic design

### 8.1 Initial dominator construction for a DAG

The graph model provides a topological order. The initial dominator engine processes source-reachable vertices in that order.

For a reachable non-source vertex `v`, let `Pred(v)` be its active, source-reachable predecessors. Its immediate dominator can be obtained by taking the lowest common ancestor in the already constructed dominator tree of all such predecessors:

\[
idom(v)=LCA_D(Pred(v))
\]

The source is the root. A vertex with one reachable predecessor has that predecessor as its immediate dominator. For multiple reachable predecessors, their common dominator ancestors determine the immediate dominator.

The formula depends on the DAG processing order: all reachable predecessors of `v` must have been processed before `v`.

### 8.2 Link-Cut Tree role

The Link-Cut Tree implements dynamic-forest operations over the current dominator tree. Its relevant operations include link/cut and LCA-related/root/connectivity operations required by the dominator engine.

The LCT provides an efficient representation for dynamic-tree operations, but it does not decide which vertices are affected by an enterprise-edge deletion. That logic belongs to `DominatorEngine.py`.

The LCT's operation-level amortized bounds must not be presented as the complexity bound of the complete dynamic dominator algorithm. The total update cost also depends on affected-region discovery, predecessor processing, and the number of dominator-tree changes.

### 8.3 Decremental update procedure

The v0.1.0 engine is specialized to DAG edge deletions. For a deletion, the procedure identifies the forward-descendant candidate region of the deleted edge's destination, removes the prior dominator-tree relationships within the affected region, recomputes source reachability for that region against the active graph, and processes affected vertices in the preserved topological order. Reachable vertices are reattached using the LCA of their currently reachable active predecessors. The engine records the resulting snapshot and update metrics.

The high-level sequence is:

1. Receive an edge-deletion record from the run-local graph.
2. Determine whether the edge was active and record the deletion outcome.
3. Identify candidate vertices whose dominator state may be affected.
4. Detach the previous dominator relationships for the affected region.
5. Re-establish source reachability through active predecessors.
6. Process affected reachable vertices in topological order.
7. Recompute their immediate dominators using LCA over reachable active predecessors.
8. Update the Link-Cut Tree representation and structural metrics.
9. Emit an immutable snapshot for the post-deletion state.

This procedure is designed for the stated DAG/deletion-only model. It is not a general dynamic dominator implementation for arbitrary cyclic directed graphs or edge insertions.

The design is informed by dynamic-dominator and dynamic-tree literature, including Ramalingam and Reps' work on maintaining dominators in reducible flowgraphs and Sleator–Tarjan dynamic trees. The project-specific DAG specialization and its implementation should be described as such; it must not be represented as a verbatim implementation of a published algorithm unless a line-by-line algorithmic correspondence has been established.

### 8.4 Independent fixed-point oracle

The validation suite uses a reference dominator computation that does not use the production Link-Cut Tree or decremental update implementation.

For source `s`:

\[
Dom(s)=\{s\}
\]

For every other reachable vertex `v`:

\[
Dom(v)=\{v\}\cup\bigcap_{p\in Pred(v)}Dom(p)
\]

The sets are iterated to a fixed point. Immediate dominators are derived from the resulting strict dominator sets. The oracle is intentionally straightforward and is used for correctness comparison rather than production updates.

### 8.5 Witness path

When the target remains reachable, the application can generate one illustrative path using BFS. Since the graph is unweighted for this purpose, BFS returns a minimum-hop path. The path is included to help interpret the graph; it is not used to determine dominators and does not represent an optimal, lowest-risk, or most likely attacker route.

## 9. Architecture and module responsibilities

### 9.1 Architectural principles

1. `LatticeBAS.py` is the sole application entry point and composition root.
2. The seven-module design is intentionally cohesive; avoid unnecessary module proliferation.
3. The custom graph, LCT, and dominator algorithms are owned by project code.
4. The GUI presents application state and captures user input; it does not reimplement graph or dominator logic.
5. Validation is consolidated in `Validation.py`.
6. Runs are deterministic for identical topology, scenario, source, target, policy inputs, and mutation ordering.
7. Unsupported graph/update operations are rejected explicitly.
8. Each mutation snapshot is immutable and represents one well-defined active-edge state.

### 9.2 Component architecture

```mermaid
flowchart TD
    USER[User] --> GUI[GUI.py<br/>CustomTkinter interface]
    GUI --> APP[LatticeBAS.py<br/>Application controller]
    APP --> GM[GraphModel.py<br/>Topology and run graph]
    APP --> PT[PolicyTree.py<br/>Symbolic policy]
    APP --> DE[DominatorEngine.py<br/>Dominator maintenance]
    DE --> LCT[LinkCutTree.py<br/>Dynamic dominator tree]
    APP --> OUT[CSV / JSON run reports]
    GUI --> VIS[NetworkX + Matplotlib<br/>Graph rendering]
    GUI --> PNG[Graph PNG exports]
    VAL[Validation.py] -. tests .-> GM
    VAL -. tests .-> PT
    VAL -. tests .-> DE
    VAL -. tests .-> LCT
    VAL -. integration tests .-> APP
```

### 9.3 Source module contracts

| Module | Owns | Must not own |
|---|---|---|
| `LatticeBAS.py` | Entry point, controller, dependency wiring, run orchestration, mutation lifecycle, report assembly, CSV/JSON export, guided-demo launch | Low-level LCT splay mechanics or widget layout |
| `GUI.py` | CustomTkinter window, controls, graph views, interaction, timeline, inspector, graph PNG rendering/export | Policy rules, graph schema authority, dominator algorithms |
| `GraphModel.py` | Asset/transition records, JSON loading, ID/reference validation, adjacency/predecessor indexes, cycle detection, topological order, run-local active-edge state | UI widgets, policy rules, dominator tree |
| `PolicyTree.py` | Multi-branch decision tree, policy output, deterministic explanation trace | Graph mutation and application orchestration |
| `LinkCutTree.py` | Dynamic forest representation and operations used by the dominator tree | Enterprise graph storage, scenario logic, report generation |
| `DominatorEngine.py` | Initial dominator construction, reachability state, decremental deletion procedure, LCT integration, snapshots and metrics | GUI rendering, JSON topology parsing, policy selection |
| `Validation.py` | Unit/integration tests, independent oracle, randomized differential checks, report-contract checks | Production application workflow |

There is no separate `Simulator.py`, `Reporting.py`, `Visualization.py`, `DAGValidator.py`, or generic `Models.py`. The guided demo is an interface action that invokes the same application pipeline as a normal analysis. Production reporting is orchestrated by `LatticeBAS.py`; graph rendering/export is handled by `GUI.py`.

## 10. End-to-end application control flow

### 10.1 Initialization

1. The user launches `LatticeBAS.py`.
2. The application controller initializes the required application services and GUI.
3. The GUI loads or selects the topology and scenario catalogue.
4. `GraphModel.py` validates the JSON structure, identifiers, edge endpoints, references, and DAG property.
5. The graph model prepares adjacency/predecessor indexes and a deterministic topological order.

### 10.2 Configuration and policy preview

1. The user selects a scenario preset or custom configuration.
2. The source and target are resolved against known assets.
3. Entry category, defensive posture, and target criticality are passed to `PolicyTree.py`.
4. The decision tree returns the policy identifier, blocked transition classes, and explanation trace.
5. The GUI displays the selected configuration and policy preview.

### 10.3 Baseline analysis

1. The controller creates a fresh run-local graph from the immutable topology.
2. `DominatorEngine.py` builds the initial source-rooted dominator tree in topological order.
3. `LinkCutTree.py` is initialized to represent the derived dominator tree.
4. The baseline snapshot is recorded.
5. The GUI renders the Enterprise Graph and Dominator Tree and populates the inspector.

### 10.4 Sequential defensive mutations

For each policy-matched transition:

1. The controller requests a deletion from the run-local graph.
2. The graph records whether the edge was active before the request.
3. The dominator engine processes the deletion outcome.
4. The engine updates affected reachability and immediate-dominator relationships.
5. A new immutable snapshot and mutation metrics are recorded.
6. The GUI's timeline advances to the new state and both graph views/inspector use that snapshot.

A deletion may remove an edge while having no additional source-rooted analytical effect, for example when the edge's source is already unreachable. The graph mutation and the dominator-update status are distinct facts and are reported separately.

### 10.5 Inspection, reset, and export

The user can navigate the mutation timeline in either direction. The graph views and right-hand inspector must describe the selected snapshot, not silently mix historical and final-run state. Selecting an asset displays its reachability and dominator information in the active snapshot. Reset clears the current run presentation and restores a valid no-run timeline state; it must not produce invalid numeric ranges or division-by-zero dialogs. Loading a different topology clears stale run results so the UI cannot present a previous topology's snapshots as if they belonged to the new graph.

At completion, the controller assembles run summary, mutation, dominator, and JSON detail records. The GUI exports graph images. The run artifacts are saved under `Reports/`.

## 11. GUI specification

### 11.1 Window and layout

- Default window size: **1600 × 900**.
- Standard window resizing is enabled.
- The native Windows maximize/restore control is supported.
- The interface uses a dark graphite/charcoal foundation with slate panels and restrained muted accents.
- Neon colours, gradients, glow effects, and animated backgrounds are excluded.
- The central graph workspace should receive the available width as the window expands.

### 11.2 Main regions

| Region | Responsibility |
|---|---|
| Header/title region | Application identity, current topology/run context, and window-level status |
| Left control panel | Topology selection, scenario/source/target, posture/criticality, policy preview, run/demo/reset/validation controls |
| Central workspace | Enterprise Graph and Dominator Tree views; primary graph interaction surface |
| Right inspector | Selected asset, reachability, immediate dominator, target dominator chain, mutation/run details |
| Bottom timeline | Baseline and sequential mutation snapshots with navigation |

The left control area may scroll vertically when the available height is constrained. The central graph canvas should not be forced to remain small merely to preserve oversized fixed side panels.

### 11.3 Graph interaction and semantics

- Mouse dragging pans the graph.
- Scroll-wheel zoom changes graph scale around the pointer where supported by the canvas implementation.
- Clicking a node selects it for inspection.
- The Enterprise Graph and Dominator Tree are distinct visualizations of related but different structures.
- The graph and inspector must always correspond to the selected mutation snapshot.

The visual encoding distinguishes the source, selected target, ordinary assets, mandatory dominators/chokepoints, unreachable assets, disabled transitions, and illustrative witness path. Colours are muted and semantic; the visual style is subordinate to readability and must not imply unsupported risk scores.

### 11.4 Reset and topology replacement

Reset returns the interface to a valid no-run state. Timeline controls must be disabled or configured with a valid range when there are no snapshots. The interface must not calculate a slider fraction from a zero-width range. Loading a new topology invalidates the prior run's graph/snapshot references and clears the stale inspector state.

## 12. Data contracts and report outputs

### 12.1 Input data

The bundled inputs are:

- `Data/EnterpriseDAG.json` — synthetic enterprise assets and access transitions;
- `Data/Scenarios.json` — scenario presets and their source/target/policy context;
- `Data/Schemas/` — JSON schemas for validating the input contracts.

The graph loader validates structure, identifiers, references, transition endpoints, and acyclicity. The exact field names, required/optional fields, enumerations, and constraints are defined by the checked-in JSON schemas and data-contract documentation. The schemas are authoritative when prose and serialized examples differ.

### 12.2 Run outputs

The application writes output beneath:

| Directory | Output |
|---|---|
| `Reports/Graphs/` | Enterprise Graph and Dominator Tree PNG images |
| `Reports/Runs/` | Run summary CSV, mutation CSV, dominator CSV, and structured JSON details |
| `Reports/Validation/` | Optional validation summaries/artifacts |

### 12.3 Output grains

The reports represent different grains:

- **Run summary:** one record per analysis run, including scenario/configuration, source/target, policy, aggregate mutation outcomes, and final result.
- **Mutation report:** one record per requested transition deletion, including deletion state, update status, before/after metrics, affected assets, and mutation timing/counters where available.
- **Dominator report:** records the reachable-asset/dominator information associated with snapshots according to the frozen CSV contract.
- **JSON run details:** canonical structured record containing run metadata, policy details, mutation history, snapshots/analysis information, and diagnostics as defined by `Documentation/Schemas/RunDetails.schema.json`.
- **Graph images:** visual artifacts for the relevant graph states.

The exact column order, encoding, null/Boolean/timestamp conventions, row grain, and formula-safe text handling are frozen in `Documentation/CSV-EXPORT-FORMAT.md`. The JSON record structure is frozen by the relevant checked-in schemas and described in `Documentation/JSON-SCHEMA.md`.

### 12.4 Deletion-count semantics

Two facts must remain distinct:

1. **Graph deletion:** whether the requested transition was active and was actually removed from the run-local graph.
2. **Dominator update status:** whether the deletion caused the dominator engine to process an affected region or had no additional source-rooted analytical effect.

A summary count named `applied_deletion_count` counts actual transitions removed, using the deletion record's prior enabled state. It must not count only mutation results whose analysis status is `applied`. This prevents deletions from being undercounted when an edge is removed but its source is already unreachable.

Historical reports generated before this correction remain valid historical artifacts, but their summary counter semantics differ. They must be identified as pre-correction if compared or aggregated with reports generated by the corrected implementation; do not silently rewrite historical evidence.

## 13. Correctness invariants

The following invariants define acceptable v0.1.0 behaviour.

### 13.1 Graph invariants

- Every asset identifier is unique.
- Every transition identifier is unique.
- Every transition endpoint references an existing asset.
- The accepted graph is acyclic.
- The topological ordering contains every graph vertex exactly once and respects every directed edge.
- A run's active-edge state is isolated from the immutable baseline and other runs.
- A deletion removes only the requested active transition.
- No edge insertion or node mutation occurs during a run.

### 13.2 Reachability and dominator invariants

- The source is reachable from itself.
- Every reported reachable non-source vertex has at least one active predecessor chain from the source.
- Every reported dominator lies on every active source-to-vertex path.
- The immediate dominator is the closest strict dominator.
- The dominator tree contains exactly the source-reachable vertices, with the source as root.
- Every non-source reachable vertex has exactly one immediate dominator.
- Every snapshot corresponds to its recorded active-transition set.
- The target dominator chain agrees with the immediate-dominator mapping in that snapshot.

### 13.3 Policy and reporting invariants

- Identical policy inputs produce identical policy identifiers, blocked classes, and explanation traces.
- A policy restriction only disables matching active transition classes.
- Policy classes absent from the graph are visible as unmatched/mapping diagnostics.
- Each mutation event has an explicit deletion outcome and analysis outcome.
- Report counts distinguish actual edge removals from dominator updates with analytical effect.
- CSV/JSON outputs conform to their frozen schemas and agree on corresponding values.

### 13.4 GUI state invariants

- Both graph views and the inspector represent the same selected snapshot.
- Reset produces a valid empty/no-run state.
- Replacing the topology invalidates stale analysis state.
- A target becoming unreachable is a valid analysis result, not an exception condition.

## 14. Validation strategy and acceptance evidence

### 14.1 Test organization

`Validation.py` is the single consolidated test harness. The completed v0.1.0 suite contains **47 tests** and covers:

- JSON topology/schema and graph invariants;
- scenario-catalog references;
- policy-tree branches and output semantics;
- Link-Cut Tree link, cut, connectivity, root, and LCA behaviour;
- initial DAG dominator construction;
- decremental edge-deletion updates;
- reachability, immediate-dominator, and target-chain consistency;
- CSV/JSON output contracts;
- end-to-end application/scenario behaviour;
- deterministic and randomized differential comparisons against the independent fixed-point oracle.

### 14.2 Differential correctness testing

The production engine and the oracle use different implementation paths. The oracle computes dominator sets from the fixed-point definition without relying on the production LCT or dynamic update procedure. Tests compare reachability and dominator relationships after deletion sequences, not only at the initial and final states.

The completed suite's randomized checks use seeded DAG instances so failures can be reproduced. The test suite is evidence for the implemented test cases and generated workloads; it is not a mathematical proof for all possible finite DAGs.

### 14.3 Independent report audit

The supplied run archive was independently evaluated in addition to the repository test suite. The reviewed evidence set contained:

- 32 run-detail JSON files;
- 386 recorded snapshots;
- 354 mutation events;
- 32 sets of summary, mutation, and dominator CSV exports;
- 128 graph PNG artifacts.

The independent review reconstructed active graphs from recorded transition states and compared source reachability, complete dominator sets, immediate dominators, tree depths, and target chains against a fixed-point oracle. It found no reachability or dominator discrepancies in the 386 reviewed snapshots. Mutation history, JSON schema conformance, CSV/JSON correspondence, and PNG integrity were also checked.

These figures describe the archived run set reviewed for v0.1.0. They are not a guarantee for every possible user topology, graph size, or update sequence.

### 14.4 Scenario/policy consistency

The bundled scenario configurations were replayed against the bundled topology. The review found that the selected policy classes mapped to transitions in the synthetic graph and that the five default presets began with reachable targets and ended with their targets unreachable after the selected restrictions were applied.

This establishes internal consistency between the bundled scenario definitions, policy rules, and synthetic topology. It does not establish that the same controls would produce the same outcome in a real enterprise. Edge semantics and scenario mappings remain explicit modeling assumptions.

### 14.5 Performance evaluation

The diagnostic benchmark compares incremental update time with full fixed-point dominator recomputation on a deterministic chain-plus-bypass DAG workload. In the reviewed environment, the recorded median measurements were:

| Vertices | Initial build | Incremental update | Full fixed-point oracle |
|---:|---:|---:|---:|
| 100 | 6.67 ms | 2.16 ms | 4.57 ms |
| 250 | 13.45 ms | 7.14 ms | 12.64 ms |
| 500 | 34.48 ms | 24.57 ms | 62.27 ms |
| 1,000 | 164.81 ms | 109.77 ms | 263.27 ms |

For this benchmark workload, incremental updates took approximately 40–57% of the full-oracle time. This is evidence of an improvement for the tested graph family and deletion pattern. It is not a universal performance guarantee or proof of an asymptotic bound for all DAGs. The benchmark does not constitute a comprehensive study of graph density, adversarial topology, peak memory, or tail latency.

### 14.6 Acceptance summary

| Acceptance area | v0.1.0 evidence |
|---|---|
| Component/end-to-end validation | 47/47 tests passed in the reviewed environment |
| Independent snapshot comparison | 386/386 snapshots matched the fixed-point reference for reachability and dominator state |
| Mutation bookkeeping | 354 mutation events audited without active-edge history discrepancies |
| Report contracts | JSON schema and CSV/JSON consistency checks passed for the reviewed archive |
| Graph artifacts | 128/128 PNG files passed integrity checks |
| Bundled scenario mapping | All five default presets mapped to matching topology transition classes in the reviewed replay |
| Performance | Incremental update faster than full oracle on the tested chain-plus-bypass workload |
| GUI | Manual Windows testing performed by the project author after the responsive-layout correction |

## 15. Known limitations and interpretation

1. **DAG-only model:** Real enterprise access relationships can contain cycles. v0.1.0 rejects cyclic input rather than approximating it.
2. **Deletion-only updates:** A run cannot insert edges or mutate nodes. A new run starts from the baseline topology.
3. **Single source and target:** Multi-source analysis and simultaneous target sets are not supported.
4. **Abstract edge semantics:** An edge means a modeled permitted or exposed transition, not proof of a real network route or exploit chain.
5. **Synthetic policy validity:** Policy-to-edge consistency can be tested within the model, but realism depends on the assumptions used to define assets, transition classes, and defensive actions.
6. **Dominator scope:** Dominators identify mandatory vertices. They do not enumerate all paths, rank alternative routes, or calculate attack probability.
7. **Witness-path scope:** BFS produces one minimum-hop witness path in the unweighted graph. It is illustrative only.
8. **Performance evidence:** The current benchmark covers a limited synthetic graph family and must not be generalized into a universal scalability claim.
9. **No live integrations:** The tool does not connect to real network, cloud, identity, endpoint, EDR, or SIEM systems.
10. **No exploit or control execution:** Defensive actions are represented as simulated edge deletions; no actual infrastructure setting is changed.
11. **No ML:** The decision tree is symbolic and deterministic.

## 16. Future extension boundaries

Potential future research directions include cyclic-graph support, edge insertions, multi-source/multi-target analysis, richer transition metadata, policy-class reuse across multiple edges, broader graph-density benchmark families, memory/tail-latency measurement, and external validation of synthetic access assumptions with security practitioners or documented architecture patterns.

These are not v0.1.0 commitments. Each extension would require new correctness invariants, tests, schema changes where applicable, and an explicit algorithmic design review. In particular, cyclic graphs and insertion support must not be added by relaxing the current DAG checks without a proven dominator-maintenance procedure for the expanded model.

## 17. References

### Dynamic graph and dominator foundations

1. G. Ramalingam and T. Reps, “An Incremental Algorithm for Maintaining the Dominator Tree of a Reducible Flowgraph,” *POPL*, 1994. [DOI](https://doi.org/10.1145/174675.177905) · [Microsoft Research](https://www.microsoft.com/en-us/research/publication/incremental-algorithm-maintaining-dominator-tree-reducible-flowgraph/).
2. D. D. Sleator and R. E. Tarjan, “A Data Structure for Dynamic Trees,” *Journal of Computer and System Sciences*, 26(3), 1983. [DOI](https://doi.org/10.1016/0022-0000(83)90006-5).
3. L. Georgiadis et al., “Dynamic Dominators and Low-High Orders in DAGs,” *ESA*, 2019. [DOI](https://doi.org/10.4230/LIPIcs.ESA.2019.50).

### Incident and threat references

4. Malwarebytes, “Hackers leak data linked to Visa, Mastercard, and JPMorgan customers,” 20 Nov. 2026. [Link](https://www.malwarebytes.com/blog/data-breaches/2026/11/hackers-leak-data-linked-to-visa-mastercard-and-jpmorgan-customers).
5. SecurityScorecard, “What the JPMorgan Chase, Visa, and Mastercard Vendor Breach Teaches Us About Third-Party Risk,” 24 Nov. 2026. [Link](https://securityscorecard.com/blog/what-the-jpmorgan-chase-visa-and-mastercard-vendor-breach-teaches-us-about-third-party-risk/).
6. Wiz, “Trusted by Default: Qubole Cross-Account Access Abused in the Wild,” 9 Nov. 2026. [Link](https://www.wiz.io/blog/qubole-cross-account-access-abused-in-the-wild).
7. Reuters, “JPMorgan, Visa, Mastercard say third-party vendors targeted in cyberattack,” 19 Nov. 2026. [Link](https://www.reuters.com/legal/government/jpmorgan-says-third-party-vendors-targeted-cyberattack-2026-11-19/).
8. TechRadar Pro, AI-enabled payment-card theft reporting, 3 Dec. 2026. [Link](https://www.techradar.com/pro/security/thousands-of-visa-and-mastercard-payment-cards-and-cvvs-stolen-after-hackers-launch-inexpensive-ai-enabled-cyberattacks).
9. Cloudflare, *2026 Cloudflare Threat Report*. [PDF](https://cf-assets.www.cloudflare.com/slt3lc6tev37/sWDBUMNVtEJB9ZFLt1dUU/8d69e92de2edfb3bf59e7d21d57e7e1a/Cloudflare-2026-threat-report.pdf).
10. Cloudflare, “How Cloudflare addressed a cross-tenant data exposure vulnerability in Containers,” 24 Sep. 2026. [Link](https://blog.cloudflare.com/containers-cross-tenant-vulnerability/).
11. Cloudflare, “Vulnerability transparency: strengthening security through responsible disclosure,” 16 May 2025. [Link](https://blog.cloudflare.com/vulnerability-transparency-strengthening-security-through-responsible/).
12. CISA, Alert AA20-352A on the SolarWinds Orion supply-chain compromise, 17 Dec. 2020. [Link](https://www.cisa.gov/news-events/cybersecurity-advisories/aa20-352a).
13. FireEye/Mandiant, “Highly Evasive Attacker Leverages SolarWinds Supply Chain to Compromise Multiple Global Victims With SUNBURST Backdoor,” 13 Dec. 2020. [Link](https://cloud.google.com/blog/topics/threat-intelligence/evasive-attacker-leverages-solarwinds-supply-chain-compromises-with-sunburst-backdoor).
14. CISA/FBI, Alert AA21-131A on DarkSide ransomware and the Colonial Pipeline incident, 11 May 2021. [Link](https://www.cisa.gov/news-events/cybersecurity-advisories/aa21-131a).
15. U.S. Senate Committee on Homeland Security and Governmental Affairs, Colonial Pipeline hearing, 8 Jun. 2021. [Link](https://www.govinfo.gov/content/pkg/CHRG-117shrg46569/html/CHRG-117shrg46569.htm).

## 18. Related repository documentation

- [README](../README.md) — repository overview and feature summary.
- [Project Setup & Build Guide](Project%20Setup%20%26%20Build%20Guide.md) — environment preparation, dependencies, IDE setup, execution, validation, and troubleshooting.
- [CSV Export Format](CSV-EXPORT-FORMAT.md) — frozen CSV contracts.
- [JSON Schema Documentation](JSON-SCHEMA.md) — input/output JSON contracts.

---

**End of LatticeBAS v0.1.0 Design & Specification Document.**
