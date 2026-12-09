# =====================================================================
# FILE: registry_runtime.py
# PATH: C:\SEED_ROOT\SRegistry\registry\registry_runtime.py
#
# SEED AI OS :: REGISTRY RUNTIME
#
# VERSION: 2.0.0
# BUILD: DEPENDENCY-AWARE / LIFECYCLE-AWARE / SINGLE-AUTHORITY
#
# ROLE
# ---------------------------------------------------------------------
# Live registry state tracking outside bootstrap.
#
# SRegistry:
#     WHAT EXISTS?
#
# registry_runtime:
#     WHAT STATE IS IT IN?
#
# NeuralBridge:
#     WHAT DOES THE CONSUMER NEED AND WHEN CAN IT RECEIVE IT?
#
# This module NEVER creates:
#     - QbitQueueLoop
#     - EventBus
#     - TrackSystem
#     - NeuralBridge
#     - QbitDialer
#     - ComputeBrain
#     - TransformerBrain
#
# It records authoritative providers and dependency state.
#
# IMPORTANT:
#     start_runtime_loop() is a SNAPSHOT / CONTINUITY mechanism only.
#     It is NOT a SEED execution loop.
#     It owns no Qbit processing and no command execution.
# =====================================================================

import inspect
import json
import logging
import threading
import time
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

from SRegistry import SEED_KERNEL_REGISTRY


logger = logging.getLogger("SEED_REGISTRY_RUNTIME")


# =====================================================================
# PATHS
# =====================================================================

REGISTRY_ROOT = Path(__file__).resolve().parent.parent
REGISTRY_RUNTIME_DIR = REGISTRY_ROOT / "runtime"

REGISTRY_RUNTIME_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

REGISTRY_SNAPSHOT_FILE = (
    REGISTRY_RUNTIME_DIR /
    "registry_snapshot.json"
)


# =====================================================================
# LIFECYCLE STATES
# =====================================================================

STATE_INITIALIZING = "INITIALIZING"
STATE_DISCOVERED = "DISCOVERED"
STATE_REGISTERED = "REGISTERED"
STATE_LOADING = "LOADING"
STATE_VALIDATING = "VALIDATING"
STATE_WAITING = "WAITING"
STATE_AVAILABLE = "AVAILABLE"
STATE_DELIVERED = "DELIVERED"
STATE_BOUND = "BOUND"
STATE_READY = "READY"
STATE_RUNNING = "RUNNING"
STATE_FAILED = "FAILED"
STATE_DISABLED = "DISABLED"


# =====================================================================
# RUNTIME STATE
# =====================================================================

_RUNTIME_STATE = {
    "state": STATE_INITIALIZING,
    "lifecycle": STATE_INITIALIZING,
    "last_update": None,
    "update_count": 0,
    "errors": [],
    "runtime_loop": {
        "enabled": False,
        "running": False,
        "started_at": None,
        "stopped_at": None,
        "interval": None,
    },
}


# =====================================================================
# DEPENDENCY STATE
# =====================================================================

_DEPENDENCY_STATE = {
    "providers": {},
    "requirements": {},
    "bindings": {},
    "waiting": {},
    "delivery": {},
}


# =====================================================================
# LOCKS
# =====================================================================

# RLock is intentional.
# Dependency helpers may call other state helpers while already locked.

_RUNTIME_LOCK = threading.RLock()


# =====================================================================
# CONTINUITY LOOP
# =====================================================================

_RUNTIME_LOOP_THREAD = None
_RUNTIME_LOOP_STOP = threading.Event()


# =====================================================================
# SENTINEL
# =====================================================================

_UNSET = object()


# =====================================================================
# TIME
# =====================================================================

def _utc_now():
    return datetime.now(
        timezone.utc
    ).isoformat()


# =====================================================================
# SAFE INSTANCE ID
# =====================================================================

def _instance_id(obj):

    if obj is None:
        return None

    explicit = getattr(
        obj,
        "instance_id",
        None,
    )

    if explicit is not None:
        return str(explicit)

    return (
        f"{type(obj).__module__}."
        f"{type(obj).__name__}:"
        f"{id(obj)}"
    )


# =====================================================================
# SAFE TYPE NAME
# =====================================================================

