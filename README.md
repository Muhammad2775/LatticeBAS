# LatticeBAS: Automated Breach-and-Attack Simulator with Dynamic Dominator-Based Lateral Path & Defensive-Chokepoint Analysis
LatticeBAS is a deterministic, BAS-inspired (Breach-and-Attack-Simulation) enterprise access-transition analysis tool. It models a synthetic enterprise as a directed acyclic graph (DAG), classifies scenarios with a multi-branch symbolic decision tree, and incrementally maintains a dominator tree using a Link-Cut Tree-backed algorithm as defensive controls disable modeled transitions. LatticeBAS is a simulation and analysis POC. It does not execute exploits, scan real networks, harvest credentials, interact with endpoints, or measure live EDR/SIEM detection.

## Overview
The purpose of LatticeBAS is to make trust relationships and mandatory access dependencies visible. Given one initial foothold and one target, the application determines which modeled assets are reachable and which intermediate assets occur on every possible source-to-target path. It then applies defensive edge deletions one at a time and records how reachability and immediate-dominator relationships change. The principal graph structure is the **enterprise access-transition DAG**. The derived **dominator tree** is a separate structure. The Link-Cut Tree maintains the dominator tree; it is not used as the enterprise graph or as a shortest-path engine.

## Project Objectives
- Classify scenario inputs using a deterministic multi-branch decision tree.
- Generate an explainable defensive control policy.
- Validate and load a user-selected JSON topology.
- Identify source-reachable assets and target dominators.
- Maintain dominator relationships after sequential edge deletions.
- Identify mandatory intermediate assets and unreachable subtrees.
- Display Enterprise Graph and Dominator Tree views in a fixed-size dark desktop GUI.
- Export graph PNGs and structured CSV/JSON run records.
- Validate the components individually and as an end-to-end application.

## Incident Inspirations (2020–2026)
LatticeBAS's synthetic problem sets are inspired by five security case families. The incidents are used to motivate graph-modeling problems; the bundled topology does not reproduce any victim's actual environment.

