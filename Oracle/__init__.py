# ==============================================================================
# FILE: __init__.py
# PATH: C:\SEED_ROOT\Oracle\__init__.py
#
# ORACLE – SEED-AI Mentor Kernel
#
# VERSION: 6.1.0
# BUILD: LIFECYCLE-GATED / STABILITY-GATED / REGISTRY-LINKED /
#        THOUGHT-LOOP READY / AUTO-MODULE-SAFE
#
# ==============================================================================
# ORACLE 4 — REPAIR GATE / THOUGHT LOOP INTEGRATION
#
# ARCHITECTURE — LOCKED
#
# Oracle
#   │
#   │ observes / diagnoses / proposes
#   ▼
# Build complete Repair/Command Qbit
#   │
#   │ system data
#   │ channel data + ChannelID
#   │ track data + TrackID
#   │ metadata + MetadataID
#   │ command/request
#   │ lineage / source / timestamps
#   ▼
# HeartbeatEmitter
#   │
#   ▼
# QbitQueueLoop
#   │
#   ▼
# QbitDialer.create_task()
#   │
#   ▼
# normal Thought Loop / cognition path
#   │
#   ▼
# ComputeBrain
#   │
#   ▼
# ThoughtPacket
#   │
#   ▼
# TransformerBrain
#   │
#   ▼
# command proposal
#   │
#   ▼
# QbitDialer.submit_command()
#   │
#   ▼
# authoritative execution
#   │
#   ▼
# EventBus / TrackSystem / telemetry
#   │
#   ▼
# Oracle verification
#
# OWNERSHIP — LOCKED
# ------------------------------------------------------------------------------
# Oracle              = observer / diagnostician / repair proposer
# HeartbeatEmitter    = heartbeat transport/input path
# QbitQueueLoop       = temporal queue / thought-loop admission path
# Qbit                = data + identity + lineage transport
# TrackSystem         = track ownership/context
# ComputeBrain        = interpretation
# TransformerBrain    = transformation/proposal
# QbitDialer          = command authority
# create_task()       = authoritative Qbit/task construction contract
# submit_command()    = sole command admission authority
# SRegistry           = authoritative runtime registry
#
# Oracle NEVER bypasses:
#   QbitQueueLoop
#   create_task()
#   cognition
#   submit_command()
#
# Oracle NEVER directly executes a command.
#
# IMPORTANT:
# This package initializer establishes Oracle's lifecycle, registry,
# discovery, observation, and runtime visibility.
#
# It does NOT construct a second Qbit, queue, heartbeat, EventBus,
# TrackSystem, or QbitDialer.
#
# Runtime construction remains owned by the authoritative SEED boot path.
# ==============================================================================

from __future__ import annotations

import sys
import os
import time
import json
import threading
import importlib
import logging

from pathlib import Path
from typing import Any
from urllib.request import urlopen


# ==============================================================================
# OPTIONAL ORACLE COMPONENTS
# ==============================================================================

try:
    from .oracle_tools import Oracle
except Exception:
    Oracle = None

try:
    from .oracle_decoder import ODecoder
except Exception:
    ODecoder = None

try:
    from .oracle_scheduler import OScheduler
except Exception:
    OScheduler = None

try:
    from .oracle_lessons import OLessons
except Exception:
    OLessons = None

try:
    from .oracle_modules import OModules
except Exception:
    OModules = None

try:
    from .oracle_state import OracleState
except Exception:
    OracleState = None

try:
    from .oracle_learning import OracleLearning
except Exception:
    OracleLearning = None

try:
    from .oracle_will import attach_will
except Exception:
    attach_will = None


# ==============================================================================
# AUTHORITATIVE SREGISTRY
# ==============================================================================

try:
    from SRegistry import register_node
except Exception as exc:
    register_node = None

    logging.getLogger("ORACLE").debug(
        "SRegistry unavailable during Oracle import: %s",
        exc,
    )


# ==============================================================================
# ORACLE LIFECYCLE STATES
# ==============================================================================

ORACLE_CREATED = "CREATED"
ORACLE_WAITING_FOR_SEED = "WAITING_FOR_SEED"
ORACLE_OBSERVING = "OBSERVING"
ORACLE_VALIDATING = "VALIDATING"
ORACLE_WAITING_FOR_STABILITY = "WAITING_FOR_STABILITY"
ORACLE_STABILIZING = "STABILIZING"
ORACLE_STABLE = "STABLE"
ORACLE_RUNNING = "RUNNING"
ORACLE_DEGRADED = "DEGRADED"
ORACLE_LIMPMODE = "LIMPMODE"
ORACLE_STOPPING = "STOPPING"
ORACLE_STOPPED = "STOPPED"


# ==============================================================================
# AUTO MODULE STATES
# ==============================================================================

AUTO_WAITING = "WAITING"
AUTO_BLOCKED = "BLOCKED"
AUTO_READY = "READY"
AUTO_RUNNING = "RUNNING"
AUTO_COMPLETE = "COMPLETE"
AUTO_FAILED = "FAILED"
AUTO_PAUSED = "PAUSED"

AUTO_WAITING_FOR_SEED = "WAITING_FOR_SEED"
AUTO_WAITING_FOR_STABILITY = "WAITING_FOR_STABILITY"
AUTO_DISCOVERING = "DISCOVERING"
AUTO_LOADING = "LOADING"
AUTO_STABLE = "STABLE"
AUTO_STOPPED = "STOPPED"


STABILITY_REQUIRED_CYCLES = 3


UI_MODULES = {
    "seed.hud",
    "seed.hud.view_tk",
    "seed.ui",
    "seed.ui.fat_hud_adapter",
    "DEVHUD",
}


# ==============================================================================
# CONFIGURATION
# ==============================================================================

ORACLE_CONFIG = {
    "heartbeat_cycle_sec": 5.0,

    "auto_modules_enabled": True,

    "retry_failed_modules": True,

    "stability_cycles_required": STABILITY_REQUIRED_CYCLES,

    "stability_window_sec": 5.0,

    "gate_check_interval_sec": 2.0,

    "remote_registry_enabled": True,

    "remote_registry_timeout_sec": 2.0,

    "auto_module_batch_limit": 1000,
}


