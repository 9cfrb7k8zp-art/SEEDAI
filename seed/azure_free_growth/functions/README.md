# SEED Azure Functions — growth learning

The Python Event Grid function is in SeedGrowthIngest/function_app.py.

It accepts versioned SEED CloudEvents, records trace and identity metadata in Cosmos DB, and creates a proposed learning candidate only for seed.learning.signal.v1 events that contain a lesson_candidate.

Safety properties:
- Uses DefaultAzureCredential and the Function App's system-assigned managed identity.
- Requires Cosmos DB data-plane role assignment scoped to the seed_ops database.
- Removes common credential fields recursively before storing event payloads.
- Does not execute model changes, alter prompts, update model weights, approve learning, deploy code, or restart services.
- The Main3/SEED server owner-governance chain remains authoritative.

Deployment dependency:
Azure Functions requires a host Storage account. The execution free grant does not include that Storage account. The package therefore does not create a Storage account. Use infra/function-app-existing-storage.bicep only after confirming an existing account and confirming the subscription is eligible for the Consumption free grant. Do not deploy it if that check is unresolved.

The Function App's event subscription uses the Event Grid topic and the function name seed_growth_ingest.
