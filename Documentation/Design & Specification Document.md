# LatticeBAS — Design & Specification Document

**Document type:** Master Engineering Specification (HLD + LLD + SDD + Architecture)  
**Project:** LatticeBAS  
**Baseline:** v0.1.0  
**Document status:** v0.1.0 implementation-aligned specification; GUI verification remains pending on the target desktop runtime  
**Implementation language:** Python 3.14.5
**Application type:** Local desktop simulation and graph-analysis application  
**Intended repository:** `github.com/Muhammad2775/LatticeBAS`

---

## Document Control

| Field | Value |
|---|---|
| Document owner | Project author |
| Prepared by | [Student Name] |
| Institution / Department | [Institution / Department] |
| Project baseline | v0.1.0 |
| Last updated | 13 December 2026 |
| Primary implementation constraint | Python-only implementation; one-week POC schedule |
| Normative language | **MUST** indicates a required v0.1.0 invariant; **SHOULD** indicates the preferred implementation; **MAY** indicates an optional feature. |

### Revision History

| Revision | Date | Description |
|---|---|---|
| 0.1.0 | 10 December 2026 | Initial consolidated problem, architecture, algorithm, interface, GUI, data, and validation baseline. |
| 0.1.0-r1 | 13 December 2026 | Aligned the implemented DAG forward-cone deletion algorithm, policy mutation semantics, and executed validation record with the source code. |

## 1. Document Purpose and Engineering Intent

This is the authoritative engineering document for LatticeBAS v0.1.0. It consolidates the problem definition, project scope, system architecture, module boundaries, data contracts, algorithmic foundations, correctness invariants, GUI specification, execution workflow, reporting format, validation methodology, and delivery plan.

The document is the design and implementation contract for the v0.1.0 POC. Algorithm details and interfaces are aligned with the current source files. Executed validation results are recorded separately from targets; successful core tests do not certify the desktop GUI or production readiness.

The implementation MUST preserve the graph and algorithmic invariants in this document. A change to the graph model, source/target semantics, supported update operations, or dynamic-dominator algorithm requires an explicit specification revision before it is accepted into the v0.1.0 baseline.

## 2. Executive Overview

LatticeBAS is a deterministic, BAS-inspired enterprise access-transition analysis tool. It models a fictional enterprise as a directed acyclic graph (DAG), evaluates a scenario through a multi-branch symbolic decision tree, and applies a dynamic dominator-tree maintenance algorithm to identify reachable assets and infrastructure components that are unavoidable on every modeled route to a selected target.

The central algorithmic feature is a **dynamic dominator tree represented by a Link-Cut Tree**. The enterprise transition graph and the dominator tree are separate structures:

- The **enterprise graph** describes modeled access or exposure transitions between assets and trust boundaries.
- The **dominator tree** describes mandatory predecessor relationships relative to one selected initial foothold.
- The **Link-Cut Tree (LCT)** maintains the derived dominator tree. It does not replace, store, or perform graph traversal on the enterprise graph.

A scenario policy disables selected transitions in a deterministic sequence. After each deletion, LatticeBAS updates the dominator analysis and records the resulting reachability and immediate-dominator changes. The GUI presents both the enterprise graph and the derived dominator tree, while the application exports structured run records and graph images.

LatticeBAS is not a live BAS execution platform. It does not scan networks, run exploits, deploy payloads, obtain credentials, interact with endpoints, or test actual EDR/SIEM detection. It is a constrained, explainable graph-analysis POC intended to demonstrate how classical AI and dynamic graph algorithms can support defensive access-path review.

## 3. Problem Definition

### 3.1 Problem Statement

Organizations rely on increasingly complex access relationships between employees, service providers, SaaS integrations, cloud accounts, containerized workloads, management infrastructure, remote-access gateways, identity systems, and sensitive data stores. A compromised or over-privileged component can create exposure beyond the component itself when trust relationships permit further access.

Security reviews often describe individual assets and controls, but do not always make it easy to see which intermediate assets are structurally unavoidable when moving from an assumed foothold to a high-value target. They also need a repeatable way to evaluate how access restrictions change reachability and mandatory dependencies.

LatticeBAS addresses this bounded problem using a synthetic access-transition graph. Given one initial foothold, one target asset, a scenario category, a defensive posture, and a target-criticality level, the system determines:

1. Which assets are reachable from the selected foothold.
2. Which vertices dominate the selected target.
3. Which intermediate assets are mandatory on every modeled path to that target.
4. How these properties change as defensive controls disable permitted transitions one at a time.
5. Which changes occurred at each mutation step and how the baseline and hardened states differ.

### 3.2 Primary Analytical Question

> Given an initial foothold in a simulated enterprise access graph, which assets remain reachable, which intermediate assets are unavoidable on every modeled route to a selected high-value target, and how do reachability and dominator relationships change when defensive controls disable individual transitions?

### 3.3 Project Objectives

1. **Automated scenario classification:** Evaluate entry category, defensive posture, and target criticality through a multi-branch symbolic decision tree.
2. **Deterministic defensive-policy generation:** Convert the selected scenario into an explainable set of transition classes to disable.
3. **Reachability analysis:** Determine which assets remain reachable from the selected source after each transition deletion.
4. **Dominator analysis:** Construct and maintain the immediate-dominator tree for the currently reachable portion of the graph.
5. **Dynamic maintenance:** Use a Link-Cut Tree as the dynamic-tree representation supporting the selected dominator-maintenance procedure.
6. **Defensive impact analysis:** Identify mandatory intermediate assets, changed immediate dominators, unreachable subtrees, and changes in target reachability.
7. **Auditability:** Record policy decisions, edge deletions, mutation outcomes, affected vertices, LCT operation counts, timings, and final analysis.
8. **Visualization:** Present an enterprise graph and a separate dominator-tree view with controlled, accessible visual emphasis.
9. **Verification:** Validate each component independently and the complete end-to-end workflow using deterministic tests and randomized differential testing.

### 3.4 Project Positioning and Claims Boundary

LatticeBAS is a **BAS-inspired simulation and defensive-chokepoint analysis POC**. A commercial BAS platform commonly emulates adversary techniques in a live or connected environment and evaluates whether actual security controls detect or prevent those techniques. LatticeBAS v0.1.0 does not perform that execution or telemetry-observation function.

The application MUST NOT claim that it prevents a breach, proves exploitability, measures a real attacker’s probability of success, or confirms that a control will detect an attack. Its output is a deterministic analysis of a user-supplied, synthetic access-transition model.

## 4. Security Incident Inspirations and Their Modeling Relevance (2020–2026)

The following incidents and research reports motivate the problem classes represented by LatticeBAS. They are evidence for why third-party access, identity trust, supply-chain relationships, remote access, and tenant isolation deserve explicit modeling. They are **not** used as exact reconstructions of victim networks. The application uses fictional assets and synthetic edges.

### 4.1 Third-Party Vendor Exposure: Visa, Mastercard, and JPMorgan Chase (November 2026)

**Reported event.** On 19 November 2026, JPMorgan Chase, Visa, and Mastercard disclosed incidents involving third-party service providers. Malwarebytes reported on 20 November that a ransomware/extortion group calling itself `n0n` had published data it claimed was connected to the companies. SecurityScorecard discussed the vendor-trust implications on 24 November. The public company statements described marketing/contact information or limited email-address exposure; the payment networks remained operational and the companies said payment-card numbers/payment data were not affected. Malwarebytes and Reuters both noted that the authenticity of the extortion group's posted data had not been independently verified. [I-1]–[I-4]

**Important attribution qualification.** SecurityScorecard discussed Qubole as a suspected third-party provider in connection with the reporting. Separately, Wiz documented a Qubole-associated AWS cross-account-access compromise observed between 14 and 26 October 2026, in which credentials from a Qubole-associated AWS account were used to assume customer-created IAM integration roles. Wiz later noted that an actor calling itself `n0n` claimed responsibility for that Qubole-related activity. Public reporting does not conclusively establish that the vendor involved in each November customer-data disclosure was Qubole or that every report describes one identical intrusion chain. LatticeBAS documentation MUST preserve that distinction. [I-2], [I-3]

**Modeling relevance.** Represent a vendor identity, cross-account role, SaaS/API integration, customer cloud account, secrets store, and data repository as distinct assets or access states. Directed transitions express trust relationships and permitted role assumptions. A strict policy can disable dormant or excessively broad vendor-trust transitions and reveal whether a target remains reachable through an alternate relationship.

**LatticeBAS boundary.** The POC can identify modeled trust paths and mandatory vertices. It cannot inspect AWS IAM, identify real dormant roles, verify that a particular vendor was compromised, or prove that a real-world breach path existed.

### 4.2 AI-Assisted Reconnaissance and Payment-Card Data Theft (2026)

**Reported event.** TechRadar Pro published a report on 3 December 2026 describing SOCRadar research into an exposed server containing hundreds of thousands of payment-card records. The article reported the use of AI-enabled offensive-security tools, including Strix and Cairn, to automate parts of reconnaissance, vulnerability assessment, exploitation, credential harvesting, and data prioritization. TechRadar reported 737,793 unique card numbers in the exposed dataset, of which 400,250 were valid when discovered and 184,965 included CVVs. The article described three payment-service organizations as the directly targeted organizations and downstream impacts across other organizations. These figures and details are attributed to the researchers as reported by TechRadar; LatticeBAS does not independently validate the incident dataset. [II-1]

Cloudflare's 2026 Threat Report separately describes AI as a force multiplier for higher-velocity attacker operations and discusses over-privileged SaaS-to-SaaS integrations, automated credential discovery, and AI-assisted navigation of unfamiliar enterprise environments. [II-2]

**Modeling relevance.** Represent an exposed payment-service tier, payment orchestration service, credential repository, integration identity, and cardholder-data store as nodes joined by modeled access transitions. LatticeBAS can test whether defensive edge restrictions break or constrain paths from an exposed service to sensitive repositories.

