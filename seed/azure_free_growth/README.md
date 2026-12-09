# SEED Free-Growth Azure Architecture

Status: local implementation package prepared; Azure provisioning is blocked pending a valid Azure subscription/tenant sign-in. No Azure resources were created by this package.

## Owner-approved design

- One SEED Main Static Web App is the central dashboard/control surface.
- The existing SEED server and Main3 remain authoritative for identity, Qbit routing, owner approvals, runtime leases, and action execution.
- One Cosmos DB free-tier account per eligible Azure subscription is the persistent Eden data plane.
- One shared-throughput database, seed_ops, is the first Eden. Each model, worker, container app, and physical node receives its own immutable eden_id / model_id / node_id records inside that account.
- Event Grid is the swarm event router. It is not the permanent event store.
- Azure Functions evaluate incoming growth events and create learning proposals. They do not rewrite model weights, production configuration, Main3 authority, or deployment state.
- One Container Apps environment hosts independent, scale-to-zero model adapter apps. Each app gets its own system-assigned identity and only database-level data permissions.
- The owner input is recorded as a first-class governance event and influences priority, learning objectives, and approvals. It never bypasses existing authorization gates.

## Free-tier boundaries

| Service | Free allowance / constraint | SEED rule |
|---|---|---|
| Cosmos DB | 1,000 RU/s and 25 GB for the lifetime of one free-tier account per subscription | One account, one shared database at 1,000 RU/s, 15 logical containers. Do not create extra accounts expecting extra free capacity. |
| Static Web Apps | Free plan: 100 GB bandwidth per subscription; 0.5 GB total storage across environments; no SLA | One dashboard only. It is not the persistent data store. Cosmos holds persistent state. |
| Container Apps | Per subscription/month: 180,000 vCPU-seconds, 360,000 GiB-seconds, 2 million HTTP requests | All model apps share one allowance. Scale to zero; minimum replicas 0; maximum replicas 1 initially. |
| Event Grid Basic | 100,000 operations/month | Publish compact CloudEvents; persist important events to Cosmos. |
| Azure Functions Consumption | 1 million executions and 400,000 GB-s/month on eligible paid consumption subscriptions | Function usage is not the only cost. Its required Storage account is billed separately. Reuse a verified existing Storage account or stop before provisioning. |

The Azure Functions free grant is not a blanket promise that every subscription type and every associated resource is free. The storage account required by a Function App is not included in the execution grant. Container Apps allowances are shared across all apps in the subscription, not multiplied per model. Static Web Apps Free has no SLA; persistent data belongs in Cosmos, not in the website deployment.

## Eden data model

The first database is seed_ops. Its containers use shared database throughput and stay below Cosmos DB's 25-container shared-throughput limit.

1. eden_registry — Eden identities, parent/child lineage, owner and lifecycle.
2. model_registry — model identity, provider, version, endpoint reference, capability and status.
3. agent_registry — agent identity, role, owner, node, lease and operating status.
4. container_registry — Container App identity, image digest, revision, model binding and health.
5. growth_events — normalized growth and swarm events, partitioned by model.
6. learning_candidates — proposed lessons and evidence; approval required.
7. learning_approvals — owner/authorized review decisions and audit trail.
8. resource_ledger — RU, CPU, memory, storage, request and quota observations.
9. capital_ledger — estimated/actual spend, free-grant consumption, alerts and owner limits.
10. pipeline_runs — pipeline, commit, test and artifact lineage.
11. deployment_records — approved deployment proposals and outcomes.
12. event_archive — durable event archive by node.
13. telemetry_archive — bounded telemetry retention by node.
14. owner_inputs — owner directives, priority, classification and approval references.
15. health_snapshots — model, agent, container and node health.

Event and telemetry containers have TTL retention. Registry, owner input, approval and ledger records do not expire by default. The TTL settings are starting values and should be reviewed against actual data classification and retention requirements.

## Swarm and trace contract

Every event should include:

- event_id, event_type, event_version, occurred_at
- trace_id, correlation_id, parent_event_id
- eden_id, node_id, agent_id, model_id, container_app_id
- pipeline_run_id or session_id when applicable
- source, status, resource_usage, and a redacted data payload

Event Grid routes events to the learning Function. The Function writes durable records to Cosmos and creates candidate lessons for review. The SEED server remains the trusted API boundary. The Static Web App never receives Cosmos keys or direct database credentials.

## Learning and owner authority

- Learning input is evidence: tests, runtime outcomes, telemetry summaries, model evaluations, and owner directives.
- Functions normalize, deduplicate, score, and store candidate lessons.
- Candidate lessons have status=proposed, approval_required=true, and model_changes_applied=false.
- The owner or authorized SEED governance process approves promotion.
- Pipeline and deployment actions remain manual until separately approved.
- A failed or unavailable Azure service must not block Main3 startup, Qbit delivery, owner-PC operation, or local learning queues.