# ==============================================================================
# PATHS
# ==============================================================================

THIS_PATH = Path(__file__).resolve().parent
ORACLE_ROOT = THIS_PATH
STATE_FILE = ORACLE_ROOT / "oracle_state.json"


# ==============================================================================
# LOGGING
# ==============================================================================

logger = logging.getLogger("ORACLE")

if not logger.handlers:
    logger.setLevel(logging.INFO)

    handler = logging.StreamHandler(sys.stdout)

    handler.setFormatter(
        logging.Formatter(
            "[ORACLE] %(asctime)s | %(levelname)s | %(message)s"
        )
    )

    logger.addHandler(handler)

logger.propagate = True


# ==============================================================================
# SINGLE SOURCE OF TRUTH
# ==============================================================================

_now = time.time()

ORACLE_STATE = {
    "boot_time": _now,

    "connected": False,

    "lifecycle": {
        "state": ORACLE_CREATED,
        "status": "initializing",
        "ready": False,
        "started": False,
        "stopping": False,
        "stopped": False,
        "state_since": time.time(),
        "seed_ready": False,
        "seed_stable": False,
        "stable_since": None,
        "stable_cycles": 0,
        "last_gate_check": None,
        "last_gate_reason": None,
    },

    "seed_visible": False,

    "seed": {
        "package_visible": False,
        "core_visible": False,
        "event_bus": False,
        "qbit": False,
        "qbit_dialer": False,
        "qbit_queue_loop": False,
        "heartbeat": False,
        "track_system": False,
        "device_manager": False,
        "module_registry": False,
        "seed_core": False,
        "required_ready": False,
    },

    "event_bus_attached": False,

    "limp_mode": False,

    "heartbeat": {
        "active": False,
        "cycle_sec": ORACLE_CONFIG["heartbeat_cycle_sec"],
        "last_tick": None,
        "adaptive_factor": 1.0,
    },

    "auto_modules": {
        "enabled": ORACLE_CONFIG["auto_modules_enabled"],
        "state": AUTO_WAITING,
        "status": AUTO_WAITING_FOR_SEED,
        "gate_open": False,
        "discovery_started": False,
        "discovery_complete": False,
        "loaded_count": 0,
        "failed_count": 0,
        "loaded": [],
        "failed": [],
        "last_run": None,
        "last_reason": None,
        "retry_failed_modules": ORACLE_CONFIG["retry_failed_modules"],
    },

    "modules": {},

    "dependency_graph": {},

    "failures": [],

    "remote_registry": {},

    "last_report": None,

    "last_advice": None,

    "errors_seen": 0,
}


# ==============================================================================
# THREAD / LOCK CONTROL
# ==============================================================================

_STATE_LOCK = threading.RLock()

_STOP_EVENT = threading.Event()

_HEARTBEAT_THREAD = None

_AUTO_MODULE_THREAD = None

# Exact runtime references supplied by the authoritative Main3 boot path.
# Oracle observes these references; it never constructs replacements.
ORACLE_RUNTIME_CONTEXT = {}


# ==============================================================================
# AUTHORITATIVE RUNTIME VISIBILITY
# ==============================================================================

def bind_runtime_context(
    *,
    event_bus=None,
    qbit=None,
    qbit_dialer=None,
    qbit_queue_loop=None,
    heartbeat=None,
    track_system=None,
    device_manager=None,
    module_registry=None,
    seed_core=None,
    registry=None,
    registry_runtime=None,
    node_registry=None,
):
    values = {
        "event_bus": event_bus,
        "qbit": qbit,
        "qbit_dialer": qbit_dialer,
        "qbit_queue_loop": qbit_queue_loop,
        "heartbeat": heartbeat,
        "track_system": track_system,
        "device_manager": device_manager,
        "module_registry": module_registry,
        "seed_core": seed_core,
        "registry": registry,
        "registry_runtime": registry_runtime,
        "node_registry": node_registry,
    }

    ORACLE_RUNTIME_CONTEXT.update(
        {
            key: value
            for key, value in values.items()
            if value is not None
        }
    )

    with _STATE_LOCK:
        seed = ORACLE_STATE["seed"]

        for key in (
            "event_bus",
            "qbit",
            "qbit_dialer",
            "qbit_queue_loop",
            "heartbeat",
            "track_system",
            "device_manager",
            "module_registry",
            "seed_core",
        ):
            seed[key] = key in ORACLE_RUNTIME_CONTEXT

        seed["required_ready"] = all(
            seed[key]
            for key in (
                "event_bus",
                "qbit",
                "qbit_dialer",
                "qbit_queue_loop",
                "heartbeat",
                "track_system",
                "device_manager",
                "module_registry",
                "seed_core",
            )
        )

        ORACLE_STATE["seed_visible"] = True

    return dict(ORACLE_RUNTIME_CONTEXT)


def report_seed_modules(modules=None, *, nodes=None, status="ONLINE"):
    """Accept the authoritative Main3 module/node inventory for Oracle observation."""
    module_map = modules if isinstance(modules, dict) else {}
    node_list = list(nodes or []) if isinstance(nodes, (list, tuple, set)) else []
    now = time.time()

    with _STATE_LOCK:
        for name, value in module_map.items():
            loaded = bool(value)
            ORACLE_STATE["modules"][str(name)] = {
                "loaded": loaded,
                "last_seen": now,
                "reason": None if loaded else "MAIN3_OFFLINE",
                "source": "main3",
                "status": status if loaded else "OFFLINE",
            }

        ORACLE_STATE["last_report"] = {
            "source": "main3",
            "timestamp": now,
            "status": status,
            "modules_online": sum(1 for value in module_map.values() if value),
            "modules_total": len(module_map),
            "nodes_reported": len(node_list),
            "nodes": [str(node) for node in node_list[:1000]],
        }

    logger.info(
        "Main3 module report received | online=%d/%d | nodes=%d",
        sum(1 for value in module_map.values() if value),
        len(module_map),
        len(node_list),
    )
    return dict(ORACLE_STATE["last_report"])