**LatticeBAS boundary.** AI is an incident inspiration only. LatticeBAS itself uses no ML, SLM, or LLM. It does not reproduce automated vulnerability discovery, exploitation, credential theft, or exfiltration. The new dominator-based engine also does not compute “cheapest paths”; it identifies reachability and mandatory vertices. Risk-weighted shortest-path language from the earlier A* design is therefore retired.

### 4.3 Cloudflare Containers Cross-Tenant Data Exposure (September 2026)

**Reported event.** Cloudflare published a technical post on 24 September 2026 describing a vulnerability responsibly reported on 4 September. The issue affected Cloudflare Containers and Cloudflare Sandboxes. The research demonstrated that residual disk blocks previously used by one tenant's container could, under the affected shared-storage configuration, be recovered by another tenant on the same host. Cloudflare stated that it had remediated the issue and had no evidence that customer data had been compromised. This was a storage-isolation/data-exposure vulnerability, not a publicly documented conventional network lateral-movement incident. [III-1]

Cloudflare's 16 May 2025 vulnerability-transparency article provides background on its responsible-disclosure and vulnerability-management approach. [III-2]

**Modeling relevance.** A tenant workload, shared host/storage boundary, storage pool, platform-management component, and another tenant's protected data can be represented as an abstract exposure graph. The graph can express whether an isolation boundary is modeled as enforced or incorrectly permissive.

**LatticeBAS boundary.** A graph abstraction can illustrate a cross-tenant exposure dependency, but it cannot reproduce container storage allocation, device-mapper thin provisioning, residual-block reuse, or prove the behavior of Cloudflare's implementation. The case MUST be labeled as an isolation-boundary inspiration, not as proof that Cloudflare experienced attacker lateral movement.

### 4.4 SolarWinds Orion Supply-Chain Compromise (2020)

**Reported event.** FireEye/Mandiant publicly described the SUNBURST supply-chain campaign in December 2020. The attackers trojanized SolarWinds Orion software updates through a compromise of the Orion build/distribution process. CISA's Alert AA20-352A, released on 17 December 2020, identified the SolarWinds Orion supply-chain compromise as one initial-access vector in a broader campaign affecting government, critical-infrastructure, and private-sector organizations. Post-compromise activity included access to additional enterprise resources and identity-related systems in affected environments. [IV-1], [IV-2]

**Modeling relevance.** Represent a build pipeline, signed-artifact distribution path, software-management server, administrative service account, identity provider, and domain-control infrastructure as distinct nodes. Model trust edges from build/management infrastructure to downstream enterprise assets. A defensive policy can test whether management-server access creates a mandatory route to privileged infrastructure.

**LatticeBAS boundary.** The POC does not emulate SUNBURST, generate or execute a backdoor, recreate SolarWinds' actual environment, or attribute a specific fictional edge sequence to the historical victims.

### 4.5 Colonial Pipeline Legacy VPN Access (2021)

**Reported event.** Testimony and incident-response reporting identified the earliest evidence of compromise on 29 April 2021, when an account accessed a legacy VPN profile that did not require a one-time passcode. In June 2021 testimony, Colonial Pipeline's CEO confirmed that the legacy profile used single-factor authentication. CISA/FBI Advisory AA21-131A stated that DarkSide ransomware affected the company's IT network. The company proactively disconnected certain OT systems in response; CISA/FBI explicitly stated that there was no indication that the threat actor moved laterally to OT systems. The pipeline shutdown was a precautionary and operational response to the incident, not proof that attackers took control of pipeline OT. [V-1]–[V-3]

**Modeling relevance.** Represent a legacy VPN gateway, remote-access identity, internal IT zone, privileged management asset, backup infrastructure, and a separately protected OT boundary. Defensive policies can remove legacy remote-access transitions and demonstrate the effect of IT/OT segmentation.

**LatticeBAS boundary.** The POC can show whether a fictional model incorrectly allows a path across an IT/OT boundary. It cannot claim that Colonial Pipeline's OT systems were compromised; the cited CISA/FBI advisory says the opposite.

### 4.6 Incident-to-Scenario Mapping

| LatticeBAS scenario family | Main modeled concern | Motivating reference cases |
|---|---|---|
| 01 — Third-party and SaaS trust | Dormant vendor roles, API integrations, cross-account IAM, shared service trust | Visa/Mastercard/JPMorgan disclosures; Qubole cross-account role abuse |
| 02 — Payment-service and automated attack pressure | Exposed payment application/service and sensitive data-store access | AI-assisted payment-card campaign; Cloudflare 2026 threat-report observations |
| 03 — Multi-tenant isolation | Tenant, shared-host, storage, and platform-boundary exposure | Cloudflare Containers cross-tenant data exposure |
| 04 — Privileged infrastructure and remote access | Build/management trust paths and legacy remote-access dependencies | SolarWinds Orion supply-chain compromise; Colonial Pipeline legacy VPN access |

Four scenario families are retained for v0.1.0. Scenario family 04 contains two separate presets so that the SolarWinds and Colonial Pipeline cases are not conflated into one historical event.

## 5. Scope, Non-Goals, and Constraints

### 5.1 Included in v0.1.0

- A local desktop application with a fixed 1920 × 1080 dark-themed GUI.
- User-selected JSON topology loading through a native file dialog.
- Four bundled scenario families and a guided demonstration using the same production pipeline.
- One selected initial source and one selected target per run.
- A directed acyclic access-transition graph.
- Graph schema validation and deterministic topological ordering within `GraphModel.py`.
- A multi-branch symbolic decision tree.
- Policy output consisting of blocked transition classes, a policy identifier, and an explanation trace.
- Initial dominator-tree construction for the reachable portion of the graph.
- A rooted Link-Cut Tree implementation for dynamic dominator-tree operations.
- Sequential edge deletions only; each mutation is analyzed and recorded.
- Target dominator-chain and mandatory intermediate-asset reporting.
- One illustrative witness path for visualization, found with BFS; it is not an optimal or attacker-preferred path.
- Enterprise Graph and Dominator Tree visualization modes.
- Graph PNG export and structured CSV/JSON run records beneath `Reports/`.
- One consolidated `Validation.py` suite with deterministic tests and randomized differential checks.

### 5.2 Explicitly Excluded

- Live network discovery, port scanning, packet capture, or asset inventory synchronization.
- Exploit execution, payload delivery, malware, credential harvesting, or credential manipulation.
- EDR, SIEM, firewall, cloud IAM, endpoint, or identity-provider integrations.
- Actual detection-efficacy measurement or claims of live attack prevention.
- General directed graphs with arbitrary cycles.
- Dynamic edge insertions during a simulation.
- Node insertion or deletion during a simulation.
- Multiple initial footholds in one run.
- Weighted shortest-path optimization, A*, or route-risk scoring.
- ML, SLM, LLM, model training, or inference.
- Link-Cut Tree operations on the original enterprise graph.
- Distributed, parallel, GPU, or large-scale production processing.
- Drag-and-drop network topology editing.
- Automatic discovery or correction of semantically inaccurate user-supplied edges.

### 5.3 POC Scale Targets

The bundled synthetic topology should target approximately 20–22 assets and 32–42 directed transitions. These are dataset-design targets, not theoretical limits. Four primary scenario families share the same enterprise topology, with separate source/target/policy presets. Each run records the baseline plus every individual mutation state.

### 5.4 Graph-Model Limitation

Real enterprise networks commonly contain bidirectional reachability, cycles, shared infrastructure, and context-dependent authorization. LatticeBAS v0.1.0 deliberately models an **acyclic access-progression abstraction**, not a packet-level network map. The graph should represent directional access dependencies or staged transitions so that progression moves forward through the modeled stages. A cycle in the complete configured topology is invalid and MUST be rejected, even if one of its edges is initially disabled. Since the only supported runtime mutations are deletions, a valid initial topological ordering remains valid for every subsequent graph state.

## 6. Terminology and Formal Model

### 6.1 Enterprise Access-Transition Graph

For one run, define:

\[
G=(V,E)
\]

- \(V\): modeled assets or access states.
- \(E\): directed, uniquely identified transitions.
- \(s\in V\): selected initial foothold (flowgraph source).
- \(t\in V\): selected analysis target.
- \(E_a\subseteq E\): currently active/enabled transitions.

An edge \((u,v)\) means that the model permits or represents a potential access/exposure transition from \(u\) to \(v\) under the stated assumptions. It does not imply a physical cable or prove exploitability.

### 6.2 Reachability

A vertex \(v\) is reachable from \(s\) if a directed path exists from \(s\) to \(v\) using only active edges.

\[
Reachable(s,v)=\begin{cases}
1 & \text{if a directed active-edge path exists}\
0 & \text{otherwise}
\end{cases}
\]

Only vertices reachable from \(s\) participate in the current dominator tree. Unreachable assets remain visible in the Enterprise Graph view but are not members of the active dominator forest.

### 6.3 Dominator Relation

A vertex \(d\) dominates \(v\), relative to source \(s\), if every directed path from \(s\) to \(v\) contains \(d\):

\[
d\ dom_s\ v\iff\forall P_{s\rightarrow v},\ d\in P
\]

The immediate dominator of \(v\ne s\), written \(idom(v)\), is the closest strict dominator of \(v\). The dominator tree \(D\) is rooted at \(s\), with `idom(v)` as the parent of each reachable non-source vertex.

A vertex is an ancestor of \(v\) in \(D\) exactly when it dominates \(v\). The target dominator chain is the parent chain obtained by repeatedly following `idom` from \(t\) to \(s\). The intermediate chokepoint list excludes \(s\) and \(t\).

A dominator is a mandatory **vertex** in this modeled flowgraph. It is not automatically a graph bridge, firewall, vulnerability, or a prediction of the route an attacker would select.

### 6.4 Reducibility and DAG Support

The v0.1.0 graph is restricted to a directed acyclic graph. This removes cycle/back-edge handling from the POC and permits a fixed topological order to be reused after deletions. The DAG restriction does not imply that real enterprise networks are naturally acyclic, nor does it mean the implemented algorithm is the Ramalingam–Reps method.