## Model Container Apps

The reusable infra/model-app.bicep module creates one small adapter/worker app per model record. It does not provision LLM weights or promise free hosted inference. Model images must already exist in a public registry or another registry whose cost has been reviewed. Each app starts with 0.25 vCPU / 0.5 GiB, zero minimum replicas, and one maximum replica. The allowance is shared across the subscription.

Full model inference, GPU workloads, continuously running replicas, private endpoints, NAT gateways, dedicated registries, and large-scale logging are outside this free-only baseline.

## Function hosting gate

The Event Grid learning function is in functions/SeedGrowthIngest. It uses a system-assigned managed identity for Cosmos data-plane access. A Function App also requires a host Storage account. The Bicep package intentionally does not create a new Storage account. Before enabling the Function App, identify an existing Storage account and verify its actual price/usage, or obtain separate approval for any non-free storage cost.

## Deployment and safety gates

1. Sign in to the correct Azure tenant and verify the actual subscription through the Azure management plane.
2. Confirm the Cosmos free-tier option is available before creating the account. Free tier must be enabled at account creation.
3. Confirm the Static Web Apps Free plan, Event Grid Basic allowance, and Container Apps Consumption grants in the target subscription/region.
4. Review any Storage, network, log, registry, DNS, bandwidth, or data-transfer charges. Do not assume these are included.
5. Deploy the infrastructure template only after the zero-cost preflight passes.
6. Deploy the Function package only after the existing Storage account and managed identity are verified.
7. Add one model Container App at a time, using a pinned image digest and scale-to-zero.
8. Verify events, Cosmos writes, identity scoping, quotas and cost metrics before adding more model apps.

Azure budgets and alerts are notifications, not hard spending caps. This design therefore avoids provisioning known billable extras and keeps all cloud deployment manual.

## Current blockers and pipeline status

- Azure CLI has a cached Visual Studio Professional subscription record, but the ARM request returned AADSTS90002 / invalid_tenant for its cached tenant. This is not a verified deployable subscription. The CLI default was restored to the previous tenant-level context.
- No Azure resources were provisioned.
- Existing Azure DevOps pipeline 3, SEED Agent Validation, currently reports succeeded on integration/afm-qos-lineage-2026-11-19. Its existing read-only baseline YAML is preserved.
- A separate manual-only validation pipeline is supplied at .azure-pipelines/seed-free-growth-validation.yml. It performs local template/code checks only; it does not deploy Azure resources.
- The SEED repository has extensive pre-existing local modifications and untracked files. Nothing was staged, committed, pushed, or overwritten. The new files are local additions awaiting review and a clean, scoped commit.

## References

- Cosmos DB lifetime free tier: https://learn.microsoft.com/azure/cosmos-db/free-tier
- Azure Functions pricing: https://learn.microsoft.com/azure/azure-functions/pricing
- Static Web Apps quotas: https://learn.microsoft.com/azure/static-web-apps/quotas
- Container Apps billing: https://learn.microsoft.com/azure/container-apps/billing
- Event Grid pricing: https://azure.microsoft.com/pricing/details/event-grid/


## Deployment order after subscription access is restored

1. Run infra/main.bicep once to create the free-tier Cosmos account, seed_ops database and 15 containers, Event Grid Basic topic, one Static Web App Free resource, and one Container Apps Consumption environment.
2. Deploy the Static Web App contents from the web folder. Configure web/config.js with the approved SEED server API origin; never place secrets in this file.
3. Confirm an existing Storage account and eligible Functions Consumption billing before running infra/function-app-existing-storage.bicep. This module reuses that Storage account; it does not create one.
4. Publish the Python Function package to the Function App.
5. Only after the function seed_growth_ingest exists, run infra/event-subscription.bicep to connect Event Grid to that function.
6. For each reviewed remote model adapter, run infra/model-app.bicep separately with a pinned public image and a secure pipeline parameter for seedGatewayHmacSecret. The image must validate the SEED gateway HMAC before accepting requests. Do not deploy an image without that authentication behavior.
7. Register local-only models such as Qwen as owner-PC nodes; do not move model weights to Azure merely to create a cloud container.

The base template deliberately creates no per-model apps by default. The model catalog is illustrative; each adapter requires a reviewed image, endpoint contract, secret binding, and cost check.


## Pipeline routing correction

Both the existing SEED Agent Validation YAML and the new free-growth validation YAML now explicitly select the self-hosted Azure DevOps pool named Default. This prevents accidental selection of the Microsoft-hosted Azure Pipelines pool and keeps validation on the registered owner-PC agent. Both pipelines remain manual-only; the free-growth pipeline performs validation only and contains no deployment task.

A manual run started during diagnosis was canceled after its run metadata showed the Hosted queue. The prior successful run remains the last completed baseline until the corrected YAML is committed and a new self-hosted run completes.