# ==============================================================================
# SREGISTRY REGISTRATION
# ==============================================================================

def register_oracle_node() -> bool:
    """
    Register Oracle with the authoritative SRegistry.

    Registration only describes Oracle.
    It does not construct or activate SEED runtime components.
    """

    if not callable(register_node):
        return False

    try:
        register_node(
            name="oracle.kernel",
            path=THIS_PATH,
            parent=THIS_PATH.parent,
            group="mentor",
            role="ai-os-consciousness",
            update_domain="oracle-runtime",
            capabilities=[
                "observation",
                "diagnostics",
                "repair_proposal",
                "stability_gate",
                "thought_loop_input",
            ],
            metadata={
                "architecture": "ORACLE_4",
                "runtime_owner": "authoritative_boot",
                "command_authority": "QbitDialer",
                "task_constructor": "QbitDialer.create_task",
                "command_admission": "QbitDialer.submit_command",
                "transport": "HeartbeatEmitter",
                "queue": "QbitQueueLoop",
                "registry": "SRegistry",
                "direct_execution": False,
            },
        )

        with _STATE_LOCK:
            ORACLE_STATE["connected"] = True

        logger.info(
            "Oracle registered with authoritative SRegistry"
        )

        return True

    except Exception as exc:
        logger.debug(
            "Oracle registry registration deferred: %s",
            exc,
        )

        return False


# Register metadata only.
register_oracle_node()


# ==============================================================================
# STATE HELPERS
# ==============================================================================

def _set_lifecycle(
    state,
    *,
    status=None,
    ready=None,
    started=None,
    stopping=None,
    stopped=None,
):
    with _STATE_LOCK:
        lifecycle = ORACLE_STATE["lifecycle"]

        lifecycle["state"] = state
        lifecycle["state_since"] = time.time()

        if status is not None:
            lifecycle["status"] = status

        if ready is not None:
            lifecycle["ready"] = ready

        if started is not None:
            lifecycle["started"] = started

        if stopping is not None:
            lifecycle["stopping"] = stopping

        if stopped is not None:
            lifecycle["stopped"] = stopped


def _set_auto_state(
    state,
    status=None,
    reason=None,
):
    with _STATE_LOCK:
        auto = ORACLE_STATE["auto_modules"]

        auto["state"] = state

        if status is not None:
            auto["status"] = status

        if reason is not None:
            auto["last_reason"] = reason


# ==============================================================================
# SAFE EMIT
# ==============================================================================

def ensure_emit(obj):
    if obj is None:
        return

    try:
        emit = getattr(obj, "emit", None)

        if not callable(emit):
            setattr(
                obj,
                "emit",
                lambda *args, **kwargs: None,
            )

    except Exception:
        pass


# ==============================================================================
# MODULE / DEPENDENCY GRAPH
# ==============================================================================

def record_module(
    name,
    *,
    loaded,
    reason=None,
    source="oracle",
):
    with _STATE_LOCK:
        entry = ORACLE_STATE["modules"].setdefault(
            name,
            {},
        )

        entry.update(
            {
                "loaded": bool(loaded),
                "last_seen": time.time(),
                "reason": reason,
                "source": source,
            }
        )


def record_dependency(src, dst):
    with _STATE_LOCK:
        graph = ORACLE_STATE["dependency_graph"]

        current = graph.setdefault(
            src,
            [],
        )

        if dst not in current:
            current.append(dst)


# ==============================================================================
# SAFE IMPORT
# ==============================================================================

def safe_import(
    fqmn,
    *,
    auto=False,
):
    if auto and not auto_module_gate_open():
        record_module(
            fqmn,
            loaded=False,
            reason="AUTO_MODULE_GATE_CLOSED",
            source="auto-loader",
        )

        return None

    try:
        mod = importlib.import_module(fqmn)

        ensure_emit(mod)

        record_module(
            fqmn,
            loaded=True,
            source="auto-loader" if auto else "oracle",
        )

        return mod

    except Exception as exc:
        reason = f"{type(exc).__name__}: {exc}"

        record_module(
            fqmn,
            loaded=False,
            reason=reason,
            source="auto-loader" if auto else "oracle",
        )

        with _STATE_LOCK:
            ORACLE_STATE["failures"].append(
                {
                    "module": fqmn,
                    "reason": reason,
                    "time": time.time(),
                    "source": "auto-loader" if auto else "oracle",
                }
            )

            ORACLE_STATE["errors_seen"] += 1

        logger.warning(
            "Safe import failed: %s | %s",
            fqmn,
            reason,
        )

        return None


# ==============================================================================
# SEED DISCOVERY
# ==============================================================================