### 6.5 Mutation Semantics

A defensive mutation removes one active directed edge:

\[
G_{i+1}=(V,E_i\setminus\{e_i\})
\]

No edge or vertex is inserted during a run. Every run begins from an immutable baseline topology and creates its own active-edge state. A deletion is recorded even if its source is already unreachable or the edge is already disabled; such an operation must return an explicit no-op outcome rather than corrupting state.

## 7. System Architecture — High-Level Design

### 7.1 Architectural Principles

1. **One entry point:** `LatticeBAS.py` is the sole application entry point and application composition root.
2. **Few, cohesive modules:** Seven Python files only. Each file has a specific responsibility; no separate `Simulator.py`, `Reporting.py`, `Visualization.py`, `DAGValidator.py`, or generic `Models.py` is required.
3. **Algorithm ownership:** The custom dominator and Link-Cut Tree algorithms are implemented by the project, not delegated to NetworkX.
4. **GUI separation:** `GUI.py` presents information and captures user input. It does not reimplement graph or dominator logic.
5. **Single validation harness:** `Validation.py` owns deterministic and randomized tests. It is not a production simulation service.
6. **Deterministic runs:** Given the same topology, scenario, source, target, and policy, LatticeBAS should produce the same mutation sequence and structural results.
7. **Explicit limits:** Unsupported cyclic graphs and unsupported update operations are rejected rather than silently approximated.

### 7.2 Component Architecture

```mermaid
flowchart TD
    U[User] --> GUI[GUI.py - CustomTkinter]
    GUI --> APP[LatticeBAS.py - Application Controller]
    APP --> GM[GraphModel.py]
    APP --> PT[PolicyTree.py]
    APP --> DE[DominatorEngine.py]
    DE --> LCT[LinkCutTree.py]
    APP --> GUI
    GUI --> VIS[NetworkX + Matplotlib Canvas]
    APP --> OUT[Reports - CSV / JSON]
    GUI --> IMG[Reports - PNG Graphs]
    VAL[Validation.py] -. tests .-> GM
    VAL -. tests .-> PT
    VAL -. tests .-> LCT
    VAL -. tests .-> DE
    VAL -. integration tests .-> APP
```

### 7.3 Seven-File Source Architecture

| File | Responsibility | Must not own |
|---|---|---|
| `LatticeBAS.py` | Entry point, application controller, dependency wiring, run orchestration, mutation lifecycle, summary/CSV/JSON export, demo entry | Low-level LCT splay mechanics; widget layout |
| `GUI.py` | CustomTkinter window, user controls, graph canvases, selection/zoom/pan, display of run data, PNG graph export | Dominator algorithms, policy evaluation, graph schema rules |
| `GraphModel.py` | Asset/transition records, JSON parsing, ID/endpoint checks, adjacency/predecessor indexes, cycle detection, topological order, run-local active-edge view | UI widgets, dominator logic, policy rules |
| `PolicyTree.py` | Multi-branch decision tree, scenario classification, policy result, explanation trace, mapping to restricted transition classes | Mutating graph state or executing application workflow |
| `LinkCutTree.py` | Rooted dynamic-tree structure and operations: access/splay, link, cut, LCA, root/connectivity checks, optional diagnostics | Enterprise graph storage or policy logic |
| `DominatorEngine.py` | Initial dominator construction, reachability state, decremental deletion procedure, LCT integration, dominator snapshots | GUI, JSON file dialogs, CSV writing |
| `Validation.py` | One consolidated `unittest` suite, fixtures/builders, reference oracle, differential and integration tests, validation summary | Production simulation, production report generation, GUI runtime |

### 7.4 Why These Modules Are Grouped This Way

- Graph parsing and DAG validation are inseparable from the graph's invariants, so both belong in `GraphModel.py`.
- Initial dominator construction and incremental maintenance share the same dominator state and Link-Cut Tree interface; they belong in `DominatorEngine.py`.
- The LCT is independently testable as a data structure, so it remains in `LinkCutTree.py`.
- Simulation orchestration and user-facing report persistence belong in the entry-point application controller, `LatticeBAS.py`; a separate `Simulator.py` or `Reporting.py` would add little value for this POC.
- Graph drawing and exporting are part of the visible presentation layer, so they belong in `GUI.py`; there is no separate `Visualization.py`.
- `Validation.py` remains a test harness. Keeping production runtime and application exports out of the test module preserves independent, repeatable validation.
- The guided **Demo** is a GUI action using bundled JSON through the same application pipeline, not a separate simulator module.

### 7.5 Dependency Direction and Import Rules

`LatticeBAS.py` wires the application together. It may import `GUI.py`, `GraphModel.py`, `PolicyTree.py`, and `DominatorEngine.py`. `DominatorEngine.py` imports `LinkCutTree.py` and the graph interfaces it needs. `GUI.py` should receive a controller/callback interface from `LatticeBAS.py` rather than importing the entry point, avoiding a circular import. `Validation.py` imports the components under test.

The preferred dependency flow is:

```text
LatticeBAS.py
  ├── GUI.py                 (controller callbacks / result DTOs)
  ├── GraphModel.py
  ├── PolicyTree.py
  └── DominatorEngine.py
        ├── GraphModel.py
        └── LinkCutTree.py

Validation.py
  ├── GraphModel.py
  ├── PolicyTree.py
  ├── LinkCutTree.py
  ├── DominatorEngine.py
  └── LatticeBAS.py          (limited application-level integration tests)
```

No lower-level module may import `LatticeBAS.py` or `GUI.py`. `GraphModel.py`, `PolicyTree.py`, `LinkCutTree.py`, and `DominatorEngine.py` must remain usable without starting the GUI.

## 8. Repository Structure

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
│   ├── Scenarios.json
│   └── Schemas/
│       ├── EnterpriseDAG.schema.json
│       └── Scenarios.schema.json
│
├── Reports/
│   ├── Graphs/
│   │   └── .gitkeep
│   ├── Runs/
│   │   └── .gitkeep
│   └── Validation/
│       └── .gitkeep
│
├── Documentation/
│   ├── Design & Specification Document.md
│   ├── CSV-EXPORT-FORMAT.md
│   ├── JSON-SCHEMA.md
│   ├── Schemas/
│   │   └── RunDetails.schema.json
│   └── LatticeBAS_Project_Proposal.docx
│
├── README.md
├── pyproject.toml
├── uv.lock
└── .gitignore
```

`Reports/` subdirectories are created on first use if they do not exist. The graph-image outputs belong in `Reports/Graphs/`. CSV/JSON simulation records belong in `Reports/Runs/`. Validation summaries, when exported, belong in `Reports/Validation/`. The source repository should not commit arbitrary run output unless a small, explicitly labeled demonstration artifact is desired.

## 9. Data Model and JSON Specification

### 9.1 Asset Record

| Field | Type | Required | Meaning |
|---|---|---:|---|
| `asset_id` | string | Yes | Unique stable identifier |
| `label` | string | Yes | Human-readable display name |
| `asset_type` | string | Yes | Controlled asset category |
| `network_zone` | string | Yes | Logical trust/segmentation zone |
| `criticality` | enum | Yes | `low`, `medium`, `high`, or `critical` |
| `is_decoy` | boolean | Yes | Marks a synthetic decoy/deception asset |
| `description` | string | Yes | Short explanatory text (maximum 300 characters) |

### 9.2 Transition Record

| Field | Type | Required | Meaning |
|---|---|---:|---|
| `edge_id` | string | Yes | Unique transition identifier |
| `source` | string | Yes | Source asset ID |
| `destination` | string | Yes | Destination asset ID |
| `transition_class` | string | Yes | Policy-addressable access/exposure class |
| `enabled` | boolean | Yes | Initial active state |
| `description` | string | Yes | Explanation of modeled relationship (maximum 300 characters) |

Multiple edges with identical endpoints SHOULD be rejected in v0.1.0 to avoid ambiguous duplicate-transition handling. Every edge must have a unique `edge_id`. Self-loops are invalid under the DAG model.

### 9.3 Scenario Record

| Field | Type | Required | Meaning |
|---|---|---:|---|
| `scenario_id` | string | Yes | Stable scenario identifier |
| `name` | string | Yes | Display name |
| `family_id` | string | Yes | Scenario family grouping, e.g. `F04_PRIVILEGED_INFRASTRUCTURE` |
| `entry_category` | enum | Yes | `third_party`, `payment_service`, `tenant_workload`, `build_management`, `legacy_remote_access` |
| `default_source_asset_id` | string | Yes | Default initial foothold asset ID |
| `default_target_asset_id` | string | Yes | Default analysis target asset ID |
| `default_defense_posture` | enum | Yes | `weak`, `standard`, `hardened` |
| `default_target_criticality` | enum | Yes | `business`, `high`, `critical` |
| `incident_references` | string array | Yes | Reference keys such as `I-1`, `II-2`, `IV-1` |
| `description` | string | Yes | Scenario assumptions and scope (maximum 500 characters) |

A scenario family may contain more than one preset. In particular, the privileged-infrastructure family uses separate SolarWinds-inspired and Colonial-inspired source/target presets; they must not be described as one incident.

### 9.4 Example Topology JSON

The following is a schema illustration, not the complete final dataset:

```json
{
  "schema_version": 1,
  "topology_id": "latticebas-enterprise-demo",
  "name": "Synthetic Enterprise Access Model",
  "description": "A fictional, acyclic access-transition model.",
  "assets": [
    {
      "asset_id": "vendor_endpoint",
      "label": "Vendor Service Endpoint",
      "asset_type": "third_party_endpoint",
      "network_zone": "third_party",
      "criticality": "medium",
      "is_decoy": false,
      "description": "Synthetic external vendor foothold."
    },
    {
      "asset_id": "customer_secrets",
      "label": "Customer Secrets Store",
      "asset_type": "secrets_store",
      "network_zone": "restricted",
      "criticality": "critical",
      "is_decoy": false,
      "description": "Synthetic customer secrets store."
    }
  ],
  "transitions": [
    {
      "edge_id": "E001",
      "source": "vendor_endpoint",
      "destination": "customer_secrets",
      "transition_class": "vendor_cross_account_role",
      "enabled": true,
      "description": "Synthetic cross-account trust transition"
    }
  ]
}
```

The complete normative JSON contracts are provided in `Data/Schemas/EnterpriseDAG.schema.json` and `Data/Schemas/Scenarios.schema.json`; the field tables above are explanatory summaries. The bundled scenario catalog is tied to the bundled topology by `topology_id` and asset-ID references. In v0.1.0, loading a custom topology retains the bundled scenario catalog, so the custom topology must preserve the catalog topology ID and all referenced default source/target asset IDs. Loading a separately supplied scenario catalog is outside this baseline.

### 9.5 GraphModel Validation Requirements

`GraphModel.py` MUST reject a topology when any of the following holds:

1. JSON is malformed or the top-level object is not of the required shape.
2. `schema_version` is unsupported.
3. An asset or edge identifier is empty or duplicated.
4. A transition references a non-existent source or destination asset.
5. A transition is a self-loop.
6. More than one transition uses the same ordered source/destination pair in v0.1.0.
7. Required enumerated values are unknown.
8. `enabled` is not a Boolean.
9. The complete configured directed graph contains a cycle.
10. A run selects a source or target absent from the topology.

Cycle detection should use Kahn's topological-sort algorithm or an equivalent O(V+E) implementation. The resulting topological order must be deterministic for identical input. A stable tie-breaker based on asset ID or JSON insertion order must be documented and used consistently.

The graph is checked using all declared transitions, including initially disabled transitions. Deletion-only mutations cannot create a cycle, so one valid topological order remains valid for every run state.

### 9.6 Internal Graph Representation

The graph model should maintain:

- `assets_by_id`: asset ID to asset record.
- `edges_by_id`: edge ID to transition record.
- `outgoing[asset_id]`: active or declared outgoing edge IDs.
- `incoming[asset_id]`: active or declared incoming edge IDs.
- `topological_order`: stable order over all declared transitions.
- `topological_index`: asset ID to order position.

A run-local active-edge view is created from the immutable loaded topology. Disabling a transition changes only that run-local state. A new simulation always begins from the original baseline.

## 10. Decision Tree and Defensive Policy Specification

### 10.1 Purpose

The multi-branch decision tree is a symbolic policy classifier. It is not trained, probabilistic, or an ML model. It maps categorical scenario inputs to a deterministic policy and provides an explanation trace showing the branch decisions.

### 10.2 Inputs

| Dimension | Allowed values |
|---|---|
| Entry category | `third_party`, `payment_service`, `tenant_workload`, `build_management`, `legacy_remote_access` |
| Defense posture | `weak`, `standard`, `hardened` |
| Target criticality | `business`, `high`, `critical` |

### 10.3 Tree Shape

The root branches on entry category. Each entry-category branch has a multiway defensive-posture branch. Target criticality selects additional restrictions at the leaf. The structure is intentionally explicit and wide-fan-out; it must not become a long, opaque chain of unrelated Boolean conditions.

```mermaid
flowchart TD
    A[Entry Category] --> B[Third Party]
    A --> C[Payment Service]
    A --> D[Tenant Workload]
    A --> E[Build / Management]
    A --> F[Legacy Remote Access]
    B --> B1[Weak / Standard / Hardened]
    C --> C1[Weak / Standard / Hardened]
    D --> D1[Weak / Standard / Hardened]
    E --> E1[Weak / Standard / Hardened]
    F --> F1[Weak / Standard / Hardened]
    B1 --> G[Target Criticality Modifier]
    C1 --> G
    D1 --> G
    E1 --> G
    F1 --> G
    G --> H[ControlPolicy + Explanation Trace]
