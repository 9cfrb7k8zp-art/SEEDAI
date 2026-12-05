# SEED Eden API contract

The dashboard must use a dedicated authenticated SEED Eden API. Do not expose the existing node token, owner token, Cosmos key, Event Grid key, or Function key to browser JavaScript.

The existing SEED-GATEWAY/2 service at /v1/gateway is a node-targeted package staging channel. It is not the dashboard data API and should not be repurposed for browser access.

## Read endpoints

- GET /api/eden/summary
  - eden_count
  - model_count
  - event_count
  - learning_proposals_pending
  - cosmos_storage_gb
  - cosmos_storage_percent
  - cosmos_ru_limit
  - container_apps_status
  - month_to_date_cost
- GET /api/eden/models
  - items[] with model_id, eden_id, container_app_id, health, last_event_at
- GET /api/eden/events?limit=20
  - items[] with event_type, model_id, occurred_at, trace_id

## Owner input endpoint

- POST /api/eden/owner-inputs
  - owner identity is derived from the authenticated server session, never accepted from a caller-supplied owner_id
  - body includes directive, priority, classification, and requested outcome
  - server writes an immutable owner_inputs record and emits a seed.owner.directive.v1 event
  - owner input receives the governance priority defined by SEED policy
  - secrets and unrelated personal data must be excluded from event payloads

## Security requirements

- Browser authentication terminates at the SEED server/API.
- Use secure, HttpOnly, SameSite cookies or a short-lived scoped access token; never embed long-lived node or owner tokens in the static site.
- Enforce CSRF protection for owner-input writes.
- Apply strict CORS to the deployed Static Web App origin.
- Require authorization on every endpoint; read-only endpoints still require an authenticated session.
- The API uses a server-side managed identity or a scoped Entra workload identity for Cosmos data access.
- Model adapters authenticate server-to-server requests using the approved HMAC contract and reject unsigned or replayed requests.
- Assign correlation_id and trace_id at ingress and preserve them through Event Grid, Functions, Cosmos, and model workers.
- Return redacted operational summaries, not raw prompts, credentials, private keys, or unrestricted telemetry.

## Implementation status

This contract is prepared, but no dashboard API route was added to the existing gateway. The existing gateway's current route is intentionally limited to authenticated package/node operations. Integrate these routes in a separate Eden API service after reviewing the actual server deployment target and auth/session source.