def discover_seed():
    # Prefer the already-running authoritative Main3 module.
    # Importing seed_init_full here would risk constructing a
    # second runtime while Oracle is merely trying to observe SEED.
    seed = None

    for module_name in ("main3", "__main__"):
            candidate = sys.modules.get(module_name)
            candidate_file = getattr(
                candidate,
                "__file__",
                "",
            ) if candidate is not None else ""
            if (
                candidate is not None
                and str(candidate_file).lower().endswith("main3.py")
            ):
                seed = candidate
                break

    if seed is None:
        try:
            seed = importlib.import_module(
                "seed_init_full"
            )

        except Exception as exc:
            with _STATE_LOCK:
                ORACLE_STATE["seed_visible"] = False
                ORACLE_STATE["seed"]["package_visible"] = False

            record_module(
                "seed_init_full",
                loaded=False,
                reason=str(exc),
            )

            return None

    with _STATE_LOCK:
        ORACLE_STATE["seed_visible"] = True
        ORACLE_STATE["seed"]["package_visible"] = True

    record_module(
        "seed_init_full",
        loaded=True,
    )

    checks = {
        "core_visible": [
            "seed.core",
        ],
        "event_bus": [
            "seed.core.event_bus",
        ],
        "qbit": [
            "seed.core.qbit",
            "seed.core.qbit.qbit",
        ],
        "qbit_dialer": [
            "seed.core.dialers.qbit_dialer",
        ],
        "qbit_queue_loop": [
            "seed.core.emitters.qbit_queue_loop",
        ],
        "heartbeat": [
            "seed.core.heartbeat",
            "seed.core.heartbeat.Heartbeat",
        ],
        "track_system": [
            "seed.core.track_system",
        ],
        "device_manager": [
            "seed.core.device_manager",
            "seed.systemutils.device_manager",
        ],
        "module_registry": [
            "seed.skills.module_registry",
            "seed.core.module_registry",
        ],
        "seed_core": [
            "seed.core",
        ],
    }

    for key, candidates in checks.items():
        # When Main3 has supplied authoritative live references,
        # runtime identity is the source of truth. Do not overwrite
        # healthy live state with import-table visibility.
        if ORACLE_RUNTIME_CONTEXT and key in ORACLE_RUNTIME_CONTEXT:
            visible = ORACLE_RUNTIME_CONTEXT.get(key) is not None
        else:
            visible = any(
                candidate in sys.modules
                for candidate in candidates
            )

        with _STATE_LOCK:
            ORACLE_STATE["seed"][key] = visible

        if visible:
            for candidate in candidates:
                if candidate in sys.modules:
                    record_dependency(
                        "seed",
                        candidate,
                    )
                    break

    core = ORACLE_RUNTIME_CONTEXT.get("seed_core") if ORACLE_RUNTIME_CONTEXT else None
    if core is None:
        core = (
            getattr(seed, "SEEDCore", None)
            or getattr(seed, "seed_core", None)
            or getattr(seed, "core", None)
        )

    if core is not None:
        with _STATE_LOCK:
            ORACLE_STATE["seed"]["seed_core"] = True

        record_dependency(
            "seed",
            "SEEDCore",
        )

    return seed


# ==============================================================================
# OBJECT DISCOVERY
# ==============================================================================

def _find_seed_object(names):
    seed = sys.modules.get("seed_init_full")

    if seed:
        for name in names:
            try:
                value = getattr(
                    seed,
                    name,
                    None,
                )

                if value is not None:
                    return value

            except Exception:
                pass

    for module_name, module in list(
        sys.modules.items()
    ):
        if not module_name.startswith("seed"):
            continue

        if module is None:
            continue

        for name in names:
            try:
                value = getattr(
                    module,
                    name,
                    None,
                )

                if value is not None:
                    return value

            except Exception:
                pass

    return None


# ==============================================================================
# RUNTIME READINESS
# ==============================================================================

def _object_ready(obj):
    if obj is None:
        return False

    try:
        if getattr(obj, "stopped", False):
            return False

        if getattr(obj, "shutdown_flag", False):
            return False

        if getattr(obj, "stopping", False):
            return False

    except Exception:
        pass

    try:
        if getattr(obj, "ready", None) is True:
            return True
    except Exception:
        pass

    try:
        state = getattr(
            obj,
            "state",
            None,
        )

        if isinstance(state, str):
            if state.upper() in {
                "READY",
                "ONLINE",
                "RUNNING",
                "ACTIVE",
                "STABLE",
            }:
                return True

    except Exception:
        pass

    try:
        if (
            hasattr(obj, "running")
            and getattr(obj, "running") is True
        ):
            return True
    except Exception:
        pass

    try:
        if (
            getattr(obj, "ready", False) is True
            and callable(
                getattr(obj, "emit", None)
            )
        ):
            return True
    except Exception:
        pass

    return False


# ==============================================================================
# SEED READINESS GATE
# ==============================================================================