```

### 10.4 Policy Output

A policy decision contains:

```text
ControlPolicy
    policy_id
    policy_name
    blocked_transition_classes
    policy_description
    decision_trace
```

The policy does not directly mutate the graph. `LatticeBAS.py` resolves each blocked transition class to currently enabled edge IDs in deterministic order and submits each deletion to `DominatorEngine.py`.

### 10.5 Policy Semantics

The policy table should remain small, explicit, and testable. A representative mapping is:

| Entry category | Transition classes considered for restriction |
|---|---|
| Third-party | Dormant vendor trust, broad cross-account role, unverified API integration, shared vendor secrets |
| Payment service | Unsegmented payment-service access, over-broad data-service role, exposed credential repository access |
| Tenant workload | Cross-tenant storage exposure, shared-host trust, unisolated platform-management boundary |
| Build/management | Build-artifact trust, software-management-to-identity access, privileged service-account dependency |
| Legacy remote access | Legacy VPN, single-factor remote access, remote-access-to-administration, unsegmented IT boundary |

Posture behavior:

- `weak`: applies only the scenario's explicitly configured minimum restrictions; this is the intentionally weak baseline.
- `standard`: disables unverified, dormant, or broad transition classes designated by the scenario policy.
- `hardened`: applies the standard restrictions plus the stricter boundary and privileged-access transition classes relevant to the target's criticality.

Criticality behavior:

- `business`: applies the base policy.
- `high`: additionally restricts high-impact data and administrative trust classes.
- `critical`: additionally restricts identity-control, backup-control, tenant-boundary, or operational-boundary classes where those classes exist in the selected topology.

The exact class-to-edge mapping for the bundled topology must be fixed in `Scenarios.json` and covered by unit tests. A policy may only remove edges that exist and are currently enabled. A missing class is a valid zero-match outcome but must appear in the explanation/report so the user can see that no transition was changed for that class.

### 10.6 Decision Tree Invariants

1. Every accepted input tuple produces exactly one policy decision.
2. Invalid categorical values are rejected with a clear validation error.
3. `target_criticality` must influence the policy; it cannot be an unused input.
4. Policy generation is deterministic.
5. The explanation trace identifies the selected entry branch, posture branch, and criticality modifier.
6. The policy contains transition classes, not raw edge mutations.
7. The policy engine never performs graph mutation itself.

## 11. Dynamic Dominator and Link-Cut Tree Design

### 11.1 Research Context and Implemented Algorithm

The dynamic-dominator literature provides the theoretical context for this component. Ramalingam and Reps, **“An Incremental Algorithm for Maintaining the Dominator Tree of a Reducible Flowgraph,” POPL 1994**, is retained as a research reference, while Sleator and Tarjan's **“A Data Structure for Dynamic Trees” (1983)** provides the Link-Cut Tree foundation. Georgiadis et al., **“Dynamic Dominators and Low-High Orders in DAGs” (2019)**, is a DAG-specific research comparison point. These references must not be interpreted as proof that the v0.1.0 code is a direct implementation of any one published dynamic-dominator algorithm. [A-1]–[A-3]

**The algorithm implemented in v0.1.0 is DAG forward-cone affected-region recomputation.** It is a deliberately specialized decremental procedure for a validated DAG and edge deletions only. It does not implement the Ramalingam–Reps sibling-candidate/boundary-cascade procedure, and the project must not attribute the implemented update rules or their complexity to Ramalingam–Reps.

For a deletion of edge `(u, w)`, let `A(w)` be `w` together with every vertex reachable from `w` in the immutable declared topology (including transitions that may already be disabled in the run). This is a conservative forward-cone candidate set. The implementation detaches the old dominator-tree links for currently reachable vertices in that set, removes the set from the current reachability state, then sorts only those candidates by their precomputed topological ranks and processes them in that order. A candidate is reintroduced only if it has at least one active predecessor that is currently source-reachable. Its new immediate dominator is the LCA in the partially rebuilt dominator tree of all such active reachable predecessors.

This method can inspect more vertices than strictly necessary because its forward cone is computed from the declared topology, not only the current active topology. That trade-off makes the affected region simple, deterministic, and safe under deletion-only DAG updates. It may approach a full-graph recomputation when the deleted edge is near the source; it does not promise a small affected set for every deletion.

### 11.2 Two Separate Structures

**Structure A — Enterprise transition graph:**

\[
G=(V,E_a)
\]

Contains assets, directed transitions, active-edge state, incoming/outgoing adjacency, and the fixed topological ordering.

**Structure B — Dominator tree:**

\[
D=(V_r,E_D)
\]

Contains currently reachable vertices \(V_r\) and immediate-dominator edges. The Link-Cut Tree represents this structure only.

A source-to-target path in the enterprise graph is not the same as the source-to-target ancestor chain in the dominator tree. The latter lists mandatory dominators, not one complete route.

### 11.3 Initial Dominator-Tree Construction for a DAG

For a DAG, every path to a reachable non-source vertex \(v\) enters through one of its reachable predecessors. The immediate dominator is the lowest common ancestor, in the current dominator tree, of all reachable predecessors:

\[
idom(v)=LCA_D(Pred_r(v))
\]

where \(Pred_r(v)\) is the set of reachable predecessors of \(v\) through active edges.

Construction procedure:

1. Validate the graph and obtain its deterministic topological order.
2. Determine the source-reachable set using DFS/BFS or topological reachability propagation.
3. Initialize the dominator tree with source \(s\) as its root.
4. Visit reachable vertices in topological order, excluding \(s\).
5. Gather the currently active incoming predecessors that are reachable from \(s\).
6. Initialize a candidate dominator using the first reachable predecessor.
7. Fold the remaining predecessors using `LCA_D(candidate, predecessor)`.
8. Set the resulting vertex as `idom(v)` and `Link(v, idom(v))` into the LCT.
9. Record the initial dominator snapshot.

All reachable predecessors occur earlier in a valid topological order, so their dominator-tree links already exist when processing \(v\). A vertex other than the source with no reachable active predecessor is unreachable and is not linked into the active dominator tree.

### 11.4 Link-Cut Tree Responsibilities

The LCT maintains the rooted dominator forest and supports the operations needed by the maintenance algorithm.

| Operation | Required semantic |
|---|---|
| `link(child, parent)` | Make a represented-tree root a child of `parent`, rejecting a cycle or invalid component relationship |
| `cut(child)` | Remove the represented parent edge of `child`, separating its subtree |
| `lca(u, v)` | Return the lowest common ancestor under the fixed represented root when both vertices are in the same represented tree |
| `find_root(v)` | Return the represented-tree root |
| `connected(u, v)` | Determine whether two vertices belong to the same represented tree |
| `access(v)` | Expose the preferred path needed by the LCT operation |

The LCT uses a splay-based auxiliary representation. Its node metadata must distinguish auxiliary-child pointers from represented/path-parent relationships. A standard implementation may use `parent`, `left`, `right`, and a reversal flag if required by the chosen implementation; an alternative rooted-only implementation may omit operations that are not required. The final implementation MUST document the exact pointer semantics and any lazy propagation rules.

The dominator tree remains rooted at the scenario source. The implementation should prefer fixed-root LCT operations and avoid unnecessary `make_root`/evert behavior if it is not required by the selected update algorithm. The precise `lca` routine must be verified against a naive rooted-tree oracle.

### 11.5 Decremental Edge-Deletion Procedure

For one already-executed deletion of active edge `(u, w)`, the production engine performs the following operation:

1. Verify that the graph mutation has already disabled the requested edge and that the event refers to a known transition.
2. If the edge was already disabled, record an explicit no-op mutation. If its source or destination is already unreachable, record `no_reachable_effect`; no dominator state can change.
3. Compute the static forward cone `A(w)` from `w`, following every declared edge in the immutable DAG. Disabled edges are included in this candidate discovery, so the candidate region is a safe superset of vertices whose state could be affected.
4. Record active incoming transitions from outside `A(w)` as boundary diagnostics. These edges are not automatically deleted: they may provide valid alternate paths from the source into the affected region.
5. For each currently reachable vertex in `A(w)`, cut its current immediate-dominator parent edge from the LCT and remove the corresponding parent/depth/child metadata.
6. Remove all vertices in `A(w)` from the current source-reachable set.
7. Traverse the static topological order and process only vertices in `A(w)`, excluding the source. For each candidate, inspect its active incoming transitions. If at least one predecessor is currently source-reachable, compute the candidate's new immediate dominator by folding LCT `LCA` over all such predecessors, mark the candidate reachable, and link it below the resulting parent. Otherwise it remains unreachable.
8. Compare the resulting state with the preceding snapshot and record newly unreachable vertices, changed immediate dominators, LCT operation counts, boundary diagnostics, and update time.
9. Publish one mutation snapshot for the requested edge deletion.

The algorithm does **not** create induced edge deletions in v0.1.0. A transition from an unreachable vertex to a still-reachable vertex remains in the enterprise graph; it simply cannot contribute to a source-reachable path while its source is unreachable. `boundary_transition_ids` is diagnostic metadata for active incoming transitions from outside the affected region, not a list of transitions that the algorithm disables.

The forward-cone restriction is sound for this model: a vertex outside `A(w)` cannot be downstream of `w` in the declared DAG. Therefore no source path to such a vertex can contain the deleted edge `(u,w)`, and its source reachability and dominator set are unchanged by this deletion. Within `A(w)`, topological recomputation ensures that all candidate predecessors have already been reconsidered before their destination is processed.

If an update raises an internal consistency error, the application aborts the current run rather than presenting a partial result as successful. The caller must discard that run-local graph/engine pair and begin again from the immutable topology; a failed update must never be resumed as though it had committed successfully.

### 11.6 Topological-Order Invariant

Deleting edges cannot invalidate a topological ordering. Therefore, the topological order computed at load time remains valid for every mutation in v0.1.0. This is one of the main reasons edge insertions are excluded from the POC.

### 11.7 Complexity Statements

Let `V_A` be the number of vertices in the static forward cone and `E_A` the number of declared transitions scanned while discovering it and its active predecessor lists. Forward-cone discovery and predecessor inspection are linear in the affected region and its inspected edges. Each LCT `link`, `cut`, and `lca` operation has amortized logarithmic cost in the number of represented vertices. A conservative update bound for this implementation is therefore `O((V_A + E_A) log V)` when LCT operations are charged to the affected vertices/edges, plus constant-time bookkeeping per inspected item. This is an implementation-level bound for this forward-cone method, not a Ramalingam–Reps bound.

The bound is affected-region-sensitive, not a guarantee of sublinear work. For an edge whose destination has most of the graph downstream, `V_A` and `E_A` may be close to `V` and `E`, so the update may approach a full recomputation. LCT logarithmic amortized bounds apply only to individual dynamic-tree operations; they do not make every complete dominator update `O(log V)`.

The 20–22-node bundled topology is a functional demonstration, not a scalability result. The update logic avoids whole-graph copies when identifying changed reachability and old `idom` values, but v0.1.0 materializes a complete immutable snapshot after each mutation for the GUI timeline and audit reports. Snapshot materialization therefore adds `O(V+E)` time per mutation, and retaining all snapshots uses `O(M(V+E))` history memory for `M` mutations. The complete application should not be described as purely affected-region-time or memory until snapshot history is changed to a delta/persistent representation. Larger synthetic DAG benchmarks must report graph size, edge count, affected-region size, initial build time, per-update median/P95 time, full-oracle comparison cost, and memory use. No universal latency target or production-scale claim is made before measurements exist.

### 11.8 Dominator Engine Invariants

1. The active enterprise graph is always a subgraph of the validated DAG.
2. The source remains the root of the active dominator tree.
3. Every reachable non-source vertex has exactly one immediate dominator.
4. Every immediate-dominator parent is reachable and is a strict dominator of its child.
5. Each active dominator-tree vertex appears exactly once in the LCT represented forest.
6. LCT represented parent relationships equal the current `idom` mapping.
7. Unreachable vertices are not connected to the source-rooted active dominator tree.
8. No `link` operation may create a cycle.
9. An edge deletion is applied to the enterprise graph before the corresponding dominator update is committed.
10. A failed update must not leave the graph and dominator/LCT state inconsistent; either the mutation is rejected before state change or the run is aborted and reconstructed from its baseline.
11. The topological order remains unchanged throughout a run.
12. A new scenario run starts with a fresh active-edge state and fresh dominator/LCT state.

## 12. Witness Path and Security Analysis

### 12.1 Witness Path

A witness path is one valid illustrative source-to-target path in the current active graph. It is generated with BFS (or DFS if deterministic order is guaranteed) after the dominator analysis. It is not an optimal path, shortest path, cost-ranked route, or prediction of attacker choice.

If no path exists, the path result is `None` and the target status is `UNREACHABLE`. The graph view still renders; no visualization code may assume a non-empty path.

### 12.2 Target Dominator Chain

If the target is reachable, follow `idom(target)` repeatedly until the source. Return:

- Complete chain, source-to-target order.
- Intermediate dominators excluding source and target.
- Chokepoint count.
- Selected target criticality.

If target equals source, the chain contains only the source and the intermediate-chokepoint list is empty.

### 12.3 Structural Metrics

The result set should include:

| Metric | Definition |
|---|---|
| Initial reachable asset count | Number of source-reachable vertices before policy mutations |
| Current reachable asset count | Number of source-reachable vertices after the current mutation |
| Disconnected asset count | Assets that were reachable in the preceding state but are now unreachable |
| Target reachability | Boolean/status for selected target |
| Target dominator chain | Ordered source-to-target immediate-dominator chain |
| Intermediate chokepoint count | Number of intermediate dominators excluding source and target |
| Changed immediate dominators | Number of vertices whose `idom` parent changed in the mutation |
| Affected candidates | Number of candidate vertices examined by the update |
| Boundary transitions inspected | Active incoming transitions from outside the affected forward cone; diagnostic only, not induced deletions |
| LCT operation counts | `link`, `cut`, and `lca` calls |
| Initial build time | Time to construct the initial dominator tree |
| Mutation update time | Time for each requested policy edge deletion and its forward-cone recomputation |

Reachability reduction can be reported as:

\[
ReachabilityReduction(\%)=\frac{R_0-R_i}{R_0}\times100
\]

where \(R_0\) is the initial reachable-asset count and \(R_i\) is the count after mutation \(i\). If \(R_0=0\), the metric is unavailable rather than zero. This is a **structural exposure indicator**, not a probability of compromise or a control-effectiveness percentage.

## 13. Scenario and Dataset Specification

### 13.1 Shared Enterprise Topology

Use one common fictional enterprise DAG with approximately 20–22 assets and 32–42 directed transitions. The graph should include logical zones and asset categories needed by all scenario families:

- Third-party/vendor endpoint and integration gateway.
- SaaS or API integration identity.
- Cloud account and IAM role boundary.
- Public-facing application/payment service.
- Application service and customer/payment data repository.
- Credential/secrets repository.
- Tenant workload, shared host/storage boundary, and platform-control asset.
- Build agent, artifact repository, and software-management/monitoring service.
- Legacy remote-access gateway and internal IT segment.
- Identity-management service and privileged administrative asset.
- Backup-control infrastructure and an OT boundary abstraction.
- A synthetic decoy/honeypot asset for visualization and policy testing.

The topology is a DAG abstraction. It should not attempt to represent every possible network direction or cyclic dependency in a real organization.

### 13.2 Four Scenario Families and Presets

| Family | Default source | Default target | Primary algorithmic focus | Historical/trend inspiration |
|---|---|---|---|---|
| 01 — Third-party and SaaS Trust | Vendor endpoint / integration identity | Customer secrets or customer-data repository | Multiple trusted predecessors, dormant integration removal, target dominator changes | November 2026 Visa/Mastercard/JPMorgan disclosures and October 2026 Qubole cross-account role abuse |
| 02 — Payment-Service and Automated Attack Pressure | Exposed payment-service/application tier | Payment/cardholder-data repository | Converging application/service transitions and removal of data-access dependencies | December 2026 AI-assisted payment-card campaign; Cloudflare 2026 threat report |
| 03 — Multi-Tenant Isolation | Tenant workload | Other-tenant data exposure state / platform data boundary | Isolation-boundary modeling and alternate exposure transitions | September 2026 Cloudflare Containers cross-tenant disclosure |
| 04A — Build and Management Supply Chain | Build agent or management server | Identity/privileged-control infrastructure | Build/management trust and mandatory intermediate assets | December 2020 SolarWinds Orion compromise |
| 04B — Legacy Remote Access | Legacy VPN gateway | Internal IT/backup or privileged infrastructure | Removal of stale remote access and separation of IT/OT trust boundary | May 2021 Colonial Pipeline incident |

The four family count is retained; family 04 has two distinct presets. The five incident inspirations MUST remain distinct in documentation and scenario metadata.

### 13.3 Baseline and Hardened Configurations

Each family is evaluated under:

- **Baseline:** Original configured active transitions before applying the selected defensive policy.
- **Hardened:** Result after applying the full deterministic edge-deletion sequence generated by the selected hardened policy.

This produces eight principal family-level evaluations when four families are used. The additional preset 04B is recorded as a separate run under family 04. Every intermediate edge deletion is also a recorded state; the evaluation is not limited to comparing only the initial and final snapshots.

### 13.4 Scenario Design Requirements

1. Each scenario must have at least one initially reachable target path so that the baseline analysis is meaningful.
2. At least one scenario must contain two or more distinct predecessor paths that converge on a target-side vertex.
3. At least one scenario must contain a mandatory dominator whose deletion makes a downstream subtree unreachable.
4. At least one scenario must contain a deletion that changes an `idom` relationship without disconnecting the selected target.
5. At least one scenario must include a cross-boundary transition that a hardened policy disables.
6. Every policy must produce a visible explanation trace and an explicit list of edge IDs actually matched.
7. Scenario files must not contain actual victim network identifiers, credentials, addresses, cloud account IDs, or sensitive data.

## 14. Application Workflow and Control Flow

### 14.1 Startup and User Workflow

1. User launches `LatticeBAS.py`.
2. The application controller creates the CustomTkinter GUI.
3. The GUI displays the default workspace and prompts the user to load a topology or run the bundled demo.
4. User selects a JSON topology from local storage or chooses the guided demo.
5. `GraphModel.py` parses and validates the topology and returns the graph plus stable topological order.
6. User selects scenario, source, target, defense posture, and target criticality.
7. `PolicyTree.py` evaluates the scenario and returns a control policy plus explanation trace.
8. The application creates a run-local active-edge state from the immutable baseline.
9. `DominatorEngine.py` computes initial reachability and the initial dominator tree, initializing the LCT representation.
10. The application records the baseline snapshot.
11. The application resolves blocked transition classes to matching active edge IDs and applies deletions in deterministic order.
12. After each deletion, the dominator engine updates reachability and dominator relationships and returns a mutation result.
13. The application records each mutation result and exposes the timeline to the GUI.
14. At the end of the mutation sequence, the application computes target dominators, structural metrics, and a witness path if one exists.
15. The application exports CSV/JSON run records; the GUI renders the two graph views and saves PNGs.
16. The GUI displays the final status and allows the user to inspect the baseline and each mutation state.

### 14.2 Application Control Flow

```mermaid
flowchart TD
    A[Application Start] --> B[Create GUI]
    B --> C{Load Topology or Run Demo}
    C --> D[Select JSON File]
    C --> E[Load Bundled Demo]
    D --> F[GraphModel Parse + Validate]
    E --> F
    F --> G{Valid DAG?}
    G -->|No| H[Display Structured Error]
    H --> C
    G -->|Yes| I[Select Scenario / Source / Target]
    I --> J[PolicyTree Evaluation]
    J --> K[Resolve Policy Classes to Edge IDs]
    K --> L[Create Fresh Run State]
    L --> M[Build Initial Dominator Tree + LCT]
    M --> N[Save Baseline Snapshot]
    N --> O{More Edge Deletions?}
    O -->|Yes| P[Delete One Active Edge]
    P --> Q[Dynamic Dominator Update]
    Q --> R[Record Mutation Snapshot]
    R --> O
    O -->|No| S[Analyze Target / Chokepoints]
    S --> T[Generate Witness Path if Reachable]
    T --> U[Export CSV / JSON]
    U --> V[Render Enterprise + Dominator Views]
    V --> W[Save Graph PNGs]
    W --> X[Display Final Results]
