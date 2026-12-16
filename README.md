# LatticeBAS

**Automated Breach-and-Attack Simulator with Dynamic Dominator-Based Lateral Path & Defensive-Chokepoint Analysis**

LatticeBAS is a deterministic, BAS-inspired cybersecurity simulation and analysis application. It models a synthetic enterprise as a directed acyclic access-transition graph (DAG), evaluates scenario inputs through a multi-branch symbolic decision tree, and incrementally maintains source-rooted dominator relationships as defensive policies disable modeled transitions.

The project focuses on a specific question:

> From a selected initial foothold, which enterprise assets are reachable, which assets are unavoidable on every modeled path to a target, and how do those properties change as defensive restrictions remove access transitions?

LatticeBAS is a local desktop proof of concept. It does not execute exploits, scan real networks, collect credentials, interact with endpoints, or measure live security-product detection.

## What it demonstrates

- **Synthetic enterprise access modeling:** load and validate a user-selected JSON topology, including asset references, transition endpoints, and the DAG constraint.
- **Symbolic defensive policy generation:** classify the entry category, defensive posture, and target criticality with an explainable multi-branch decision tree.
- **Reachability analysis:** determine which assets remain reachable from one selected source.
- **Dynamic dominator analysis:** identify mandatory intermediate assets and maintain immediate-dominator relationships as transitions are deleted.
- **Link-Cut Tree integration:** represent and maintain the derived dominator tree; the LCT is not the enterprise graph and does not independently implement the dominator algorithm.
- **Mutation-level inspection:** examine baseline and intermediate graph states, changed dominators, disconnected assets, and target reachability.
- **Visual analysis:** inspect the Enterprise Graph and Dominator Tree in a resizable desktop GUI with graph navigation and a mutation timeline.
- **Auditable outputs:** export graph images and structured CSV/JSON run records.

## How the analysis works

1. Load a JSON enterprise topology and validate its structure and acyclicity.
2. Select a scenario, initial foothold, target, defensive posture, and target criticality.
3. Evaluate the symbolic decision tree and obtain a deterministic `ControlPolicy` with blocked transition classes and an explanation trace.
4. Create a run-local graph state from the immutable baseline topology.
5. Build the initial source-rooted dominator tree and initialize its Link-Cut Tree representation.
6. Disable matching active transitions one at a time. After each deletion, update reachability and affected dominator relationships.
7. Inspect the resulting snapshots in the GUI and export the run evidence.

A vertex `d` dominates a vertex `v` relative to source `s` when every active directed path from `s` to `v` contains `d`. The immediate-dominator relationships form a rooted tree. LatticeBAS maintains this derived tree separately from the enterprise graph.

The displayed witness path is an illustrative valid route found using breadth-first search (BFS). In the unweighted graph it is a minimum-hop path; it is not a weighted-risk route, an optimal attacker strategy, or a prediction of attacker behaviour.

## Architecture

The application uses seven cohesive Python modules:

| Module | Responsibility |
|---|---|
| `LatticeBAS.py` | Application entry point, controller, run orchestration, mutation sequencing, report assembly, and CSV/JSON export |
| `GUI.py` | CustomTkinter interface, graph presentation, interaction, timeline, inspector, and graph-image export |
| `GraphModel.py` | JSON topology loading, graph records, identifier/reference checks, adjacency indexes, DAG validation, topological ordering, and run-local active-edge state |
| `PolicyTree.py` | Deterministic multi-branch classification, defensive policy generation, and explanation trace |
| `DominatorEngine.py` | Initial dominator construction, decremental edge-deletion maintenance, reachability, snapshots, and LCT integration |
| `LinkCutTree.py` | Rooted Link-Cut Tree operations for the derived dominator tree |
| `Validation.py` | Consolidated tests, independent fixed-point dominator oracle, deterministic fixtures, randomized differential checks, and report-contract validation |

The project intentionally does not split these responsibilities into separate simulator, reporting, visualization, generic model, or DAG-validator modules. The guided demonstration uses the same application pipeline as an ordinary run.

## Repository layout

