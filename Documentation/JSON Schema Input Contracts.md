# LatticeBAS JSON Input Contracts — v1

This document freezes the two user-facing JSON input formats and the canonical JSON run-output format for LatticeBAS v0.1.0. All machine-readable contracts use JSON Schema Draft 2020-12. Input and output schemas are in `Data/Schemas/`.

## 1. Enterprise topology — `Data/EnterpriseDAG.json`

The top-level object contains:

| Field | Type | Required | Rule |
|---|---|---:|---|
| `schema_version` | integer | Yes | Exactly `1` |
| `topology_id` | string | Yes | Lowercase slug, 3–64 characters |
| `name` | string | Yes | 1–120 characters |
| `description` | string | Yes | At most 500 characters |
| `assets` | array | Yes | At least one asset |
| `transitions` | array | Yes | May be empty, though useful analysis generally requires edges |

Each asset contains `asset_id`, `label`, `asset_type`, `network_zone`, `criticality`, `is_decoy`, and `description`. Asset IDs are unique, lowercase snake_case identifiers. Asset criticality is one of `low`, `medium`, `high`, or `critical`. `network_zone` is one of `third_party`, `dmz`, `tenant`, `engineering`, `remote_access`, `corporate`, `restricted`, `management`, or `deception`.

Each transition contains `edge_id`, `source`, `destination`, `transition_class`, `enabled`, and `description`. Edge IDs are unique; source/destination must reference existing assets; self-loops and repeated ordered endpoint pairs are forbidden. `enabled` is a JSON Boolean, not a string or integer.

**Graph semantics:** An edge represents one directed, modeled access/exposure transition. It does not represent a physical cable, packet route, or proof of exploitability. The complete declared graph MUST be a DAG, including transitions whose initial `enabled` value is `false`. Runtime changes only delete active transitions.

## 2. Scenario catalog — `Data/Scenarios.json`

The top-level object contains `schema_version` (exactly `1`), `topology_id`, and a `scenarios` array. Its `topology_id` must equal the topology file's `topology_id`.

Each scenario contains:

| Field | Type | Allowed values / meaning |
|---|---|---|
| `scenario_id` | string | Unique stable ID such as `S01_VENDOR_TRUST` |
| `family_id` | string | Family grouping, e.g. `F04_PRIVILEGED_INFRASTRUCTURE` |
| `name` | string | Display name |
| `entry_category` | enum | `third_party`, `payment_service`, `tenant_workload`, `build_management`, `legacy_remote_access` |
| `default_source_asset_id` | string | Existing topology asset ID |
| `default_target_asset_id` | string | Existing topology asset ID |
| `default_defense_posture` | enum | `weak`, `standard`, `hardened` |
| `default_target_criticality` | enum | `business`, `high`, `critical` |
| `incident_references` | string array | Reference keys used in project documentation |
| `description` | string | Scenario assumptions and scope |

The catalog intentionally contains five presets across four families: S01, S02, S03, S04A (SolarWinds-inspired), and S04B (Colonial legacy-VPN-inspired). The two S04 presets must remain distinct; their real-world histories must not be conflated.

## 3. Cross-file validation

JSON Schema validates the shape and primitive types. Application-level validation additionally MUST ensure:

1. The scenario catalog and topology use the same `topology_id`.
2. Scenario IDs are unique.
3. Every scenario source and target exists in `assets`.
4. Source and target are different for bundled presets.
5. Every topology asset and transition ID is unique.
6. Every transition endpoint exists.
7. Every ordered `(source, destination)` pair is unique.
8. The complete graph is acyclic.
9. The graph's asset and transition counts are within the configured POC data limits (the bundled target is 20–22 assets and 32–42 edges; user-selected files may be permitted to exceed this after explicit validation).

The schemas are normative input contracts. The application should implement the corresponding validation in `GraphModel.py`; it does not need a runtime `jsonschema` dependency.

## 4. Canonical run details output — `Reports/Runs/<run_id>_details.json`

The lossless run record is validated against [`Data/Schemas/RunDetails.schema.json`](../Data/Schemas/RunDetails.schema.json). Its top-level fields are exactly:

- `schema_version`, `run_id`, `created_at_utc`, `application_version`
- `topology`: identity and asset/transition counts
- `scenario`: preset/family identifiers, entry category, posture, target criticality, source and target
- `policy`: generated policy, blocked classes, decision trace, matched edges, and unmatched classes
- `run_status`: `completed`, `failed`, or `cancelled`
- `baseline`: the baseline graph/dominator snapshot
- `mutations`: ordered policy-requested deletion events (v0.1.0 does not emit induced deletions)
- `snapshots`: baseline plus each resulting mutation snapshot; each snapshot records its active transition IDs so historical Enterprise Graph views are reproducible
- `analysis`: target status, target dominator chain, intermediate chokepoints, and optional witness path
- `metrics`: aggregate values corresponding to the summary CSV and total LCT operation counters
- `artifacts`: generated CSV/JSON and graph-image paths
- `diagnostics`: non-fatal or fatal run messages

`details.json` must be strict JSON (no NaN/Infinity values) and must use the same `run_id` as the three CSV files. It is the canonical record; the normalized CSV files are projections designed for tabular inspection.