```

### 14.3 Sequence Diagram

```mermaid
sequenceDiagram
    actor User
    participant GUI as GUI.py
    participant APP as LatticeBAS.py
    participant GM as GraphModel.py
    participant PT as PolicyTree.py
    participant DE as DominatorEngine.py
    participant LCT as LinkCutTree.py

    User->>GUI: Select topology / scenario
    GUI->>APP: Run request
    APP->>GM: Load and validate JSON topology
    GM-->>APP: Graph + topological order
    APP->>PT: Evaluate categorical scenario inputs
    PT-->>APP: ControlPolicy + decision trace
    APP->>DE: Build baseline dominator state
    DE->>LCT: Link vertices under immediate dominators
    LCT-->>DE: LCT ready
    DE-->>APP: Baseline snapshot
    loop Each defensive edge deletion
        APP->>GM: Disable active transition in run state
        APP->>DE: Apply deletion update
        DE->>LCT: LCA / Cut / Link operations
        LCT-->>DE: Dynamic-tree results
        DE-->>APP: Mutation snapshot + counters
    end
    APP->>DE: Final target analysis
    DE-->>APP: Reachability + dominator chain
    APP-->>GUI: Result model + report locations
    GUI-->>User: Display graph views and mutation timeline
```

### 14.4 Run-State Isolation

Every execution must construct a new run state. No mutation from a previous run may leak into the next. The baseline topology loaded from JSON is immutable for the lifetime of a run; active-edge status, reachability, `idom` mapping, LCT nodes, snapshots, counters, and timing data are run-local.

## 15. GUI Design Specification

### 15.1 Visual Direction

The GUI should be minimal, dense enough for a technical desktop tool, and restrained. It uses a dark-only graphite/charcoal palette with slate panel surfaces and low-saturation accents. Bright neon colours, gradients, glow effects, animated backgrounds, glassmorphism, and decorative visual noise are prohibited.

Suggested palette:

| Role | Suggested colour | Use |
|---|---|---|
| Main background | `#171A20` | Window background |
| Panel surface | `#20252D` | Side panels and controls |
| Raised surface | `#282F39` | Selection and inset areas |
| Primary text | `#E4E7EC` | Main labels and values |
| Secondary text | `#A6AFBC` | Metadata and descriptions |
| Muted lavender | `#9B91B7` | Primary accent and active tabs |
| Dusty blue | `#748CA8` | Neutral graph emphasis |
| Muted amber | `#B99A68` | Dominator/chokepoint emphasis |
| Muted sage | `#789884` | Source / successful status |
| Muted rose | `#B4777C` | Target / changed or warning state |
| Disabled edge | `#626B76` | Dashed inactive transition |

