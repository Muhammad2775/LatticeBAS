# Synthetic Scenario and Access-Transition Assumptions

**Applies to:** LatticeBAS v0.1.0 bundled topology  
**Evidence status:** Explicit synthetic modeling assumptions; not observed enterprise configuration or forensic reconstruction.

## 1. Interpretation rules

An edge means that the source asset is assumed to possess an authenticated, authorized, or otherwise modeled capability to reach the destination asset or access state. It does **not** mean that the two assets merely have IP connectivity. Nor does it establish a vulnerability, successful exploitation, credential compromise, or real-world path.

All transitions below are intentionally synthetic. Their purpose is to make model assumptions inspectable and testable. A scenario's incident references motivate the *type* of trust or access relationship being studied; they do not prove that any specific edge existed in the referenced incident.

A defensive action in v0.1.0 means disabling the selected transition classes in this simulation. It is not a command that changes a real firewall, IAM policy, endpoint, network, or cloud service.

## 2. Scenario mappings

| Preset | Entry / source | Target | Access assumptions under examination | Defensive interpretation |
|---|---|---|---|---|
| `S01_VENDOR_TRUST` | Third-party / `vendor_endpoint` | `customer_data_store` | Vendor integration identity, cross-account role, secrets access, identity-provider paths | Reduce vendor scope, remove dormant integrations, restrict secrets and cross-account trust |
| `S02_PAYMENT_SERVICE` | Payment service / `exposed_payment_service` | `payment_card_data_store` | Payment API service identity, application/orchestrator calls, service secrets, payment-data access | Segment the exposed service, constrain service-to-service privileges, protect payment-data interfaces |
| `S03_TENANT_ISOLATION` | Tenant workload / `tenant_workload` | `customer_data_store` | Tenant-scoped host access, shared-storage access, platform-management boundary | Enforce tenant isolation and restrict tenant-to-management/storage transitions |
| `S04A_SOLARWINDS_BUILD` | Build management / `build_agent` | `backup_control_server` | Source-control access, artifact publishing, repository-to-management and identity trust, privileged administration | Constrain build identities, artifact provenance and deployment privileges |
| `S04B_COLONIAL_LEGACY_VPN` | Legacy remote access / `legacy_vpn_gateway` | `backup_control_server` | Legacy remote-access session, corporate/admin access, management and backup service identities | Remove stale remote access and constrain IT-to-management/backup trust |

These presets share one topology. They are not five disconnected or independently asserted real-world networks. Each selects a source and target within that shared synthetic DAG.

## 3. Transition-level assumptions

Each description in `Data/EnterpriseDAG.json` begins with `Synthetic assumption:` or `Synthetic decoy transition:`. The following table provides the reviewable edge-to-edge mapping.