| Reference case | Modeling lesson for LatticeBAS |
|---|---|
| **Visa, Mastercard, and JPMorgan third-party disclosures (November 2026)** | Vendor-hosted customer/marketing data, cross-account trust, dormant integration roles, and shared-provider exposure. Public reporting said payment networks were unaffected and card numbers were not exposed in this event; extortion-posted data was not independently verified. The vendor attribution should not be stated as settled. [Malwarebytes](https://www.malwarebytes.com/blog/data-breaches/2026/11/hackers-leak-data-linked-to-visa-mastercard-and-jpmorgan-customers) · [Reuters](https://www.reuters.com/legal/government/jpmorgan-says-third-party-vendors-targeted-cyberattack-2026-11-19/) · [SecurityScorecard](https://securityscorecard.com/blog/what-the-jpmorgan-chase-visa-and-mastercard-vendor-breach-teaches-us-about-third-party-risk/) |
| **Qubole cross-account access abuse (October 2026, disclosed November 2026)** | A third-party AWS identity was used to assume customer-created IAM integration roles and access customer resources. This is a separately documented Qubole-related event; public sources do not conclusively prove it was the provider behind every November payment-company disclosure. [Wiz](https://www.wiz.io/blog/qubole-cross-account-access-abused-in-the-wild) |
| **AI-assisted payment-card data theft reporting (December 2026)** | Exposed payment-service providers, automated vulnerability assessment, credential/data targeting, and sensitive data-store reachability. TechRadar published the specific report on **3 December 2026** (not 4 December). [TechRadar Pro](https://www.techradar.com/pro/security/thousands-of-visa-and-mastercard-payment-cards-and-cvvs-stolen-after-hackers-launch-inexpensive-ai-enabled-cyberattacks) · [Cloudflare 2026 Threat Report](https://cf-assets.www.cloudflare.com/slt3lc6tev37/sWDBUMNVtEJB9ZFLt1dUU/8d69e92de2edfb3bf59e7d21d57e7e1a/Cloudflare-2026-threat-report.pdf) |
| **Cloudflare Containers cross-tenant disclosure (September 2026)** | Tenant isolation and shared-storage boundaries. Cloudflare described a residual disk-block exposure vulnerability, said it was remediated, and reported no evidence of customer data compromise. This is an isolation-boundary case, not a documented conventional network lateral-movement incident. [Cloudflare](https://blog.cloudflare.com/containers-cross-tenant-vulnerability/) |
| **SolarWinds Orion compromise (2020)** | Software build/distribution trust, management infrastructure, and downstream enterprise/identity access. [CISA AA20-352A](https://www.cisa.gov/news-events/cybersecurity-advisories/aa20-352a) · [FireEye/Mandiant](https://cloud.google.com/blog/topics/threat-intelligence/evasive-attacker-leverages-solarwinds-supply-chain-compromises-with-sunburst-backdoor) |
| **Colonial Pipeline legacy VPN access (2021)** | Stale remote-access identities and segmentation between IT and OT. CISA/FBI said the ransomware affected IT and that there was no indication of lateral movement to OT; certain OT systems were proactively disconnected. [CISA/FBI AA21-131A](https://www.cisa.gov/news-events/cybersecurity-advisories/aa21-131a) · [U.S. Senate hearing](https://www.govinfo.gov/content/pkg/CHRG-117shrg46569/html/CHRG-117shrg46569.htm) |

These references map to four scenario families: third-party/SaaS trust; payment-service and automated attack pressure; multi-tenant isolation; and privileged infrastructure/remote access (with separate SolarWinds-inspired and Colonial-inspired presets).

## Core Concepts
### Directed Acyclic Access-Transition Graph
Each vertex represents a modeled asset or access state. Each directed edge represents a permitted or potentially exposed transition. The DAG constraint is deliberate: real networks may contain cycles, but v0.1.0 supports an acyclic progression abstraction and rejects cyclic input.

### Multi-Branch Decision Tree
The symbolic policy engine classifies:
- Entry category.
- Defensive posture (Weak / Standard / Hardened).
- Target criticality (Business / High / Critical).
It returns a deterministic `ControlPolicy` containing transition classes to disable and an explanation trace. It does not use machine learning.

### Dominator Tree and Link-Cut Tree
A vertex `d` dominates `v` when every active directed path from source `s` to `v` passes through `d`. The immediate-dominator relationships form a rooted tree. The Link-Cut Tree maintains this derived tree and supports the dynamic-tree operations used by the decremental update procedure.

### Decremental Defensive Analysis
During a run, the policy removes transitions one at a time. The dominator engine updates the affected dominator relationships and reachability state without rebuilding the entire tree after every deletion. The application records all intermediate states. The witness path displayed by the UI is one illustrative valid route found by BFS. It is not a shortest path, a lowest-risk path, or a prediction of attacker choice.

## Key Features
- User-selected JSON enterprise topology.
- Four bundled scenario families with baseline and hardened configurations.
- One selected initial foothold and one target per run.
- DAG and schema validation.
- Multi-branch symbolic decision tree.
- Initial dominator-tree construction for a DAG.
- Rooted Link-Cut Tree operations.
- DAG-specialized decremental edge-deletion maintenance.
- Enterprise Graph and Dominator Tree visualizations.
- Fixed-size 1920 × 1080 dark GUI.
- Mouse-drag panning and pointer-centred scroll-wheel zoom.
- Mutation timeline and selected-asset inspector.
- CSV/JSON run records and graph PNG exports.
- Consolidated deterministic and randomized validation.

## Project Structure
```text
LatticeBAS/
│
├── LatticeBAS.py
├── GUI.py
├── GraphModel.py
├── PolicyTree.py
├── LinkCutTree.py
├── DominatorEngine.py
├── Validation.py
│
├── Data/
│   ├── EnterpriseDAG.json
│   └── Scenarios.json
│
├── Reports/
│   ├── Graphs/
│   ├── Runs/
│   └── Validation/
│
├── Documentation/
│   ├── Design & Specification Document.md
│   └── LatticeBAS Project Proposal.docx
│
├── README.md
├── pyproject.toml
├── uv.lock
└── .gitignore
```

### Source File Responsibilities
| File | Responsibility |
|---|---|
| `LatticeBAS.py` | Sole entry point, application controller, dependency wiring, simulation orchestration, mutation sequencing, CSV/JSON export, and guided-demo launch |
| `GUI.py` | CustomTkinter interface, graph canvases, controls, graph selection/zoom/pan, mutation timeline, and PNG graph export |
| `GraphModel.py` | JSON parsing, asset/transition records, adjacency/predecessor indexes, schema checks, DAG validation, and deterministic topological order |
| `PolicyTree.py` | Multi-branch symbolic classifier, defensive policy generation, and explanation trace |
| `LinkCutTree.py` | Rooted Link-Cut Tree implementation and dynamic forest operations |
| `DominatorEngine.py` | Initial dominator-tree construction, decremental edge-deletion maintenance, reachability, and LCT integration |
| `Validation.py` | Consolidated `unittest` suite, independent dominator oracle, deterministic fixtures, randomized differential checks, and validation summary |

There is no separate `Simulator.py`, `Reporting.py`, `Visualization.py`, `DAGValidator.py`, or generic `Models.py`. The guided demo is a GUI action that uses bundled data and the same production run pipeline. `Validation.py` is test-only; production run orchestration and CSV/JSON export are handled by `LatticeBAS.py`, while graph rendering and PNG export are handled by `GUI.py`.

## Application Workflow
1. Launch `LatticeBAS.py`.
2. Load a JSON topology or run the bundled guided demo.
3. Validate identifiers, endpoints, schema, and the DAG property.
4. Select scenario, source, target, defensive posture, and target criticality.
5. Evaluate the decision tree and preview the resulting policy.
6. Build the initial dominator tree and initialize the Link-Cut Tree.
7. Apply policy-matched edge deletions sequentially.
8. Update reachability and dominator relationships after every deletion.
9. Inspect target dominators and structural chokepoints.
10. Generate an illustrative witness path when the target remains reachable.
11. Export CSV/JSON records and graph PNGs.

## GUI Design
The GUI is intentionally restrained:
- Fixed window: 1920 × 1080.
- Dark graphite/charcoal base with slate panels.
- Muted lavender, dusty blue, amber, sage, and rose accents.
- No neon colours, gradients, glow effects, or animated backgrounds.
- Left panel: topology file, scenario, source/target, posture, criticality, policy preview, run/demo/validation controls.
- Centre panel: Enterprise Graph and Dominator Tree tabs.
- Right panel: selected-asset inspector and target/chokepoint summary.
- Bottom panel: baseline and mutation timeline with previous/next navigation.
- Mouse drag pans the graph; scroll-wheel zoom is centred around the pointer; clicking a node selects it.
The application is designed for a 1920 × 1080 display at 100% scaling for the initial verification build.

## Technical Stack
| Technology | Purpose |
|---|---|
| Python 3.14.5 | Sole implementation language and required runtime |
| CustomTkinter | Desktop GUI |
| Tkinter | Native file dialogs and Tk integration |
| NetworkX | Graph layout assistance for visualization; not algorithmic authority |
| Matplotlib | Interactive graph canvas and PNG export |
| `unittest` | Consolidated validation suite |
| UV | Dependency management |
| Ruff | Linting and formatting |
| ty | Static type checking |
| Visual Studio Code | Development environment |
Runtime dependencies should remain limited to CustomTkinter, NetworkX, and Matplotlib. The core graph, Link-Cut Tree, and dominator algorithms are implemented in project code.

## System Requirements
- Windows 10/11 or a compatible desktop environment with Tk support.
- Python 3.14.5 runtime, as pinned in `.python-version` and `pyproject.toml`.
- 1920 × 1080 display recommended for the fixed-size GUI.
- Runtime packages installed in the project's Python 3.14.5 environment.
- No network access required for normal simulation.

## Setup
Install UV if it is not already available, then clone the repository:
```bash
git clone https://github.com/Muhammad2775/LatticeBAS.git
cd LatticeBAS
```

Create and synchronize the environment from the project metadata:
```bash
uv sync
```

The runtime and development dependencies are already pinned in `pyproject.toml`; do not install them with a separate, unqualified `pip`. The project requires Python 3.14.5 exactly.

In VS Code, use the workspace interpreter `.venv\Scripts\python.exe`. In PowerShell, invoke that same interpreter explicitly so the Python used to launch the app matches the one that has the dependencies:

## Running the Application
```bash
uv run python LatticeBAS.py
```
Or, from PowerShell after creating the project environment:
```powershell
.\.venv\Scripts\python.exe .\LatticeBAS.py
```
The GUI opens in its default workspace. Load `Data/EnterpriseDAG.json` and select a scenario, or choose **Guided Demo** to run a bundled example through the same pipeline.

## Running Validation
Run the consolidated suite from the repository root:
```bash
uv run python Validation.py
```
Or with the VS Code project environment:
```powershell
.\.venv\Scripts\python.exe .\Validation.py
```

Or:
```bash
uv run python -m unittest Validation -v
```

The target is approximately 40 deterministic tests, supplemented by randomized Link-Cut Tree reference testing and randomized DAG differential testing against a fixed-point dominator oracle. Tests remain pending until executed; the README does not claim they pass before implementation and execution.

## Outputs
LatticeBAS creates the following folders as required:
- `Reports/Graphs/`: Enterprise Graph and Dominator Tree PNG images.
- `Reports/Runs/`: Run summary CSV, mutation CSV, dominator CSV, and structured JSON details.
- `Reports/Validation/`: Optional validation execution summary.
An unreachable target is a valid result. The application still saves the graph and run record, with no witness path.

## Validation Scope
The consolidated validation suite covers:
- Graph JSON schema and DAG invariants.
- Decision-tree branches and policy semantics.
- Link-Cut Tree link, cut, LCA, connectivity, and root behavior.
- Initial dominator-tree construction.
- Decremental edge-deletion updates.
- Reachability and target-dominator consistency.
- CSV/JSON schema and graph-output behavior.
- End-to-end scenario regression.
- Randomized differential comparison after each deletion.
The independent oracle recomputes dominator sets from the fixed-point definition without using the production Link-Cut Tree or dynamic update implementation.

## Known Limitations
- Only directed acyclic access-transition graphs are supported.
- Only one source and one target are analyzed per run.
- Only edge deletions are supported during a run.
- The graph is an access/exposure abstraction, not a packet-level network map.
- Dominators identify mandatory vertices; they do not enumerate or rank all routes.
- Witness paths are illustrative and not optimized.
- Synthetic edges do not prove real-world exploitability.
- No real networks, credentials, endpoints, EDR, or SIEM integrations are involved.
- No ML/SLM/LLM is used.

## Project Status
LatticeBAS v0.1.0 is a **design and implementation baseline**. The planned deliverables and test targets are not evidence of completed implementation or passing tests. Actual status will be updated in the repository only after the corresponding code and validation runs exist.

## References
### Dynamic-Graph Foundations
1. G. Ramalingam and T. Reps, “An Incremental Algorithm for Maintaining the Dominator Tree of a Reducible Flowgraph,” POPL 1994. [DOI](https://doi.org/10.1145/174675.177905) · [Microsoft Research](https://www.microsoft.com/en-us/research/publication/incremental-algorithm-maintaining-dominator-tree-reducible-flowgraph/).
2. D. D. Sleator and R. E. Tarjan, “A Data Structure for Dynamic Trees,” *Journal of Computer and System Sciences*, 26(3), 1983. [DOI](https://doi.org/10.1016/0022-0000(83)90006-5).
3. L. Georgiadis et al., “Dynamic Dominators and Low-High Orders in DAGs,” ESA 2019. [DOI](https://doi.org/10.4230/LIPIcs.ESA.2019.50).

### Incident and Threat References
4. Malwarebytes, “Hackers leak data linked to Visa, Mastercard, and JPMorgan customers,” 20 Nov 2026. [Link](https://www.malwarebytes.com/blog/data-breaches/2026/11/hackers-leak-data-linked-to-visa-mastercard-and-jpmorgan-customers).
5. SecurityScorecard, “What the JPMorgan Chase, Visa, and Mastercard Vendor Breach Teaches Us About Third-Party Risk,” 24 Nov 2026. [Link](https://securityscorecard.com/blog/what-the-jpmorgan-chase-visa-and-mastercard-vendor-breach-teaches-us-about-third-party-risk/).
6. Wiz, “Trusted by Default: Qubole Cross-Account Access Abused in the Wild,” 9 Nov 2026. [Link](https://www.wiz.io/blog/qubole-cross-account-access-abused-in-the-wild).
7. Reuters, “JPMorgan, Visa, Mastercard say third-party vendors targeted in cyberattack,” 19 Nov 2026. [Link](https://www.reuters.com/legal/government/jpmorgan-says-third-party-vendors-targeted-cyberattack-2026-11-19/).
8. TechRadar Pro, AI-enabled payment-card theft reporting, 3 Dec 2026. [Link](https://www.techradar.com/pro/security/thousands-of-visa-and-mastercard-payment-cards-and-cvvs-stolen-after-hackers-launch-inexpensive-ai-enabled-cyberattacks).
9. Cloudflare, *2026 Cloudflare Threat Report*. [PDF](https://cf-assets.www.cloudflare.com/slt3lc6tev37/sWDBUMNVtEJB9ZFLt1dUU/8d69e92de2edfb3bf59e7d21d57e7e1a/Cloudflare-2026-threat-report.pdf).
10. Cloudflare, “How Cloudflare addressed a cross-tenant data exposure vulnerability in Containers,” 24 Sep 2026. [Link](https://blog.cloudflare.com/containers-cross-tenant-vulnerability/).
11. Cloudflare, “Vulnerability transparency: strengthening security through responsible disclosure,” 16 May 2025. [Link](https://blog.cloudflare.com/vulnerability-transparency-strengthening-security-through-responsible/).
12. CISA, Alert AA20-352A on the SolarWinds Orion supply-chain compromise, 17 Dec 2020. [Link](https://www.cisa.gov/news-events/cybersecurity-advisories/aa20-352a).
13. FireEye/Mandiant, “Highly Evasive Attacker Leverages SolarWinds Supply Chain to Compromise Multiple Global Victims With SUNBURST Backdoor,” 13 Dec 2020. [Link](https://cloud.google.com/blog/topics/threat-intelligence/evasive-attacker-leverages-solarwinds-supply-chain-compromises-with-sunburst-backdoor).
14. CISA/FBI, Alert AA21-131A on DarkSide ransomware and the Colonial Pipeline incident, 11 May 2021. [Link](https://www.cisa.gov/news-events/cybersecurity-advisories/aa21-131a).
15. U.S. Senate Committee on Homeland Security and Governmental Affairs, Colonial Pipeline hearing, 8 Jun 2021. [Link](https://www.govinfo.gov/content/pkg/CHRG-117shrg46569/html/CHRG-117shrg46569.htm).

# Disclaimer
This project is designed strictly for learning purposes and must not be considered a competitor to a professional SIEM etc.

# Contact
For questions, feedback, feature requests, or technical discussions, please use the repository's **Discussions** section.

For urgent matters, contact the repository owner at: **muhammad.moazzam2775@gmail.com**