Colours are semantic, not decorative. Text contrast must remain legible; colour is never the sole indication of state.

### 15.2 Window and Layout

- Window size: **1920 × 1080 logical pixels**.
- The initial build uses a fixed-size window (`resizable(False, False)`).
- Target verification display: 1920 × 1080 at 100% display scaling.
- Use a compact title/header strip rather than a large branded splash screen.
- Main content uses three panels: left controls/workspace, centre graph canvas, right analysis inspector.
- A lower timeline/status region spans the content area.

Recommended layout allocation (approximate):

| Region | Width / Height | Purpose |
|---|---:|---|
| Top application bar | 56 px high | App title, topology name, status, window controls |
| Left control panel | 300 px wide | File selection, scenario, source/target, policy, run/demo controls |
| Centre graph panel | 1,180 px wide | Enterprise Graph / Dominator Tree tabs and interactive Matplotlib canvas |
| Right inspector | 380 px wide | Selected asset, reachability, `idom`, target chain, chokepoints and mutation summary |
| Bottom timeline/status | 130–150 px high | Baseline/mutation steps, navigation, run state and messages |

The implementation may adjust exact spacing slightly to avoid clipping, but the three-panel hierarchy and fixed overall window size should be preserved.

### 15.3 Left Panel — Workspace and Scenario Controls

The left panel contains:

1. **Topology:** `Load JSON` button, selected-file label, validation state, and `Reload` action.
2. **Scenario:** dropdown for the four scenario families and their presets.
3. **Initial foothold:** dropdown of asset IDs/names; default from selected scenario.
4. **Target asset:** dropdown; default from selected scenario.
5. **Defense posture:** Weak / Standard / Hardened.
6. **Target criticality:** Business / High / Critical.
7. **Policy preview:** compact text showing selected policy and blocked transition classes.
8. **Actions:** `Run Analysis`, `Guided Demo`, `Run Validation`, and `Reset Run`.

`Guided Demo` loads bundled topology/scenario data and uses the same controller, policy engine, and dynamic dominator implementation as an ordinary run. It may step through mutations for demonstration; it is not a separate simulation engine.

### 15.4 Centre Panel — Graph Canvas

The centre panel has two views:

**Enterprise Graph**
- Draws the directed access-transition DAG.
- Uses arrowheads for edge direction.
- Displays enabled edges as solid lines and disabled transitions as dashed lines.
- Uses node labels with restrained sizing and optional compact asset-type markers.
- Distinguishes source, target, current dominators, unreachable assets, decoys, and ordinary assets.
- Supports click-to-select and node inspection.

**Dominator Tree**
- Draws only currently reachable vertices and immediate-dominator edges.
- Highlights the selected target's dominator chain.
- Distinguishes source, target, intermediate dominators, and ordinary reachable vertices.
- Updates when a mutation snapshot is selected.

NetworkX is used for graph object/layout assistance and Matplotlib for rendering and interaction. The custom graph and dominator algorithms remain authoritative.

### 15.5 Mouse Interaction and Navigation