| Edge | Source → destination | Transition class | Modeled access assumption |
|---|---|---|---|
| `E001` | `vendor_endpoint` → `vendor_integration_gateway` | `vendor_dormant_trust` | Synthetic assumption: the vendor endpoint has a configured integration identity that can initiate an authenticated session to the vendor integration gateway. |
| `E002` | `exposed_payment_service` → `payment_api_gateway` | `payment_api_access` | Synthetic assumption: the exposed payment service is permitted to invoke the internal payment API gateway through an application identity. |
| `E003` | `tenant_workload` → `tenant_host` | `tenant_host_access` | Synthetic assumption: the tenant workload can invoke services on its assigned compute host under a tenant-scoped identity. |
| `E004` | `build_agent` → `source_control_service` | `build_source_access` | Synthetic assumption: the build agent can read the configured source-control project using a scoped build identity. |
| `E005` | `build_agent` → `artifact_repository` | `build_artifact_publish` | Synthetic assumption: the build agent holds a publish identity that can write build outputs to the artifact repository. |
| `E006` | `legacy_vpn_gateway` → `corporate_access_gateway` | `legacy_vpn_internal_access` | Synthetic assumption: the legacy VPN profile grants a session into the modeled corporate access gateway after authentication. |
| `E007` | `legacy_vpn_gateway` → `admin_jump_host` | `legacy_vpn_admin_access` | Synthetic assumption: the legacy VPN profile also retains a separately configured route to the administrative jump host. |
| `E008` | `vendor_integration_gateway` → `secrets_broker` | `vendor_secrets_access` | Synthetic assumption: the vendor integration role can request selected secrets from the secrets broker; scope is deliberately modeled as over-privileged. |
| `E009` | `vendor_integration_gateway` → `identity_provider` | `vendor_cross_account_role` | Synthetic assumption: the vendor integration role can assume a customer-created cross-account identity role at the identity provider. |
| `E010` | `vendor_integration_gateway` → `decoy_integration_host` | `vendor_decoy_route` | Synthetic decoy transition: the vendor gateway can reach a decoy host so the GUI can distinguish deception assets from production assets. |
| `E011` | `payment_api_gateway` → `application_service` | `payment_api_to_application` | Synthetic assumption: the payment API gateway can invoke the internal application tier using a service identity. |
| `E012` | `payment_api_gateway` → `payment_orchestrator` | `payment_api_to_orchestrator` | Synthetic assumption: the payment API gateway can invoke the payment orchestrator through a separate service identity. |
| `E013` | `payment_api_gateway` → `secrets_broker` | `payment_api_to_secrets` | Synthetic assumption: the payment API gateway has a configured secrets-broker access path for payment-service credentials. |
| `E014` | `tenant_host` → `shared_storage_pool` | `tenant_shared_storage_access` | Synthetic assumption: workloads on the tenant host can access a shared storage pool because of the modeled storage attachment and authorization. |
| `E015` | `tenant_host` → `management_server` | `tenant_management_boundary` | Synthetic assumption: the tenant host can invoke a platform-management boundary due to an overly broad management-plane permission. |
| `E016` | `tenant_host` → `decoy_integration_host` | `tenant_decoy_route` | Synthetic decoy transition: the tenant host can reach a decoy integration asset; this is not a production dependency. |
| `E017` | `source_control_service` → `artifact_repository` | `source_to_artifact_trust` | Synthetic assumption: the source-control service can publish or hand off a build artifact to the artifact repository. |
| `E018` | `artifact_repository` → `management_server` | `artifact_to_management_trust` | Synthetic assumption: a published artifact or repository automation identity can invoke the management server deployment interface. |
| `E019` | `artifact_repository` → `identity_provider` | `artifact_to_identity_trust` | Synthetic assumption: a build/repository service identity retains access to an identity-provider integration used by deployment automation. |
| `E020` | `corporate_access_gateway` → `application_service` | `corporate_to_application` | Synthetic assumption: the corporate access gateway permits authenticated users to invoke the internal application tier. |
| `E021` | `corporate_access_gateway` → `admin_jump_host` | `corporate_to_admin_jump` | Synthetic assumption: the corporate access gateway permits a privileged subset of sessions to reach the administrative jump host. |
| `E022` | `corporate_access_gateway` → `secrets_broker` | `corporate_to_secrets` | Synthetic assumption: an authenticated corporate session can request selected secrets from the secrets broker. |
| `E023` | `application_service` → `payment_orchestrator` | `application_to_payment` | Synthetic assumption: the application service holds a service identity accepted by the payment orchestrator. |
| `E024` | `application_service` → `secrets_broker` | `application_to_secrets` | Synthetic assumption: the application service can request its configured runtime secrets from the secrets broker. |
| `E025` | `payment_orchestrator` → `payment_card_data_store` | `payment_to_card_data` | Synthetic assumption: the payment orchestrator can write or query the payment-card data store using its service identity. |
| `E026` | `payment_orchestrator` → `customer_data_store` | `payment_to_customer_data` | Synthetic assumption: the payment orchestrator can access the customer-data store for the modeled payment workflow. |
| `E027` | `shared_storage_pool` → `customer_data_store` | `shared_storage_to_customer_data` | Synthetic assumption: the shared storage pool has a data-access mapping to the customer-data store; this abstracts an exposure boundary, not block-level behavior. |
| `E028` | `shared_storage_pool` → `secrets_broker` | `shared_storage_to_secrets` | Synthetic assumption: the shared storage service identity can retrieve a restricted secret set from the secrets broker. |
| `E029` | `artifact_repository` → `admin_jump_host` | `artifact_to_admin_boundary` | Synthetic assumption: the artifact repository has a deployment trust binding that permits reaching the administrative boundary; this is intentionally high-risk. |
| `E030` | `admin_jump_host` → `management_server` | `admin_to_management` | Synthetic assumption: an authenticated administrative jump-host session can invoke management-server interfaces. |
| `E031` | `admin_jump_host` → `identity_provider` | `admin_to_identity` | Synthetic assumption: the administrative jump host can request privileged identity-provider operations under an admin identity. |
| `E032` | `management_server` → `identity_provider` | `management_to_identity` | Synthetic assumption: the management server has a machine identity accepted by the identity provider for management operations. |
| `E033` | `management_server` → `backup_control_server` | `management_to_backup` | Synthetic assumption: the management server can invoke backup-control operations under a dedicated service identity. |
| `E034` | `secrets_broker` → `customer_data_store` | `secrets_to_customer_data` | Synthetic assumption: the secrets broker can return a credential or token that grants the modeled customer-data-store access. |
| `E035` | `secrets_broker` → `payment_card_data_store` | `secrets_to_payment_data` | Synthetic assumption: the secrets broker can return a credential or token accepted by the payment-card data store. |
| `E036` | `identity_provider` → `backup_control_server` | `identity_to_backup` | Synthetic assumption: the identity provider can authorize a privileged identity session to the backup-control server. |
| `E037` | `identity_provider` → `customer_data_store` | `identity_to_customer_data` | Synthetic assumption: the identity provider can authorize a data-access session to the customer-data store. |