```text
LatticeBAS/
├── Data/
│   ├── EnterpriseDAG.json
│   ├── Scenarios.json
│   └── Schemas/
├── Documentation/
│   ├── Design & Specification Document.md
│   ├── Project Setup & Build Guide.md
│   ├── CSV-EXPORT-FORMAT.md
│   ├── JSON-SCHEMA.md
│   └── Schemas/
├── Reports/
│   ├── Graphs/
│   ├── Runs/
│   └── Validation/
├── DominatorEngine.py
├── GUI.py
├── GraphModel.py
├── LatticeBAS.py
├── LinkCutTree.py
├── PolicyTree.py
├── Validation.py
├── .python-version
├── pyproject.toml
├── .gitignore
└── README.md
```

The repository may contain additional documentation, schema, license, or report files; the tree above highlights the primary application structure.

## Interface and outputs

The desktop application uses a restrained dark interface. Its default window size is 1600×900 and it supports ordinary resizing and maximize/restore behaviour. The central graph workspace can expand with the window. The interface provides:

- topology and scenario controls;
- Enterprise Graph and Dominator Tree views;
- graph panning, zooming, and node selection;
- a right-side analysis inspector;
- a baseline/mutation timeline with snapshot navigation;
- run, reset, guided-demo, and validation actions.

Generated artifacts are organized beneath `Reports/`:

- `Reports/Graphs/` — exported graph visualizations;
- `Reports/Runs/` — run summary, mutation, dominator CSVs, and structured JSON details;
- `Reports/Validation/` — validation output when generated.

The exact CSV columns and JSON record contract are documented in the accompanying export-format and schema documents.

## Validation and project status

The completed v0.1.0 implementation has a consolidated **47-test** validation suite. Its coverage includes graph and data contracts, policy branches, Link-Cut Tree operations, initial dominator construction, decremental updates, report generation, end-to-end scenarios, and differential comparison against an independent fixed-point dominator oracle.

The project was also evaluated against exported run snapshots. The independent review covered 386 snapshots and 354 mutation events across the supplied run records, with no reachability or dominator discrepancies found in that evaluation. These figures describe the reviewed evidence set, not a universal proof for every possible graph size or topology.

The performance benchmark is diagnostic and uses a defined synthetic DAG workload. It showed incremental updates outperforming full fixed-point recomputation for the tested workload and sizes. It is not a claim of a universal asymptotic speedup or production-scale performance.

## Scope and limitations

- Only directed acyclic access-transition graphs are supported; cyclic input is rejected.
- One initial source and one target are analyzed per run.
- Only edge deletions are supported during a run; insertions and node mutations are outside v0.1.0.
- The graph is an access/exposure abstraction, not a packet-level network map.
- Dominators identify mandatory vertices; they do not enumerate or rank every route.
- Synthetic transitions do not establish real-world exploitability or prove that a historical incident followed the modeled path.
- The application does not connect to live networks, cloud IAM, endpoints, EDR, or SIEM systems.
- No machine learning, SLM, or LLM is used.

## Documentation

- [Design & Specification Document](Documentation/Design%20%26%20Specification%20Document.md) — authoritative requirements, architecture, algorithms, invariants, interfaces, data/report contracts, GUI, validation, and limitations.
- [Project Setup & Build Guide](Documentation/Project%20Setup%20%26%20Build%20Guide.md) — clone, environment, dependency installation, IDE setup, launch, validation, optional development tools, and troubleshooting.
- [CSV Export Format](Documentation/CSV-EXPORT-FORMAT.md) — frozen CSV output contracts.
- [JSON Schema Documentation](Documentation/JSON-SCHEMA.md) — input/output schema overview.

## Incident inspirations

The synthetic scenario families are motivated by public reporting and research concerning third-party trust, payment-service exposure, tenant isolation, software supply-chain compromise, and legacy remote access. These cases motivate modeling assumptions; they are not exact reconstructions of victim environments. The Design & Specification Document records the incident-specific qualifications and references.

## License

LatticeBAS is distributed under the license included in the repository. See [`LICENSE`](LICENSE) for the applicable terms.