- Left mouse drag on blank canvas pans the graph.
- Mouse-wheel scroll zooms in/out around the cursor position.
- Clicking a node selects it and updates the right-hand inspector.
- `Fit to View` frames the full graph.
- `Reset View` restores the deterministic initial camera position/scale.
- Panning and zooming must not change graph topology or algorithm state.
- The implementation must distinguish a click from a drag so a pan gesture does not accidentally select a node.
- The graph canvas must remain responsive when switching between snapshots or graph modes.

### 15.6 Right Panel — Analysis Inspector

The inspector displays:

- Selected asset ID, label, asset type, zone, and criticality.
- Reachability from current source.
- Current immediate dominator (if reachable and not source).
- Current dominator descendants/ancestors where useful.
- Whether the asset lies on the selected target's dominator chain.
- Whether it is the selected target or initial foothold.
- Whether it is a decoy.
- Current mutation index and any change in status.

When no node is selected, the inspector displays run summary: source, target, target status, reachable count, dominator count, and chokepoint count.

### 15.7 Bottom Mutation Timeline and Status

The bottom region contains:

- Baseline state (`0`).
- One entry for each explicit policy-requested edge deletion.
- Previous/Next controls and a selectable step list/slider.
- Current mutation label and affected edge ID.
- A compact status strip showing validation/run/export state.

Selecting a historical mutation snapshot changes the displayed graph and metrics but must not mutate the final algorithm state or the stored run history.

### 15.8 GUI State Model

The GUI should support the following user-visible states:

`NO_TOPOLOGY` → `TOPOLOGY_LOADED` → `TOPOLOGY_VALIDATED` → `SCENARIO_READY` → `RUNNING` → `RESULTS_AVAILABLE`.

Errors such as invalid JSON, unsupported graph cycles, missing source/target, policy mismatch, or update inconsistency are displayed in a structured message area. A failed run must not leave stale results presented as if they belong to the current topology.

## 16. Reporting and Output Specification

### 16.1 Output Directory

```text
Reports/
├── Graphs/
│   ├── <run_id>_enterprise_baseline.png
│   ├── <run_id>_enterprise_final.png
│   ├── <run_id>_dominator_baseline.png
│   └── <run_id>_dominator_final.png
├── Runs/
│   ├── <run_id>_summary.csv
│   ├── <run_id>_mutations.csv
│   ├── <run_id>_dominators.csv
│   └── <run_id>_details.json
└── Validation/
    └── <validation_run_id>_summary.txt
```

### 16.2 CSV Files

The frozen CSV v1 column names, exact column order, data types, row-grain definitions, null and Boolean conventions, timestamp and duration formats, and spreadsheet-formula mitigation are normatively specified in [`CSV-EXPORT-FORMAT.md`](CSV-EXPORT-FORMAT.md). The header tuples are implemented in `LatticeBAS.py` and must remain synchronized with that document.

- **Summary CSV:** exactly one record per run; 31 columns.
- **Mutations CSV:** one record per requested policy deletion event; 23 columns. v0.1.0 does not create induced deletion events.
- **Dominators CSV:** one record per reachable vertex per saved snapshot; 12 columns.

The canonical JSON details schema is `Data/Schemas/RunDetails.schema.json`; the contract and top-level semantics are summarized in [`JSON Schema Input Contracts.md`](JSON%20Schema%20Input%20Contracts.md).

### 16.3 JSON Details

The JSON output preserves the complete run metadata, initial and final states, mutation sequence, policy explanation trace, graph identifiers, node/edge status, dominator snapshots, metrics, and output paths. It is intended for structured inspection and reproducibility, not for importing untrusted output as executable configuration.

### 16.4 Graph PNGs

The GUI exports PNGs for the Enterprise Graph and Dominator Tree. At minimum, baseline and final images are saved. Individual mutation snapshots may also be exported, but this should be optional to avoid generating excessive files. Filenames include a stable run identifier and view/state name.

### 16.5 No-Path and Error Reporting

An unreachable target is a valid analytical result. The application exports the run summary and graph image even if no witness path exists. It must not index `path[0]` or `path[-1]` when the path is absent. Validation failures are distinct from valid `UNREACHABLE` simulation outcomes.

## 17. Validation and Test Specification

### 17.1 Validation Principles

The system is not complete merely because the GUI opens or a graph is drawn. Each data structure and algorithm must be checked against explicit semantics. The dynamic dominator engine must be differentially checked against an independent recomputation oracle after each tested deletion.

Test execution status is recorded in the current repository validation output. At the 13 December 2026 development-container run, 46 tests passed with zero failures, errors, or skips. This does not certify GUI operation on the target Windows desktop; that remains a manual verification requirement.

### 17.2 Consolidated Test File

All deterministic test groups live in `Validation.py`, using Python's standard `unittest` framework. The file may define small fixtures and reference helpers, but should not own production simulation code.

### 17.3 Deterministic Test Budget — 44 Contract Tests

| ID range | Group | Target count | Coverage |
|---|---|---:|---|
| G01–G06 | Graph model and DAG validation | 6 | Valid topology, malformed JSON, duplicate IDs, missing endpoint, self-loop, cycle rejection, stable order, run-local edge state |
| P01–P06 | Decision tree and policy semantics | 6 | Entry branches, posture branches, criticality modifier, invalid category, deterministic output, explanation/matched edge classes |
| L01–L11 | Link-Cut Tree | 11 | Singleton, link, cut, rooted LCA, nested tree, sibling LCA, separate components, repeated access, relink after cut, invalid operation rejection |
| D01–D07 | Initial dominator construction | 7 | Linear chain, diamond, multi-predecessor join, nested dominators, source-only graph, unreachable vertices |
| U01–U08 | Decremental dominator updates | 8 | Deletion with alternate predecessor, `idom` change, target disconnect, whole subtree disconnect, boundary edge, sequential deletion, unreachable edge source, no-op/already-disabled deletion |
| E01–E06 | End-to-end application behavior | 6 | Baseline/hardened run, four-family data loading, output schema, no-path/error visualization/report handling |
|  | **Total** | **44** |  |

The table defines the deterministic contract-test coverage. Two additional property/regression tests (R01 and R02) cover exhaustive three-vertex DAG deletion orders and 100 seeded randomized DAGs. The current suite therefore contains 46 tests in total. Each test has an explicit fixture, precondition, operation, and pass/fail criterion.

### 17.4 Independent Fixed-Point Dominator Oracle

The test suite implements a deliberately straightforward reference algorithm that recomputes dominator sets from the graph definition without using the production LCT or the dynamic update routine.

For source \(s\):

\[
Dom(s)=\{s\}
\]

For every other reachable vertex \(v\):

\[
Dom(v)=\{v\}\cup\bigcap_{p\in Pred_r(v)}Dom(p)
\]

The oracle initializes non-source reachable vertices with the set of all reachable vertices and iterates until no dominator set changes. It then derives immediate dominators from the strict-dominator relation. The oracle is intentionally simple and slower; it is test-only.

For every deterministic and randomized mutation state, compare:

1. The production reachable-vertex set.
2. Every vertex's complete dominator set where practical.
3. Every `idom` parent.
4. The selected target's dominator chain.
5. The set of intermediate chokepoints.

### 17.5 Randomized Differential Validation

Initial target:

- 100 fixed-seed DAG instances.
- 300 seeded Link-Cut Tree LCA queries compared against a naive parent-walk oracle.
- Approximately 10–30 vertices per graph.
- Random forward edges generated only from lower to higher topological index.
- A guaranteed source-to-target backbone for the initial state where a reachable-target case is intended.
- Random deletion sequences, including deletions that disconnect a vertex and deletions that preserve alternate reachability.
- Oracle recomputation after every individual deletion.

Use recorded fixed seeds so a failure is reproducible. When a failure occurs, print the seed, edge list, deletion sequence, production `idom` mapping, oracle mapping, and first mutation index where results diverged.

### 17.6 LCT Randomized Reference Testing

Generate valid rooted-tree link/cut operations and compare the LCT's connectivity, roots, parent relationships, and LCA answers against a naive parent-array/tree-traversal reference. Invalid links that create cycles and cuts of represented roots must be rejected without corrupting subsequent valid operations.

### 17.7 End-to-End Regression

All four scenario families (including separate 04A and 04B presets) must run from a fresh topology baseline. The GUI and headless controller must report the same algorithmic result for the same inputs. CSV/JSON output and graph labels must correspond to the selected mutation snapshot.

### 17.8 Performance Evaluation

Performance measurement is secondary to correctness. Compare:

- Initial dominator construction time.
- Incremental update time by mutation and total sequence.
- Full recomputation time using the independent reference or another correct static implementation.
- Number of affected candidates and LCT operations.

Use larger synthetic DAGs than the demo topology for timing comparisons. Repeat runs and report the workload size, edge count, deletion sequence, Python version, OS, and hardware. Do not infer that incremental maintenance is faster on the tiny bundled graph. Do not publish unsupported throughput claims.

## 18. Technical Stack and Tooling

| Technology | Purpose |
|---|---|
| Python 3.14.5 | Sole implementation language and required runtime |
| CustomTkinter | Desktop GUI widgets and dark theme |
| Tkinter | Native file dialogs and Tk integration |
| NetworkX | Graph object/layout assistance for visualization; not algorithmic authority |
| Matplotlib | Interactive graph canvas and PNG export |
| `unittest` | Consolidated deterministic and randomized validation |
| `json`, `csv`, `pathlib`, `dataclasses`, `time`, `collections` | Standard-library data, output, timing, and record support |
| UV | Dependency and environment management |
| Ruff | Linting and formatting |
| ty | Static type checking |
| Visual Studio Code | Development environment |

Core reachability, dominator, and LCT behavior must be implemented in project code. NetworkX must not be used to silently replace the custom dominator-maintenance algorithm.

### 18.1 Dependency Policy

Runtime dependencies should be limited to CustomTkinter, NetworkX, and Matplotlib. Standard-library modules should be preferred for JSON parsing, CSV writing, testing, timing, paths, and typed records. Development tools (Ruff and ty) are configured separately from runtime dependencies where practical. Versions are pinned in `pyproject.toml`/`uv.lock` after a working environment has been verified.