## 4. Policy-to-transition mapping

The decision tree returns **transition classes**, not edge IDs. `LatticeBAS.py` resolves each class against currently enabled transitions in the loaded topology and records the resulting edge IDs. Classes that have no matching enabled edge are reported as unmatched; they are not silently treated as applied controls.

| Entry category | Weak posture | Standard posture | Hardened posture |
|---|---|---|---|
| Third-party | `vendor_dormant_trust` | Weak + `vendor_cross_account_role` | Standard + `vendor_secrets_access`, `vendor_decoy_route` |
| Payment service | `payment_api_to_application` | Weak + `payment_api_to_orchestrator`, `payment_api_to_secrets` | Standard + `application_to_payment`, `payment_to_card_data`, `payment_to_customer_data` |
| Tenant workload | `tenant_host_access` | Weak + `tenant_management_boundary` | Standard + `tenant_shared_storage_access`, `tenant_decoy_route` |
| Build management | `build_artifact_publish` | Weak + `source_to_artifact_trust`, `artifact_to_management_trust` | Standard + `artifact_to_identity_trust`, `artifact_to_admin_boundary`, `admin_to_management` |
| Legacy remote access | `legacy_vpn_internal_access` | Weak + `legacy_vpn_admin_access`, `corporate_to_admin_jump` | Standard + `corporate_to_application`, `corporate_to_secrets`, `admin_to_management` |

Target criticality is an additional modifier:

- `business`: no additional classes.
- `high`: add `vendor_secrets_access`, `payment_api_to_secrets`, and `corporate_to_secrets`.
- `critical`: add the `high` classes plus `admin_to_identity`, `management_to_identity`, `management_to_backup`, `identity_to_backup`, `identity_to_customer_data`, `secrets_to_customer_data`, and `secrets_to_payment_data`.

These are policy-design choices for the POC. They are deterministic and inspectable, but they are not calibrated risk scores or recommendations automatically suitable for a real enterprise. A class may be irrelevant to a selected scenario or absent from a custom topology; the run report must preserve that fact.

## 5. Evidence and review checklist

Before interpreting a modeled chokepoint as security-significant, a reviewer should ask:

1. Does the source actually possess the assumed identity, credential, permission, or service authorization?
2. Is the destination an asset/service boundary that can be reached under that identity?
3. Are the prerequisite authentication, authorization, network policy, and segmentation assumptions stated?
4. Are alternative access mechanisms or out-of-band administrative routes omitted from the synthetic topology?
5. Does the defensive restriction disable only the modeled relationship, and is that effect semantically justified?
6. Is the dominator described as mandatory **within this topology**, rather than as a confirmed vulnerability or universally critical asset?

For a real deployment study, these assumptions would need validation from authorized architecture diagrams, IAM/role policies, firewall and service-mesh rules, application configuration, asset ownership, and interviews with system owners. LatticeBAS v0.1.0 does not collect or validate those live sources.