def _type_name(obj):
    if obj is None:
        return None

    return (
        f"{type(obj).__module__}."
        f"{type(obj).__name__}"
    )


# =====================================================================
# SAFE SERIALIZATION
# =====================================================================

def _safe_serialize(
    obj,
    path="root",
    depth=0,
    max_depth=20,
    seen=None,
):

    if seen is None:
        seen = set()

    if depth > max_depth:
        return "<max-depth>"

    if obj is None:
        return None

    if isinstance(
        obj,
        (
            str,
            int,
            float,
            bool,
        ),
    ):
        return obj

    if isinstance(
        obj,
        (bytes, bytearray),
    ):
        return (
            f"<{type(obj).__name__}:"
            f"{len(obj)} bytes>"
        )

    object_id = id(obj)

    if object_id in seen:
        return "<recursive-reference>"

    # -------------------------------------------------------------
    # Dictionaries
    # -------------------------------------------------------------

    if isinstance(obj, dict):

        seen.add(object_id)

        result = {}

        for key, value in obj.items():

            safe_key = (
                key
                if isinstance(key, str)
                else _safe_object_label(
                    key,
                    path=f"{path}.<key>",
                )
            )

            result[safe_key] = _safe_serialize(
                value,
                path=f"{path}.{safe_key}",
                depth=depth + 1,
                max_depth=max_depth,
                seen=seen,
            )

        seen.discard(object_id)

        return result

    # -------------------------------------------------------------
    # Lists / tuples / sets
    # -------------------------------------------------------------

    if isinstance(
        obj,
        (list, tuple, set, frozenset),
    ):

        seen.add(object_id)

        result = [
            _safe_serialize(
                value,
                path=f"{path}[{index}]",
                depth=depth + 1,
                max_depth=max_depth,
                seen=seen,
            )
            for index, value in enumerate(obj)
        ]

        seen.discard(object_id)

        return result

    # -------------------------------------------------------------
    # Callables / modules / classes
    # -------------------------------------------------------------

    if (
        inspect.isfunction(obj)
        or inspect.ismethod(obj)
        or inspect.isclass(obj)
        or inspect.ismodule(obj)
    ):
        return _safe_object_label(
            obj,
            path=path,
        )

    # -------------------------------------------------------------
    # Arbitrary objects
    # -------------------------------------------------------------

    return _safe_object_label(
        obj,
        path=path,
    )


# =====================================================================
# SAFE OBJECT LABEL
# =====================================================================

def _safe_object_label(
    obj,
    path="root",
):
    if obj is None:
        return None

    obj_type = type(obj)

    # -------------------------------------------------------------
    # Detect async __str__ before invoking it.
    # -------------------------------------------------------------

    str_method = getattr(
        obj_type,
        "__str__",
        None,
    )

    if (
        str_method is not None
        and inspect.iscoroutinefunction(
            str_method
        )
    ):
        return (
            f"<async-str:"
            f"{obj_type.__module__}."
            f"{obj_type.__name__}>"
        )

    # -------------------------------------------------------------
    # Normal string conversion.
    # -------------------------------------------------------------

    try:
        value = str(obj)

        if isinstance(value, str):
            return value

    except Exception as exc:

        logger.debug(
            "[REGISTRY_RUNTIME] safe serialization "
            "failed | path=%s | type=%s | error=%s",
            path,
            type(obj),
            exc,
        )

    # -------------------------------------------------------------
    # Final safe fallback.
    # -------------------------------------------------------------

    return (
        f"<object:"
        f"{obj_type.__module__}."
        f"{obj_type.__name__}>"
    )


# =====================================================================
# REGISTRY DEPENDENCY CONTAINER
# =====================================================================

def _dependency_container():

    dependencies = (
        SEED_KERNEL_REGISTRY.setdefault(
            "dependencies",
            {},
        )
    )

    for key in (
        "providers",
        "requirements",
        "bindings",
        "waiting",
        "delivery",
    ):
        dependencies.setdefault(
            key,
            {},
        )

    return dependencies


# =====================================================================
# PROVIDER REGISTRATION
# =====================================================================