def evaluate_seed_gate():
    now = time.time()

    seed = discover_seed()

    with _STATE_LOCK:
        ORACLE_STATE["lifecycle"]["last_gate_check"] = now

    if seed is None:
        with _STATE_LOCK:
            lifecycle = ORACLE_STATE["lifecycle"]

            lifecycle["seed_ready"] = False
            lifecycle["seed_stable"] = False
            lifecycle["stable_since"] = None
            lifecycle["stable_cycles"] = 0
            lifecycle["last_gate_reason"] = "SEED_NOT_VISIBLE"

        return False

    runtime = ORACLE_RUNTIME_CONTEXT

    if runtime:
        event_bus = runtime.get("event_bus")
        qbit = runtime.get("qbit")
        qbit_dialer = runtime.get("qbit_dialer")
        queue_loop = runtime.get("qbit_queue_loop")
        heartbeat = runtime.get("heartbeat")
        track_system = runtime.get("track_system")
        device_manager = runtime.get("device_manager")
        module_registry = runtime.get("module_registry")
        seed_core = runtime.get("seed_core")
    else:
        event_bus = _find_seed_object(
            [
                "EVENT_BUS",
                "event_bus",
                "EventBus",
            ]
        )

        qbit = _find_seed_object(
            [
                "qbit",
                "Qbit",
                "qbit_instance",
            ]
        )

        qbit_dialer = _find_seed_object(
            [
                "qbit_dialer",
                "QbitDialer",
                "dialer",
            ]
        )

        queue_loop = _find_seed_object(
            [
                "qbit_queue_loop",
                "queue_loop",
                "QbitQueueLoop",
            ]
        )

        heartbeat = _find_seed_object(
            [
                "heartbeatemitter",
                "heartbeat_emitter",
                "HeartbeatEmitter",
                "heartbeat",
            ]
        )

        track_system = _find_seed_object(
            [
                "track_system",
                "TrackSystem",
            ]
        )

        device_manager = _find_seed_object(
            [
                "device_manager",
                "DeviceManager",
            ]
        )

        module_registry = _find_seed_object(
            [
                "module_registry",
                "ModuleRegistry",
            ]
        )

        seed_core = _find_seed_object(
            [
                "seedcore",
                "seed_core",
                "SEEDCore",
            ]
        )

    # --------------------------------------------------------------------------
    # SEEDCore
    # --------------------------------------------------------------------------

    core_ready = False

    if seed_core is not None:
        try:
            state = getattr(seed_core, "state", None)
            status = getattr(seed_core, "status", None)
            lifecycle_state = getattr(seed_core, "lifecycle_state", None)

            for value in (state, status, lifecycle_state):
                if isinstance(value, str) and value.upper() in {
                    "READY", "ONLINE", "RUNNING", "STABLE",
                }:
                    core_ready = True
                    break

            if not core_ready:
                core_ready = any(
                    bool(getattr(seed_core, attr, False))
                    for attr in ("ready", "online", "running", "boot_complete")
                )

            # Main3 is authoritative. A live bound reference is enough
            # to establish identity; readiness is still checked above.
            if not core_ready and ORACLE_RUNTIME_CONTEXT.get("seed_core") is seed_core:
                core_ready = bool(
                    ORACLE_RUNTIME_CONTEXT.get("seed_core") is not None
                    and ORACLE_RUNTIME_CONTEXT.get("module_registry") is not None
                )

        except Exception:
            core_ready = False

    # --------------------------------------------------------------------------
    # EventBus
    # --------------------------------------------------------------------------

    event_ready = False

    if event_bus is not None:
        try:
            event_ready = bool(
                getattr(
                    event_bus,
                    "ready",
                    False,
                )
            )

            if not event_ready:
                event_ready = callable(
                    getattr(
                        event_bus,
                        "emit",
                        None,
                    )
                )

        except Exception:
            event_ready = False

    # --------------------------------------------------------------------------
    # Queue
    # --------------------------------------------------------------------------

    queue_ready = _object_ready(
        queue_loop
    )

    # --------------------------------------------------------------------------
    # Qbit
    # --------------------------------------------------------------------------

    qbit_ready = qbit is not None

    # --------------------------------------------------------------------------
    # QbitDialer
    # --------------------------------------------------------------------------

    dialer_ready = False

    if qbit_dialer is not None:
        try:
            dialer_ready = bool(
                getattr(
                    qbit_dialer,
                    "_initialized",
                    False,
                )
            )

            if not dialer_ready:
                dialer_ready = bool(
                    getattr(
                        qbit_dialer,
                        "running",
                        False,
                    )
                )

            if not dialer_ready:
                dialer_ready = bool(
                    getattr(
                        qbit_dialer,
                        "_authority_ready",
                        False,
                    )
                )

            # create_task is part of the locked Oracle contract.
            if not dialer_ready:
                dialer_ready = callable(
                    getattr(
                        qbit_dialer,
                        "create_task",
                        None,
                    )
                )

        except Exception:
            dialer_ready = False

    # --------------------------------------------------------------------------
    # Heartbeat / Track / Device / Registry
    # --------------------------------------------------------------------------

    heartbeat_ready = heartbeat is not None

    track_ready = track_system is not None

    device_ready = device_manager is not None

    registry_ready = module_registry is not None

    required = {
        "event_bus": event_ready,
        "qbit": qbit_ready,
        "qbit_dialer": dialer_ready,
        "qbit_queue_loop": queue_ready,
        "heartbeat": heartbeat_ready,
        "track_system": track_ready,
        "device_manager": device_ready,
        "module_registry": registry_ready,
        "seed_core": core_ready,
    }

    with _STATE_LOCK:
        for key, value in required.items():
            ORACLE_STATE["seed"][key] = bool(value)

        all_ready = all(
            required.values()
        )

        ORACLE_STATE["seed"]["required_ready"] = all_ready

        ORACLE_STATE[
            "lifecycle"
        ]["seed_ready"] = all_ready

    if not all_ready:
        missing = [
            key
            for key, value in required.items()
            if not value
        ]

        with _STATE_LOCK:
            lifecycle = ORACLE_STATE["lifecycle"]

            lifecycle["last_gate_reason"] = (
                "WAITING_FOR: "
                + ", ".join(missing)
            )

            lifecycle["seed_stable"] = False
            lifecycle["stable_since"] = None
            lifecycle["stable_cycles"] = 0

        return False

    # --------------------------------------------------------------------------
    # Stability timer
    # --------------------------------------------------------------------------

    with _STATE_LOCK:
        lifecycle = ORACLE_STATE["lifecycle"]

        if lifecycle["stable_since"] is None:
            lifecycle["stable_since"] = now
            lifecycle["stable_cycles"] = 1
        else:
            lifecycle["stable_cycles"] += 1

        stable_since = lifecycle["stable_since"]
        stable_cycles = lifecycle["stable_cycles"]

    stable_time = now - stable_since

    stable = (
        stable_cycles
        >= ORACLE_CONFIG[
            "stability_cycles_required"
        ]
        and stable_time
        >= ORACLE_CONFIG[
            "stability_window_sec"
        ]
    )

    with _STATE_LOCK:
        lifecycle = ORACLE_STATE["lifecycle"]

        lifecycle["seed_stable"] = stable

        if stable:
            lifecycle["last_gate_reason"] = (
                "SEED_STABLE"
            )
        else:
            lifecycle["last_gate_reason"] = (
                f"STABILIZING "
                f"cycles={stable_cycles} "
                f"time={stable_time:.1f}s"
            )

    return stable


# ==============================================================================
# AUTO MODULE GATE
# ==============================================================================

def auto_module_gate_ready():
    with _STATE_LOCK:
        lifecycle = ORACLE_STATE["lifecycle"]
        seed = ORACLE_STATE["seed"]

        if lifecycle["stopping"]:
            return False

        if lifecycle["stopped"]:
            return False

        if not ORACLE_STATE[
            "auto_modules"
        ]["enabled"]:
            return False

        if lifecycle["state"] != ORACLE_STABLE:
            return False

        if not lifecycle["ready"]:
            return False

        if not lifecycle["seed_ready"]:
            return False

        if not lifecycle["seed_stable"]:
            return False

        required = (
            seed["event_bus"],
            seed["qbit"],
            seed["qbit_dialer"],
            seed["qbit_queue_loop"],
            seed["heartbeat"],
            seed["track_system"],
            seed["module_registry"],
            seed["seed_core"],
        )

        return all(required)


def auto_module_gate_open():
    with _STATE_LOCK:
        lifecycle = ORACLE_STATE["lifecycle"]
        auto = ORACLE_STATE["auto_modules"]

        if _STOP_EVENT.is_set():
            return False

        if not auto["enabled"]:
            return False

        if ORACLE_STATE["limp_mode"]:
            return False

        if lifecycle["stopping"]:
            return False

        if lifecycle["stopped"]:
            return False

        if not lifecycle["seed_ready"]:
            return False

        if not lifecycle["seed_stable"]:
            return False

        if not auto["gate_open"]:
            return False

        return True


