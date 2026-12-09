import logging
import os
import uuid
from datetime import datetime, timezone
from functools import lru_cache

import azure.functions as func
from azure.cosmos import CosmosClient
from azure.identity import DefaultAzureCredential

app = func.FunctionApp()


@lru_cache(maxsize=1)
def _cosmos_client():
    endpoint = os.environ["COSMOS_ENDPOINT"]
    credential = DefaultAzureCredential()
    return CosmosClient(endpoint, credential=credential)


@lru_cache(maxsize=1)
def _growth_container():
    database_name = os.getenv("COSMOS_DATABASE", "seed_ops")
    container_name = os.getenv("COSMOS_EVENTS_CONTAINER", "growth_events")
    return (
        _cosmos_client()
        .get_database_client(database_name)
        .get_container_client(container_name)
    )


@lru_cache(maxsize=1)
def _learning_container():
    database_name = os.getenv("COSMOS_DATABASE", "seed_ops")
    container_name = os.getenv("COSMOS_LESSONS_CONTAINER", "learning_candidates")
    return (
        _cosmos_client()
        .get_database_client(database_name)
        .get_container_client(container_name)
    )


@app.event_grid_trigger(arg_name="event")
def seed_growth_ingest(event: func.EventGridEvent):
    # Persist a growth event and open a reviewable learning proposal.
    data = event.get_json() or {}
    if not isinstance(data, dict):
        logging.warning("Rejected non-object growth event payload.")
        return

    event_id = str(event.id or uuid.uuid4())
    model_id = str(data.get("model_id") or data.get("modelId") or "system")
    occurred_at = (
        event.event_time.isoformat()
        if getattr(event, "event_time", None)
        else datetime.now(timezone.utc).isoformat()
    )

    record = {
        "id": event_id,
        "model_id": model_id,
        "event_type": str(event.event_type or "seed.unknown.v1"),
        "subject": str(event.subject or ""),
        "occurred_at": occurred_at,
        "source": str(getattr(event, "topic", "") or ""),
        "trace_id": str(data.get("trace_id") or ""),
        "correlation_id": str(data.get("correlation_id") or ""),
        "parent_event_id": str(data.get("parent_event_id") or ""),
        "eden_id": str(data.get("eden_id") or "eden-01"),
        "node_id": str(data.get("node_id") or "unknown"),
        "agent_id": str(data.get("agent_id") or "unknown"),
        "container_app_id": str(data.get("container_app_id") or ""),
        "pipeline_run_id": str(data.get("pipeline_run_id") or ""),
        "status": str(data.get("status") or "observed"),
        "data": _redact_sensitive_fields(data),
    }

    _growth_container().upsert_item(record)

    lesson_candidate = data.get("lesson_candidate")
    if event.event_type == "seed.learning.signal.v1" and lesson_candidate:
        proposal = {
            "id": f"lesson-{event_id}",
            "model_id": model_id,
            "source_event_id": event_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "status": "proposed",
            "approval_required": True,
            "approved_by": None,
            "model_changes_applied": False,
            "candidate": _redact_sensitive_fields(lesson_candidate),
        }
        _learning_container().upsert_item(proposal)

    logging.info(
        "SEED growth event stored: event_id=%s model_id=%s event_type=%s",
        event_id,
        model_id,
        event.event_type,
    )


def _redact_sensitive_fields(value):
    blocked = {
        "api_key",
        "access_token",
        "authorization",
        "client_secret",
        "credential",
        "password",
        "private_key",
        "refresh_token",
        "secret",
        "token",
    }

    if isinstance(value, dict):
        cleaned = {}
        for key, item in value.items():
            if str(key).lower() in blocked:
                continue
            cleaned[str(key)] = _redact_sensitive_fields(item)
        return cleaned

    if isinstance(value, list):
        return [_redact_sensitive_fields(item) for item in value]

    return value