def register_dependency_provider(
    name,
    ref=None,
    state=STATE_REGISTERED,
    capabilities=None,
    metadata=None,
    instance_id=None,
    authoritative=True,
    source=None,
):

    if not name:
        raise ValueError(
            "dependency provider name is required"
        )

    with _RUNTIME_LOCK:

        dependencies = _dependency_container()

        if instance_id is None and ref is not None:
            instance_id = _instance_id(ref)

        provider = {
            "name": str(name),
            "state": state,
            "available": state in (
                STATE_AVAILABLE,
                STATE_DELIVERED,
                STATE_BOUND,
                STATE_READY,
                STATE_RUNNING,
            ),
            "authoritative": bool(
                authoritative
            ),
            "instance_id": instance_id,
            "type": _type_name(ref),
            "capabilities": list(
                capabilities or []
            ),
            "metadata": deepcopy(
                metadata or {}
            ),
            "source": source,
            "registered_at": _utc_now(),
            "updated_at": _utc_now(),
        }

        # The live object remains in memory only.
        # It is deliberately not inserted into snapshots as raw data.
        if ref is not None:
            provider["_ref"] = ref

        dependencies[
            "providers"
        ][str(name)] = provider

        _sync_dependency_state()

        return _public_provider(
            provider
        )


# =====================================================================
# PUBLIC PROVIDER VIEW
# =====================================================================

def _public_provider(provider):

    return {
        key: deepcopy(value)
        for key, value
        in provider.items()
        if key != "_ref"
    }


# =====================================================================
# UPDATE PROVIDER STATE
# =====================================================================

def update_dependency_provider_state(
    name,
    state,
    metadata=None,
    ref=_UNSET,
    instance_id=None,
):
    with _RUNTIME_LOCK:

        dependencies = _dependency_container()

        provider = (
            dependencies[
                "providers"
            ].get(name)
        )

        if provider is None:
            provider = {
                "name": name,
                "state": STATE_REGISTERED,
                "available": False,
                "authoritative": True,
                "instance_id": None,
                "type": None,
                "capabilities": [],
                "metadata": {},
                "registered_at": _utc_now(),
            }

            dependencies[
                "providers"
            ][name] = provider

        provider["state"] = state

        provider["available"] = state in (
            STATE_AVAILABLE,
            STATE_DELIVERED,
            STATE_BOUND,
            STATE_READY,
            STATE_RUNNING,
        )

        if metadata:
            provider.setdefault(
                "metadata",
                {},
            ).update(
                deepcopy(metadata)
            )

        if ref is not _UNSET:

            provider["_ref"] = ref

            provider["type"] = (
                _type_name(ref)
            )

            provider["instance_id"] = (
                instance_id
                or _instance_id(ref)
            )

        elif instance_id is not None:

            provider[
                "instance_id"
            ] = str(instance_id)

        provider["updated_at"] = _utc_now()

        _sync_dependency_state()

        return _public_provider(
            provider
        )


# =====================================================================
# GET PROVIDER
# =====================================================================

def get_dependency_provider(
    name,
    include_reference=False,
):
    with _RUNTIME_LOCK:

        dependencies = _dependency_container()

        provider = (
            dependencies[
                "providers"
            ].get(name)
        )

        if provider is None:
            return None

        if include_reference:
            return provider

        return _public_provider(
            provider
        )


# =====================================================================
# REGISTER DEPENDENCY REQUIREMENT
# =====================================================================

def register_dependency_requirement(
    consumer,
    dependency,
    required=True,
    state=STATE_WAITING,
    metadata=None,
):

    if not consumer:
        raise ValueError(
            "consumer is required"
        )

    if not dependency:
        raise ValueError(
            "dependency is required"
        )

    with _RUNTIME_LOCK:

        dependencies = _dependency_container()

        consumer_requirements = (
            dependencies[
                "requirements"
            ].setdefault(
                consumer,
                {},
            )
        )

        record = {
            "consumer": consumer,
            "dependency": dependency,
            "required": bool(required),
            "state": state,
            "metadata": deepcopy(
                metadata or {}
            ),
            "registered_at": _utc_now(),
            "updated_at": _utc_now(),
        }

        consumer_requirements[
            dependency
        ] = record

        if state == STATE_WAITING:
            dependencies[
                "waiting"
            ].setdefault(
                consumer,
                {},
            )[dependency] = {
                "consumer": consumer,
                "dependency": dependency,
                "reason": "dependency_unavailable",
                "updated_at": _utc_now(),
            }

        _sync_dependency_state()

        return deepcopy(record)