## 19. Error Handling, Reliability, and Security Boundaries

1. JSON input is untrusted data and must be parsed and validated before graph construction.
2. The program must not execute commands, expressions, or code from topology fields.
3. Unknown asset types, transition classes, enum values, and schema versions must be handled explicitly.
4. File selection and output paths must use `pathlib` and native dialogs; the application must not overwrite the selected topology.
5. Each run receives a unique run ID. Existing output files must not be silently overwritten.
6. A failed dynamic update must terminate the run with a clear diagnostic or reconstruct the run from the immutable baseline; it must not present stale or partially corrupted state as valid.
7. The GUI must not freeze for long validation runs. For the one-week POC, a controlled worker thread may run tests/large synthetic tests, but core graph mutations remain serialized and no parallel dynamic update is planned.
8. The application is offline/local for v0.1.0; no network calls or telemetry transmission are required.
9. The app should handle empty path, unreachable target, no policy matches, disabled source, disabled target inputs, and malformed output path without crashing.
10. Historical cases are explanatory references only. Do not ingest victim data, IOCs, or real account identifiers.

## 20. Implementation Plan and Exit Criteria

| Day | Work | Exit criterion |
|---|---|---|
| 1 | Freeze JSON schema, graph model, four scenario families/presets, DAG validation | Bundled and test topologies validate; cycles are rejected |
| 2 | Implement Link-Cut Tree and isolated tests | Deterministic LCT tests and randomized tree-oracle checks pass |
| 3 | Implement initial dominator builder and fixed-point oracle | Initial dominator results agree with oracle across hand-built DAGs |
| 4 | Implement decremental edge-deletion procedure and differential validation | Every tested deletion state matches independent oracle |
| 5 | Implement policy tree, application orchestration, snapshots, CSV/JSON outputs | All scenario presets execute headlessly from fresh baseline |
| 6 | Implement fixed-size GUI, both graph views, pan/zoom, guided demo | Required user interactions work; GUI results match headless results |
| 7 | Regression, randomized differential runs, layout corrections, documentation | No known dominator mismatch; validation results and known limitations recorded |

### Critical-Path Rule

The dynamic dominator algorithm is the primary technical deliverable. If it is not oracle-correct by the end of Day 4, GUI completion does not count as algorithmic completion. A full-recompute result may temporarily support GUI integration, but it must be clearly marked as a reference/fallback and must not be represented as the incremental algorithm.

## 21. Known Limitations and Future Work

### 21.1 v0.1.0 Limitations

- The graph must be a DAG; arbitrary cycles are rejected.
- One source and one target are selected per run.
- Only edge deletions are supported during a run.
- The model is an abstraction of access or exposure transitions, not a packet-level network representation.
- Dominators identify unavoidable vertices but do not enumerate all routes or rank them by likelihood/cost.
- The witness path is illustrative only.
- The input graph and policies are synthetic and manually curated.
- The tool does not validate that a modeled transition is exploitable or actually configured in a real environment.
- The tool does not test detection/prevention controls against live systems.

### 21.2 Future Extensions (Not v0.1.0 Commitments)

- General reducible flowgraphs with cycles/back edges.
- Fully dynamic edge insertion and deletion.
- Low-high orders and stronger path-certificate analysis.
- Multiple sources or multi-target analysis.
- Alternate path and vertex-disjoint path analysis.
- Offline import from sanitized asset inventories/IaC exports.
- Scenario comparison and control-placement recommendations.
- Larger synthetic graph benchmark suite.
- Optional integration with read-only security-control inventories, subject to safety, authorization, and validation requirements.

## 22. References

### 22.1 Dynamic Graph and Algorithm References

**[A-1]** G. Ramalingam and T. Reps, “An Incremental Algorithm for Maintaining the Dominator Tree of a Reducible Flowgraph,” *Proceedings of POPL '94*, 1994. DOI: [10.1145/174675.177905](https://doi.org/10.1145/174675.177905). [Microsoft Research publication page](https://www.microsoft.com/en-us/research/publication/incremental-algorithm-maintaining-dominator-tree-reducible-flowgraph/) · [IBM Research publication page](https://research.ibm.com/publications/incremental-algorithm-for-maintaining-the-dominator-tree-of-a-reducible-flowgraph).

**[A-2]** D. D. Sleator and R. E. Tarjan, “A Data Structure for Dynamic Trees,” *Journal of Computer and System Sciences*, vol. 26, no. 3, 1983, pp. 362–391. DOI: [10.1016/0022-0000(83)90006-5](https://doi.org/10.1016/0022-0000(83)90006-5).

**[A-3]** L. Georgiadis, K. Giannis, G. F. Italiano, A. Karanasiou, and L. Laura, “Dynamic Dominators and Low-High Orders in DAGs,” *ESA 2019*, LIPIcs, vol. 144, Article 50, 2019. DOI: [10.4230/LIPIcs.ESA.2019.50](https://doi.org/10.4230/LIPIcs.ESA.2019.50). [Dagstuhl publication](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.ESA.2019.50).

### 22.2 Incident and Threat-Research References

**[I-1]** P. Arntz, “Hackers leak data linked to Visa, Mastercard, and JPMorgan customers,” *Malwarebytes*, 20 November 2026. [Article](https://www.malwarebytes.com/blog/data-breaches/2026/11/hackers-leak-data-linked-to-visa-mastercard-and-jpmorgan-customers).

**[I-2]** “What the JPMorgan Chase, Visa, and Mastercard Vendor Breach Teaches Us About Third-Party Risk,” *SecurityScorecard*, 24 November 2026. [Article](https://securityscorecard.com/blog/what-the-jpmorgan-chase-visa-and-mastercard-vendor-breach-teaches-us-about-third-party-risk/).

**[I-3]** Z. Morrow, S. Johnstone, and B. Read, “Trusted by Default: Qubole Cross-Account Access Abused in the Wild,” *Wiz*, 9 November 2026. [Article](https://www.wiz.io/blog/qubole-cross-account-access-abused-in-the-wild).

**[I-4]** N. Anand and A. J. Vicens, “JPMorgan, Visa, Mastercard say third-party vendors targeted in cyberattack,” *Reuters*, 19 November 2026 (updated 20 November 2026). [Article](https://www.reuters.com/legal/government/jpmorgan-says-third-party-vendors-targeted-cyberattack-2026-11-19/).

**[II-1]** S. Fadilpašić, “Thousands of Visa and Mastercard payment cards and CVVs stolen after hackers launch inexpensive AI-enabled cyberattacks,” *TechRadar Pro*, 3 December 2026. [Article](https://www.techradar.com/pro/security/thousands-of-visa-and-mastercard-payment-cards-and-cvvs-stolen-after-hackers-launch-inexpensive-ai-enabled-cyberattacks).

**[II-2]** Cloudflare, *2026 Cloudflare Threat Report: How Adversaries Are Weaponizing the Internet*, 2026. [Report PDF](https://cf-assets.www.cloudflare.com/slt3lc6tev37/sWDBUMNVtEJB9ZFLt1dUU/8d69e92de2edfb3bf59e7d21d57e7e1a/Cloudflare-2026-threat-report.pdf).

**[III-1]** R. Mehra, C. Roseborough, A. Sarkar, and H. Deshpande, “How Cloudflare addressed a cross-tenant data exposure vulnerability in Containers,” *Cloudflare Blog*, 24 September 2026. [Article](https://blog.cloudflare.com/containers-cross-tenant-vulnerability/).

**[III-2]** S. Pulla, M. Schwarzl, and Trishna, “Vulnerability transparency: strengthening security through responsible disclosure,” *Cloudflare Blog*, 16 May 2025. [Article](https://blog.cloudflare.com/vulnerability-transparency-strengthening-security-through-responsible/).

**[IV-1]** Cybersecurity and Infrastructure Security Agency, “AA20-352A: Advanced Persistent Threat Compromise of Government Agencies, Critical Infrastructure, and Private Sector Organizations,” 17 December 2020. [Alert](https://www.cisa.gov/news-events/cybersecurity-advisories/aa20-352a).

**[IV-2]** FireEye Threat Research / Mandiant, “Highly Evasive Attacker Leverages SolarWinds Supply Chain to Compromise Multiple Global Victims With SUNBURST Backdoor,” 13 December 2020. [Technical report](https://cloud.google.com/blog/topics/threat-intelligence/evasive-attacker-leverages-solarwinds-supply-chain-compromises-with-sunburst-backdoor).

**[V-1]** CISA and FBI, “AA21-131A: DarkSide Ransomware: Best Practices for Preventing Business Disruption from Ransomware Attacks,” 11 May 2021. [Joint advisory](https://www.cisa.gov/news-events/cybersecurity-advisories/aa21-131a).

**[V-2]** U.S. Senate Committee on Homeland Security and Governmental Affairs, “Threats to Critical Infrastructure: Examining the Colonial Pipeline Cyberattack,” hearing, 8 June 2021. [Hearing record](https://www.govinfo.gov/content/pkg/CHRG-117shrg46569/html/CHRG-117shrg46569.htm).

**[V-3]** U.S. House Committee on Homeland Security, “Cyber Threats in the Pipeline: Using Lessons from the Colonial Ransomware Attack to Defend Critical Infrastructure,” hearing, 9 June 2021. [Hearing record](https://www.govinfo.gov/content/pkg/CHRG-117hhrg45085/html/CHRG-117hhrg45085.htm).

### 22.3 Repository-Documentation Conventions

The repository layout and README organization are aligned with the author's existing project conventions visible in [WinTask](https://github.com/Muhammad2775/WinTask), [RouteGuard](https://github.com/Muhammad2775/RouteGuard), and [Secure-Json-Command-Server](https://github.com/Muhammad2775/Secure-Json-Command-Server): a single clear entry point, subsystem-specific responsibilities, explicit dependency direction, a consolidated validation description, documented limitations, and a repository structure that explains each file's responsibility.

---

**End of LatticeBAS Design & Specification Document v0.1.0**