# ==============================================================================
# OPEN AUTO MODULE GATE
# ==============================================================================

def open_auto_module_gate():
    # Gate opening is lifecycle-controlled, never forced.
    # It requires the full SEED dependency set and stability window.
    if not evaluate_seed_gate():
        _set_auto_state(
            AUTO_WAITING_FOR_STABILITY,
            "WAITING_FOR_STABILITY",
            ORACLE_STATE["lifecycle"][
                "last_gate_reason"
            ],
        )

        return False

    with _STATE_LOCK:
        ORACLE_STATE[
            "auto_modules"
        ]["gate_open"] = True

    _set_lifecycle(
        ORACLE_STABLE,
        status="SEED_STABLE_ORACLE_READY",
        ready=True,
    )

    _set_auto_state(
        AUTO_READY,
        "READY",
        "SEED_STABLE",
    )

    logger.info(
        "AUTO MODULE GATE OPEN | SEED READY + STABLE"
    )

    return True


# ==============================================================================
# LOCAL MODULE DISCOVERY
# ==============================================================================

def discover_local_modules(
    root=ORACLE_ROOT,
    base_package=__name__,
):
    discovered = []

    for r, d, files in os.walk(root):
        rel = Path(r).relative_to(root)

        pkg = (
            base_package
            if not rel.parts
            else base_package
            + "."
            + ".".join(rel.parts)
        )

        for file in files:
            if not file.endswith(".py"):
                continue

            if file.startswith("_"):
                continue

            name = file[:-3]

            # Oracle runtime/modules contains timestamp-generated
            # auto_module_*.py artifacts. They only print a load message,
            # have no SEED runtime contract, and are not custom modules.
            # Keep the files intact for forensic history, but never
            # auto-import them as part of the live Oracle module set.
            if (
                "runtime" in rel.parts
                and "modules" in rel.parts
                and name.startswith("auto_module_")
            ):
                continue

            fqmn = f"{pkg}.{name}"

            discovered.append(fqmn)

            with _STATE_LOCK:
                ORACLE_STATE[
                    "modules"
                ].setdefault(
                    fqmn,
                    {
                        "discovered": True,
                        "loaded": False,
                        "active": False,
                        "blocked": True,
                        "reason": (
                            "AUTO_MODULE_GATE_CLOSED"
                        ),
                        "last_seen": time.time(),
                    },
                )

    with _STATE_LOCK:
        ORACLE_STATE[
            "auto_modules"
        ]["discovery_complete"] = True

    return discovered


# ==============================================================================
# AUTO MODULE ACTIVATION
# ==============================================================================

def activate_auto_modules():
    if not auto_module_gate_ready():
        with _STATE_LOCK:
            ORACLE_STATE[
                "auto_modules"
            ]["gate_open"] = False

        _set_auto_state(
            AUTO_BLOCKED,
            ORACLE_STATE["lifecycle"][
                "last_gate_reason"
            ]
            or "WAITING_FOR_SYSTEM_STABILITY",
        )

        return False

    with _STATE_LOCK:
        auto = ORACLE_STATE["auto_modules"]

        auto["gate_open"] = True
        auto["state"] = AUTO_RUNNING
        auto["status"] = "ACTIVATING_MODULES"
        auto["discovery_started"] = True
        auto["last_run"] = time.time()

    return True


def ui_module_allowed():
    with _STATE_LOCK:
        lifecycle = ORACLE_STATE["lifecycle"]

        return (
            lifecycle["state"] == ORACLE_STABLE
            and lifecycle["seed_stable"]
            and lifecycle["ready"]
        )


# ==============================================================================
# AUTO MODULE LOAD
# ==============================================================================

def run_auto_modules():
    if not auto_module_gate_open():
        return False

    modules = discover_local_modules()

    if not modules:
        _set_auto_state(
            AUTO_STABLE,
            "NO_NEW_MODULES",
        )

        return True

    _set_auto_state(
        AUTO_LOADING,
        "LOADING",
    )

    loaded = 0
    failed = 0

    batch_limit = ORACLE_CONFIG[
        "auto_module_batch_limit"
    ]

    for fqmn in modules[:batch_limit]:
        if _STOP_EVENT.is_set():
            break

        if not auto_module_gate_open():
            break

        existing = ORACLE_STATE[
            "modules"
        ].get(fqmn)

        if existing and existing.get("loaded"):
            continue

        mod = safe_import(
            fqmn,
            auto=True,
        )

        if mod is not None:
            loaded += 1

            with _STATE_LOCK:
                loaded_modules = ORACLE_STATE[
                    "auto_modules"
                ]["loaded"]

                if fqmn not in loaded_modules:
                    loaded_modules.append(fqmn)

        else:
            failed += 1

            with _STATE_LOCK:
                failed_modules = ORACLE_STATE[
                    "auto_modules"
                ]["failed"]

                if fqmn not in failed_modules:
                    failed_modules.append(fqmn)

    with _STATE_LOCK:
        auto = ORACLE_STATE["auto_modules"]

        auto["loaded_count"] += loaded
        auto["failed_count"] += failed
        auto["last_run"] = time.time()

    _set_auto_state(
        AUTO_STABLE,
        (
            f"COMPLETE | loaded={loaded} "
            f"failed={failed}"
        )
        if failed
        else f"COMPLETE | loaded={loaded}",
    )

    _set_lifecycle(
        ORACLE_STABLE,
        status="STABLE",
        ready=True,
    )

    return True


# ==============================================================================
# EVENT BUS ATTACHMENT
# ==============================================================================