# =====================================================================
# UPDATE REQUIREMENT STATE
# =====================================================================

def update_dependency_requirement_state(
    consumer,
    dependency,
    state,
    metadata=None,
):
    with _RUNTIME_LOCK:

        dependencies = _dependency_container()

        requirements = (
            dependencies[
                "requirements"
            ].setdefault(
                consumer,
                {},
            )
        )

        record = requirements.setdefault(
            dependency,
            {
                "consumer": consumer,
                "dependency": dependency,
                "required": True,
                "registered_at": _utc_now(),
            },
        )

        record["state"] = state

        if metadata:
            record.setdefault(
                "metadata",
                {},
            ).update(
                deepcopy(metadata)
            )

        record["updated_at"] = _utc_now()

        waiting = dependencies[
            "waiting"
        ].setdefault(
            consumer,
            {},
        )

        if state == STATE_WAITING:
            waiting[dependency] = {
                "consumer": consumer,
                "dependency": dependency,
                "reason": (
                    record.get(
                        "metadata",
                        {},
                    ).get(
                        "reason",
                        "dependency_unavailable",
                    )
                ),
                "updated_at": _utc_now(),
            }

        else:
            waiting.pop(
                dependency,
                None,
            )

            if not waiting:
                dependencies[
                    "waiting"
                ].pop(
                    consumer,
                    None,
                )

        _sync_dependency_state()

        return deepcopy(record)


# =====================================================================
# RECORD DEPENDENCY DELIVERY
# =====================================================================

def record_dependency_delivery(
    consumer,
    dependency,
    state,
    provider_instance_id=None,
    delivered_instance=None,
    metadata=None,
):

    with _RUNTIME_LOCK:

        dependencies = _dependency_container()

        delivery = (
            dependencies[
                "delivery"
            ].setdefault(
                consumer,
                {},
            )
        )

        delivered_id = (
            _instance_id(
                delivered_instance
            )
            if delivered_instance is not None
            else None
        )

        same_instance = None

        if (
            provider_instance_id
            is not None
            and delivered_id is not None
        ):
            same_instance = (
                str(provider_instance_id)
                == str(delivered_id)
            )

        record = {
            "consumer": consumer,
            "dependency": dependency,
            "state": state,
            "provider_instance_id": (
                provider_instance_id
            ),
            "delivered_instance_id": (
                delivered_id
            ),
            "same_instance": (
                same_instance
            ),
            "metadata": deepcopy(
                metadata or {}
            ),
            "updated_at": _utc_now(),
        }

        delivery[
            dependency
        ] = record

        _sync_dependency_state()

        return deepcopy(record)


# =====================================================================
# BIND DEPENDENCY
# =====================================================================

def bind_dependency(
    consumer,
    dependency,
    provider_ref,
    provider_instance_id=None,
    required=True,
    metadata=None,
):

    if provider_ref is None:
        return {
            "success": False,
            "state": STATE_FAILED,
            "reason": "provider_ref_is_none",
        }

    with _RUNTIME_LOCK:

        dependencies = _dependency_container()

        provider = (
            dependencies[
                "providers"
            ].get(dependency)
        )

        registered_ref = None

        if provider:
            registered_ref = provider.get(
                "_ref"
            )

        delivered_instance_id = (
            provider_instance_id
            or _instance_id(provider_ref)
        )

        same_instance = True

        if registered_ref is not None:
            same_instance = (
                registered_ref
                is provider_ref
            )

        if not same_instance:

            record = {
                "consumer": consumer,
                "dependency": dependency,
                "state": STATE_FAILED,
                "required": bool(required),
                "provider_instance_id": (
                    provider.get(
                        "instance_id"
                    )
                    if provider
                    else None
                ),
                "delivered_instance_id": (
                    delivered_instance_id
                ),
                "same_instance": False,
                "reason": (
                    "authoritative_instance_mismatch"
                ),
                "metadata": deepcopy(
                    metadata or {}
                ),
                "updated_at": _utc_now(),
            }

            dependencies[
                "bindings"
            ].setdefault(
                consumer,
                {},
            )[dependency] = record

            _sync_dependency_state()

            return deepcopy(record)

        record = {
            "consumer": consumer,
            "dependency": dependency,
            "state": STATE_BOUND,
            "required": bool(required),
            "provider_instance_id": (
                provider.get(
                    "instance_id"
                )
                if provider
                else delivered_instance_id
            ),
            "delivered_instance_id": (
                delivered_instance_id
            ),
            "same_instance": same_instance,
            "metadata": deepcopy(
                metadata or {}
            ),
            "bound_at": _utc_now(),
            "updated_at": _utc_now(),
        }

        dependencies[
            "bindings"
        ].setdefault(
            consumer,
            {},
        )[dependency] = record

        # Requirement is now bound.
        update_dependency_requirement_state(
            consumer,
            dependency,
            STATE_BOUND,
            metadata={
                "same_instance": same_instance,
            },
        )

        # Delivery is now bound.
        record_dependency_delivery(
            consumer,
            dependency,
            STATE_BOUND,
            provider_instance_id=(
                record[
                    "provider_instance_id"
                ]
            ),
            delivered_instance=provider_ref,
            metadata={
                "same_instance": same_instance,
            },
        )

        _sync_dependency_state()

        return deepcopy(record)


# =====================================================================
# MARK DEPENDENCY READY
# =====================================================================

def mark_dependency_ready(
    consumer,
    dependency,
    metadata=None,
):
    with _RUNTIME_LOCK:

        dependencies = _dependency_container()

        binding = (
            dependencies[
                "bindings"
            ]
            .get(consumer, {})
            .get(dependency)
        )

        if binding is None:
            return {
                "success": False,
                "state": STATE_FAILED,
                "reason": "binding_not_found",
            }

        if binding.get(
            "same_instance"
        ) is False:
            return {
                "success": False,
                "state": STATE_FAILED,
                "reason": (
                    "instance_identity_failed"
                ),
            }

        binding["state"] = STATE_READY
        binding["updated_at"] = _utc_now()

        if metadata:
            binding.setdefault(
                "metadata",
                {},
            ).update(
                deepcopy(metadata)
            )

        update_dependency_requirement_state(
            consumer,
            dependency,
            STATE_READY,
            metadata={
                "same_instance": binding.get(
                    "same_instance"
                ),
            },
        )

        record_dependency_delivery(
            consumer,
            dependency,
            STATE_READY,
            provider_instance_id=(
                binding.get(
                    "provider_instance_id"
                )
            ),
            metadata={
                "same_instance": binding.get(
                    "same_instance"
                ),
            },
        )

        _sync_dependency_state()

        return deepcopy(binding)


# =====================================================================
# DEPENDENCY STATUS
# =====================================================================

def get_dependency_status(
    dependency=None,
):
    with _RUNTIME_LOCK:

        dependencies = _dependency_container()

        if dependency is None:
            return _public_dependency_state(
                dependencies
            )

        provider = (
            dependencies[
                "providers"
            ].get(dependency)
        )

        waiting = []

        for consumer, records in (
            dependencies[
                "waiting"
            ].items()
        ):
            if dependency in records:
                waiting.append(
                    deepcopy(
                        records[dependency]
                    )
                )

        bindings = {}

        for consumer, records in (
            dependencies[
                "bindings"
            ].items()
        ):
            if dependency in records:
                bindings[
                    consumer
                ] = deepcopy(
                    records[dependency]
                )

        return {
            "dependency": dependency,
            "provider": (
                _public_provider(provider)
                if provider
                else None
            ),
            "available": bool(
                provider
                and provider.get(
                    "available",
                    False,
                )
            ),
            "waiting": waiting,
            "bindings": bindings,
        }


# =====================================================================
# CONSUMER DEPENDENCY STATUS
# =====================================================================

def get_consumer_dependency_status(
    consumer,
):
    with _RUNTIME_LOCK:

        dependencies = _dependency_container()

        return {
            "consumer": consumer,
            "requirements": deepcopy(
                dependencies[
                    "requirements"
                ].get(
                    consumer,
                    {},
                )
            ),
            "bindings": deepcopy(
                dependencies[
                    "bindings"
                ].get(
                    consumer,
                    {},
                )
            ),
            "waiting": deepcopy(
                dependencies[
                    "waiting"
                ].get(
                    consumer,
                    {},
                )
            ),
            "delivery": deepcopy(
                dependencies[
                    "delivery"
                ].get(
                    consumer,
                    {},
                )
            ),
        }