def try_attach_event_bus():
    with _STATE_LOCK:
        if not ORACLE_STATE[
            "lifecycle"
        ]["seed_stable"]:
            return False

        if ORACLE_STATE[
            "event_bus_attached"
        ]:
            return True

    try:
        seed = sys.modules.get(
            "seed_init_full"
        )

        if seed is None:
            return False

        event_bus = (
            getattr(
                seed,
                "EVENT_BUS",
                None,
            )
            or getattr(
                seed,
                "event_bus",
                None,
            )
        )

        if event_bus is None:
            return False

        subscribe = getattr(
            event_bus,
            "subscribe",
            None,
        )

        if not callable(subscribe):
            return False

        def listener(
            evt,
            payload=None,
        ):
            receive_report(
                {
                    "event": evt,
                    "payload": payload,
                    "source": "event_bus",
                }
            )

        for event_name in (
            "SYSTEM_ERROR",
            "SYSTEM_WARNING",
            "SYSTEM_LIMP",
        ):
            try:
                subscribe(
                    event_name,
                    listener,
                )
            except Exception:
                pass

        with _STATE_LOCK:
            ORACLE_STATE[
                "event_bus_attached"
            ] = True

        record_dependency(
            "oracle",
            "seed.core.event_bus",
        )

        logger.info(
            "Oracle EventBus attached after SEED stability gate"
        )

        return True

    except Exception as exc:
        logger.debug(
            "Oracle EventBus attachment deferred: %s",
            exc,
        )

        return False


# ==============================================================================
# REMOTE REGISTRY
# ==============================================================================

def update_remote_registry(
    url=(
        "https://raw.githubusercontent.com/"
        "SEED-AI/modules/main/modules.json"
    ),
):
    with _STATE_LOCK:
        if not ORACLE_STATE[
            "lifecycle"
        ]["seed_stable"]:
            return False

        if not ORACLE_CONFIG[
            "remote_registry_enabled"
        ]:
            return False

    if _STOP_EVENT.is_set():
        return False

    try:
        with urlopen(
            url,
            timeout=ORACLE_CONFIG[
                "remote_registry_timeout_sec"
            ],
        ) as response:
            registry = json.load(response)

        with _STATE_LOCK:
            ORACLE_STATE[
                "remote_registry"
            ] = registry

        record_dependency(
            "oracle",
            "remote_registry",
        )

        return True

    except Exception:
        return False


# ==============================================================================
# REPORT / ANALYSIS
# ==============================================================================

def receive_report(report):
    if not isinstance(report, dict):
        report = {
            "payload": report,
        }

    with _STATE_LOCK:
        ORACLE_STATE[
            "last_report"
        ] = report

    advice = analyze(report)

    with _STATE_LOCK:
        ORACLE_STATE[
            "last_advice"
        ] = advice

    return advice


def analyze(report):
    findings = []
    actions = []

    if report.get("event") == "SYSTEM_LIMP":
        with _STATE_LOCK:
            ORACLE_STATE[
                "limp_mode"
            ] = True

        findings.append(
            "limp_mode"
        )

        actions.append(
            "pause auto modules, reduce load, preserve state"
        )

        pause_auto_modules(
            "SYSTEM_LIMP"
        )

    if "exception" in report:
        findings.append(
            "runtime_exception"
        )

        actions.append(
            "trace dependency chain, isolate origin"
        )

    return {
        "time": time.time(),
        "findings": findings,
        "actions": actions,
    }


# ==============================================================================
# LIMP MODE CONTROL
# ==============================================================================

def pause_auto_modules(
    reason="PAUSED",
):
    with _STATE_LOCK:
        ORACLE_STATE[
            "auto_modules"
        ]["gate_open"] = False

    _set_auto_state(
        AUTO_PAUSED,
        "PAUSED",
        reason,
    )

    logger.warning(
        "Oracle auto-module loader PAUSED | %s",
        reason,
    )


def resume_auto_modules():
    if _STOP_EVENT.is_set():
        return False

    with _STATE_LOCK:
        ORACLE_STATE[
            "limp_mode"
        ] = False

    if not evaluate_seed_gate():
        return False

    return open_auto_module_gate()


# ==============================================================================
# STATE PERSISTENCE
# ==============================================================================

def save_state():
    try:
        STATE_FILE.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        with _STATE_LOCK:
            snapshot = json.loads(
                json.dumps(
                    ORACLE_STATE,
                    default=list,
                )
            )

        tmp_file = STATE_FILE.with_suffix(
            ".tmp"
        )

        with tmp_file.open(
            "w",
            encoding="utf-8",
        ) as handle:
            json.dump(
                snapshot,
                handle,
                indent=2,
                default=list,
            )

        try:
            tmp_file.replace(
                STATE_FILE
            )

        except Exception:
            with STATE_FILE.open(
                "w",
                encoding="utf-8",
            ) as handle:
                json.dump(
                    snapshot,
                    handle,
                    indent=2,
                    default=list,
                )

    except Exception as exc:
        logger.debug(
            "Oracle state persistence failed: %s",
            exc,
        )


# ==============================================================================
# HEARTBEAT / SUPERVISOR LOOP
# ==============================================================================