# =====================================================================
# CONSUMER READINESS
# =====================================================================

def dependencies_ready_for(
    consumer,
):
    with _RUNTIME_LOCK:

        dependencies = _dependency_container()

        requirements = (
            dependencies[
                "requirements"
            ].get(
                consumer,
                {},
            )
        )

        required = []
        ready = []
        waiting = []
        failed = []

        for dependency, record in (
            requirements.items()
        ):

            if not record.get(
                "required",
                True,
            ):
                continue

            required.append(
                dependency
            )

            binding = (
                dependencies[
                    "bindings"
                ]
                .get(
                    consumer,
                    {},
                )
                .get(
                    dependency
                )
            )

            if binding is None:
                waiting.append(
                    dependency
                )
                continue

            if binding.get(
                "state"
            ) == STATE_FAILED:
                failed.append(
                    dependency
                )
                continue

            if (
                binding.get(
                    "state"
                )
                == STATE_READY
                and binding.get(
                    "same_instance"
                ) is not False
            ):
                ready.append(
                    dependency
                )
                continue

            waiting.append(
                dependency
            )

        is_ready = (
            len(required)
            == len(ready)
            and not failed
        )

        return {
            "consumer": consumer,
            "ready": is_ready,
            "required": required,
            "ready_dependencies": ready,
            "waiting": waiting,
            "failed": failed,
        }


# =====================================================================
# WAITING DEPENDENCIES
# =====================================================================

def get_waiting_dependencies(
    consumer=None,
):
    with _RUNTIME_LOCK:

        dependencies = _dependency_container()

        if consumer is not None:
            return deepcopy(
                dependencies[
                    "waiting"
                ].get(
                    consumer,
                    {},
                )
            )

        return deepcopy(
            dependencies[
                "waiting"
            ]
        )


# =====================================================================
# SYNCHRONIZE STATE
# =====================================================================

def _sync_dependency_state():

    dependencies = _dependency_container()

    # -------------------------------------------------------------
    # Keep registry-level dependency state synchronized.
    # -------------------------------------------------------------

    SEED_KERNEL_REGISTRY[
        "dependencies"
    ] = dependencies

    # -------------------------------------------------------------
    # Determine runtime dependency lifecycle.
    # -------------------------------------------------------------

    required_waiting = 0
    required_failed = 0
    required_ready = 0
    required_total = 0

    for consumer, records in (
        dependencies[
            "requirements"
        ].items()
    ):

        for dependency, requirement in (
            records.items()
        ):

            if not requirement.get(
                "required",
                True,
            ):
                continue

            required_total += 1

            binding = (
                dependencies[
                    "bindings"
                ]
                .get(
                    consumer,
                    {},
                )
                .get(
                    dependency
                )
            )

            if binding is None:
                required_waiting += 1
                continue

            if binding.get(
                "state"
            ) == STATE_FAILED:
                required_failed += 1
                continue

            if (
                binding.get(
                    "state"
                ) == STATE_READY
                and binding.get(
                    "same_instance"
                ) is not False
            ):
                required_ready += 1
                continue

            required_waiting += 1

    if required_failed:
        lifecycle = STATE_FAILED

    elif required_total == 0:
        lifecycle = STATE_INITIALIZING

    elif required_ready == required_total:
        lifecycle = STATE_READY

    else:
        lifecycle = STATE_WAITING

    _RUNTIME_STATE[
        "lifecycle"
    ] = lifecycle

    _RUNTIME_STATE[
        "state"
    ] = lifecycle

    _RUNTIME_STATE[
        "dependency_summary"
    ] = {
        "required_total": required_total,
        "required_ready": required_ready,
        "required_waiting": required_waiting,
        "required_failed": required_failed,
    }


# =====================================================================
# PUBLIC DEPENDENCY SNAPSHOT
# =====================================================================

def _public_dependency_state(
    dependencies,
):

    result = deepcopy(
        dependencies
    )

    # Never expose live object references
    # through runtime snapshots.
    for provider in (
        result[
            "providers"
        ].values()
    ):
        provider.pop(
            "_ref",
            None,
        )

    return result


# =====================================================================
# SNAPSHOT REGISTRY
# =====================================================================

def snapshot_registry():

    with _RUNTIME_LOCK:

        try:

            _sync_dependency_state()

            snapshot = {
                "timestamp": _utc_now(),

                "boot_state": (
                    SEED_KERNEL_REGISTRY.get(
                        "boot_state"
                    )
                ),

                "boot_time": (
                    SEED_KERNEL_REGISTRY.get(
                        "boot_time"
                    )
                ),

                "tree": (
                    SEED_KERNEL_REGISTRY.get(
                        "tree",
                        {},
                    )
                ),

                "modules": (
                    SEED_KERNEL_REGISTRY.get(
                        "modules",
                        {},
                    )
                ),

                "services": (
                    SEED_KERNEL_REGISTRY.get(
                        "services",
                        {},
                    )
                ),

                "capabilities": (
                    SEED_KERNEL_REGISTRY.get(
                        "capabilities",
                        {},
                    )
                ),

                "groups": (
                    SEED_KERNEL_REGISTRY.get(
                        "groups",
                        {},
                    )
                ),

                "update_domains": (
                    SEED_KERNEL_REGISTRY.get(
                        "update_domains",
                        {},
                    )
                ),

                "dependencies": (
                    _public_dependency_state(
                        _dependency_container()
                    )
                ),

                "runtime": deepcopy(
                    _RUNTIME_STATE
                ),
            }

            safe_snapshot = _safe_serialize(
                snapshot
            )

            REGISTRY_SNAPSHOT_FILE.write_text(
                json.dumps(
                    safe_snapshot,
                    indent=2,
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            _RUNTIME_STATE[
                "last_update"
            ] = time.time()

            _RUNTIME_STATE[
                "update_count"
            ] += 1

            return safe_snapshot

        except Exception as exc:

            error = {
                "time": _utc_now(),
                "error": str(exc),
                "type": _type_name(exc),
            }

            _RUNTIME_STATE[
                "errors"
            ].append(
                error
            )

            # Prevent unbounded error growth.
            if len(
                _RUNTIME_STATE[
                    "errors"
                ]
            ) > 100:
                _RUNTIME_STATE[
                    "errors"
                ] = (
                    _RUNTIME_STATE[
                        "errors"
                    ][-100:]
                )

            logger.exception(
                "[REGISTRY_RUNTIME] "
                "Snapshot failed"
            )

            return None


# =====================================================================
# READ-ONLY REGISTRY VIEW
# =====================================================================

def get_registry_view():

    with _RUNTIME_LOCK:

        _sync_dependency_state()

        registry = SEED_KERNEL_REGISTRY

        return {
            "kernel": {
                "boot_state": (
                    registry.get(
                        "boot_state"
                    )
                ),
                "boot_time": (
                    registry.get(
                        "boot_time"
                    )
                ),
            },

            "counts": {
                "nodes": len(
                    registry.get(
                        "tree",
                        {},
                    )
                ),
                "modules": len(
                    registry.get(
                        "modules",
                        {},
                    )
                ),
                "groups": len(
                    registry.get(
                        "groups",
                        {},
                    )
                ),
                "services": len(
                    registry.get(
                        "services",
                        {},
                    )
                ),
                "capabilities": len(
                    registry.get(
                        "capabilities",
                        {},
                    )
                ),
            },

            "runtime": deepcopy(
                _RUNTIME_STATE
            ),

            "dependencies": (
                _public_dependency_state(
                    _dependency_container()
                )
            ),
        }


# =====================================================================
# START CONTINUITY SNAPSHOT LOOP
# =====================================================================

def start_runtime_loop(
    interval: float = 1.0,
):

    global _RUNTIME_LOOP_THREAD

    try:
        interval = float(
            interval
        )
    except (
        TypeError,
        ValueError,
    ):
        interval = 1.0

    interval = max(
        0.1,
        interval,
    )

    with _RUNTIME_LOCK:

        if (
            _RUNTIME_LOOP_THREAD is not None
            and _RUNTIME_LOOP_THREAD.is_alive()
        ):
            return _RUNTIME_LOOP_THREAD

        _RUNTIME_LOOP_STOP.clear()

        _RUNTIME_STATE[
            "runtime_loop"
        ].update(
            {
                "enabled": True,
                "running": True,
                "started_at": _utc_now(),
                "stopped_at": None,
                "interval": interval,
            }
        )

        def _loop():

            global _RUNTIME_LOOP_THREAD

            logger.info(
                "[REGISTRY_RUNTIME] "
                "Continuity snapshot loop started "
                "| interval=%s",
                interval,
            )

            try:

                while not _RUNTIME_LOOP_STOP.is_set():

                    snapshot_registry()

                    _RUNTIME_LOOP_STOP.wait(
                        interval
                    )

            except Exception:

                logger.exception(
                    "[REGISTRY_RUNTIME] "
                    "Continuity loop failed"
                )

            finally:

                with _RUNTIME_LOCK:

                    _RUNTIME_STATE[
                        "runtime_loop"
                    ].update(
                        {
                            "running": False,
                            "stopped_at": _utc_now(),
                        }
                    )

                logger.info(
                    "[REGISTRY_RUNTIME] "
                    "Continuity snapshot loop stopped"
                )

                _RUNTIME_LOOP_THREAD = None

        _RUNTIME_LOOP_THREAD = (
            threading.Thread(
                target=_loop,
                name="SEED-REGISTRY-CONTINUITY",
                daemon=True,
            )
        )

        _RUNTIME_LOOP_THREAD.start()

        return _RUNTIME_LOOP_THREAD


# =====================================================================
# STOP CONTINUITY SNAPSHOT LOOP
# =====================================================================

def stop_runtime_loop():

    with _RUNTIME_LOCK:

        _RUNTIME_LOOP_STOP.set()

        _RUNTIME_STATE[
            "runtime_loop"
        ][
            "enabled"
        ] = False

        return True


# =====================================================================
# RUNTIME HEALTH
# =====================================================================

def get_runtime_health():

    with _RUNTIME_LOCK:

        _sync_dependency_state()

        dependency_summary = (
            _RUNTIME_STATE.get(
                "dependency_summary",
                {},
            )
        )

        return {
            "state": (
                _RUNTIME_STATE.get(
                    "state"
                )
            ),

            "lifecycle": (
                _RUNTIME_STATE.get(
                    "lifecycle"
                )
            ),

            "healthy": (
                dependency_summary.get(
                    "required_failed",
                    0,
                )
                == 0
            ),

            "dependencies": deepcopy(
                dependency_summary
            ),

            "runtime_loop": deepcopy(
                _RUNTIME_STATE[
                    "runtime_loop"
                ]
            ),

            "errors": len(
                _RUNTIME_STATE.get(
                    "errors",
                    [],
                )
            ),

            "last_update": (
                _RUNTIME_STATE.get(
                    "last_update"
                )
            ),

            "update_count": (
                _RUNTIME_STATE.get(
                    "update_count",
                    0,
                )
            ),
        }


# =====================================================================
# INITIALIZE RUNTIME STATE
# =====================================================================

def initialize_runtime():

    with _RUNTIME_LOCK:

        _dependency_container()

        _sync_dependency_state()

        _RUNTIME_STATE[
            "state"
        ] = STATE_INITIALIZING

        return get_runtime_health()


# =====================================================================
# EXPORT
# =====================================================================

__all__ = [
    # Lifecycle
    "STATE_INITIALIZING",
    "STATE_DISCOVERED",
    "STATE_REGISTERED",
    "STATE_LOADING",
    "STATE_VALIDATING",
    "STATE_WAITING",
    "STATE_AVAILABLE",
    "STATE_DELIVERED",
    "STATE_BOUND",
    "STATE_READY",
    "STATE_RUNNING",
    "STATE_FAILED",
    "STATE_DISABLED",

    # Existing API
    "snapshot_registry",
    "get_registry_view",
    "start_runtime_loop",

    # Runtime control
    "stop_runtime_loop",
    "initialize_runtime",
    "get_runtime_health",

    # Dependency providers
    "register_dependency_provider",
    "update_dependency_provider_state",
    "get_dependency_provider",

    # Dependency requirements
    "register_dependency_requirement",
    "update_dependency_requirement_state",

    # Delivery / binding
    "record_dependency_delivery",
    "bind_dependency",
    "mark_dependency_ready",

    # Dependency inspection
    "get_dependency_status",
    "get_consumer_dependency_status",
    "dependencies_ready_for",
    "get_waiting_dependencies",
]