def heartbeat():
    logger.info(
        "Oracle supervisor online | PASSIVE until SEED stable"
    )

    _set_lifecycle(
        ORACLE_WAITING_FOR_SEED,
        status="WAITING_FOR_SEED",
        ready=False,
        started=True,
    )

    while not _STOP_EVENT.is_set():
        with _STATE_LOCK:
            ORACLE_STATE[
                "heartbeat"
            ]["last_tick"] = time.time()

        try:
            # ------------------------------------------------------------------
            # Always observe.
            # ------------------------------------------------------------------

            discover_seed()

            # ------------------------------------------------------------------
            # Always reevaluate readiness while not stable.
            # ------------------------------------------------------------------

            if not ORACLE_STATE[
                "limp_mode"
            ]:
                evaluate_seed_gate()

            # ------------------------------------------------------------------
            # Limp mode.
            # ------------------------------------------------------------------

            if ORACLE_STATE["limp_mode"]:
                pause_auto_modules(
                    "LIMP_MODE"
                )

                _set_lifecycle(
                    ORACLE_LIMPMODE,
                    status="LIMP_MODE",
                    ready=False,
                )

            # ------------------------------------------------------------------
            # Waiting for SEED.
            # ------------------------------------------------------------------

            elif not ORACLE_STATE[
                "lifecycle"
            ]["seed_ready"]:

                _set_lifecycle(
                    ORACLE_WAITING_FOR_SEED,
                    status="WAITING_FOR_SEED",
                    ready=False,
                )

                _set_auto_state(
                    AUTO_WAITING_FOR_SEED,
                    "WAITING_FOR_SEED",
                    ORACLE_STATE[
                        "lifecycle"
                    ]["last_gate_reason"],
                )

            # ------------------------------------------------------------------
            # Waiting for stability.
            # ------------------------------------------------------------------

            elif not ORACLE_STATE[
                "lifecycle"
            ]["seed_stable"]:

                _set_lifecycle(
                    ORACLE_WAITING_FOR_STABILITY,
                    status="WAITING_FOR_STABILITY",
                    ready=False,
                )

                _set_auto_state(
                    AUTO_WAITING_FOR_STABILITY,
                    "WAITING_FOR_STABILITY",
                    ORACLE_STATE[
                        "lifecycle"
                    ]["last_gate_reason"],
                )

            # ------------------------------------------------------------------
            # Stable.
            # ------------------------------------------------------------------

            else:
                if not ORACLE_STATE[
                    "auto_modules"
                ]["gate_open"]:
                    open_auto_module_gate()

                if auto_module_gate_open():
                    try_attach_event_bus()

                    run_auto_modules()

                    update_remote_registry()

            save_state()

        except Exception as exc:
            with _STATE_LOCK:
                ORACLE_STATE[
                    "errors_seen"
                ] += 1

                ORACLE_STATE[
                    "failures"
                ].append(
                    {
                        "module": "oracle.heartbeat",
                        "reason": str(exc),
                        "time": time.time(),
                    }
                )

            logger.exception(
                "Oracle supervisor cycle failure"
            )

        _STOP_EVENT.wait(
            ORACLE_CONFIG[
                "heartbeat_cycle_sec"
            ]
            * ORACLE_STATE[
                "heartbeat"
            ]["adaptive_factor"]
        )

    _set_lifecycle(
        ORACLE_STOPPED,
        status="STOPPED",
        ready=False,
        stopped=True,
    )

    _set_auto_state(
        AUTO_STOPPED,
        "STOPPED",
    )

    logger.info(
        "Oracle supervisor offline"
    )


# ==============================================================================
# START
# ==============================================================================

def start_oracle():
    global _HEARTBEAT_THREAD

    with _STATE_LOCK:
        lifecycle = ORACLE_STATE[
            "lifecycle"
        ]

        if lifecycle["started"]:
            return False

        if lifecycle["stopped"]:
            return False

        ORACLE_STATE[
            "connected"
        ] = True

        ORACLE_STATE[
            "heartbeat"
        ]["active"] = True

    _STOP_EVENT.clear()

    _HEARTBEAT_THREAD = threading.Thread(
        target=heartbeat,
        daemon=True,
        name="ORACLE-SUPERVISOR",
    )

    _HEARTBEAT_THREAD.start()

    logger.info(
        "Oracle online | lifecycle-gated | auto-modules gated"
    )

    return True


# ==============================================================================
# STOP
# ==============================================================================

def stop_oracle():
    with _STATE_LOCK:
        lifecycle = ORACLE_STATE[
            "lifecycle"
        ]

        if lifecycle["stopped"]:
            return

        lifecycle["stopping"] = True

        ORACLE_STATE[
            "heartbeat"
        ]["active"] = False

        ORACLE_STATE[
            "auto_modules"
        ]["gate_open"] = False

    _set_lifecycle(
        ORACLE_STOPPING,
        status="STOPPING",
        ready=False,
        stopping=True,
    )

    _set_auto_state(
        AUTO_STOPPED,
        "STOPPING",
    )

    _STOP_EVENT.set()

    thread = _HEARTBEAT_THREAD

    if (
        thread is not None
        and thread.is_alive()
        and thread is not threading.current_thread()
    ):
        thread.join(
            timeout=3.0
        )

    with _STATE_LOCK:
        ORACLE_STATE[
            "connected"
        ] = False

        ORACLE_STATE[
            "lifecycle"
        ]["stopping"] = False

        ORACLE_STATE[
            "lifecycle"
        ]["stopped"] = True

    save_state()

    logger.info(
        "Oracle stopped"
    )


# ==============================================================================
# INITIALIZATION
# ==============================================================================

logger.info(
    "Oracle kernel initializing | lifecycle-gated"
)


# ==============================================================================
# PUBLIC ORACLE OBJECT
# ==============================================================================

ORACLE = None

if Oracle is not None:
    try:
        ORACLE = Oracle()

        logger.info(
            "Oracle instance created"
        )

    except Exception as exc:
        logger.warning(
            "Oracle instance creation deferred: %s",
            exc,
        )

        ORACLE = None


# ==============================================================================
# START OBSERVER
# ==============================================================================

start_oracle()


# ==============================================================================
# OPTIONAL WILL
# ==============================================================================

def _attach_will_when_ready():
    if attach_will is None:
        return

    if ORACLE is None:
        return

    if not auto_module_gate_open():
        return

    try:
        attach_will(
            ORACLE
        )

        record_dependency(
            "oracle.kernel",
            "oracle_will",
        )

        logger.info(
            "Oracle Will attached after SEED stability gate"
        )

    except Exception as exc:
        with _STATE_LOCK:
            ORACLE_STATE[
                "errors_seen"
            ] += 1

        logger.debug(
            "Oracle Will attachment deferred: %s",
            exc,
        )


# ==============================================================================
# PUBLIC EXPORTS
# ==============================================================================

__all__ = [
    "ORACLE",
    "ORACLE_STATE",

    "Oracle",
    "ODecoder",
    "OScheduler",
    "OLessons",
    "OModules",
    "OracleState",
    "OracleLearning",

    "receive_report",
    "analyze",

    "discover_seed",
    "discover_local_modules",

    "safe_import",

    "evaluate_seed_gate",
    "auto_module_gate_ready",
    "auto_module_gate_open",
    "open_auto_module_gate",

    "run_auto_modules",

    "pause_auto_modules",
    "resume_auto_modules",

    "start_oracle",
    "stop_oracle",

    "register_oracle_node",
]