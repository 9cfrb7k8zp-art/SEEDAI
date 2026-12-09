# =====================================================================
# FILE: __init__.py
# PATH: C:\SEED_ROOT\SRegistry\__init__.py
#
# SEED KERNEL REGISTRY
#
# AUTHORITATIVE REGISTRY STATE
#
# PURPOSE
# -------
# Central authoritative registry for SEED runtime discovery,
# registration, lifecycle state, package visibility, capabilities,
# services, modules, and runtime connection metadata.
#
# ARCHITECTURE
#
#                    FILESYSTEM / PACKAGE DISCOVERY
#                                  |
#                                  v
#                         +------------------+
#                         |    SRegistry     |
#                         | authoritative    |
#                         | discovery state  |
#                         +--------+---------+
#                                  |
#              +-------------------+-------------------+
#              |                   |                   |
#              v                   v                   v
#            nodes              modules            services
#              |                   |                   |
#              +-------------------+-------------------+
#                                  |
#                                  v
#                           registry events
#                                  |
#                                  v
#                            Qbit pipeline
#                                  |
#                                  v
#                             QbitDialer
#
# IMPORTANT
# ---------
# SRegistry DOES NOT:
#
#   - own QbitDialer
#   - import QbitDialer
#   - create Qbit objects
#   - create queues
#   - create EventBus
#   - create runtime loops
#
# SRegistry provides the DATA / DISCOVERY boundary.
#
# Dynamic discovery is intentionally filesystem/package based so
# future SEED packages can become visible without hard-coding their
# names into this registry.
#
# Runtime ownership remains with the authoritative boot path.
#
# VERSION:
#   3.0.0
#
# BUILD:
#   DYNAMIC-DISCOVERY-AUTHORITATIVE-REGISTRY
# =====================================================================

from __future__ import annotations

import sys
import json
import logging
import traceback
import threading
import inspect
import asyncio

from pathlib import Path
from datetime import datetime
from typing import Optional, Any, Callable, Iterable


# ---------------------------------------------------------------------
# 0. ROOT / STATE FILES
# ---------------------------------------------------------------------

try:
    from seed.kernel_paths import RUNTIME_STATE_FILE
except Exception:
    RUNTIME_STATE_FILE = (
        Path.home() / ".seed_runtime_state.json"
    )


# C:\SEED_ROOT\SRegistry\__init__.py
# parent      = C:\SEED_ROOT\SRegistry
# parent.parent = C:\SEED_ROOT
SEED_ROOT = Path(__file__).resolve().parent.parent


SEED_REGISTRY_ROOT = (
    SEED_ROOT
    / "SRegistry"
    / "registry"
)

SEED_RLOGS = (
    SEED_REGISTRY_ROOT
    / "rlogs"
)

SEED_RTEMP = (
    SEED_REGISTRY_ROOT
    / "rtemp"
)

STATE_FILE = Path(
    RUNTIME_STATE_FILE
)


for folder in (
    SEED_REGISTRY_ROOT,
    SEED_RLOGS,
    SEED_RTEMP,
):
    folder.mkdir(
        parents=True,
        exist_ok=True,
    )


if str(SEED_ROOT) not in sys.path:
    sys.path.insert(
        0,
        str(SEED_ROOT),
    )


# ---------------------------------------------------------------------
# 1. LOGGING
# ---------------------------------------------------------------------

logger = logging.getLogger(
    "SEED_REGISTRY"
)

if not logger.handlers:

    handler = logging.FileHandler(
        SEED_RLOGS / "seed_registry.log",
        encoding="utf-8",
    )

    formatter = logging.Formatter(
        "[%(levelname)s] %(asctime)s | "
        "%(name)s | %(message)s"
    )

    handler.setFormatter(
        formatter
    )

    logger.addHandler(
        handler
    )

    logger.addHandler(
        logging.StreamHandler(
            sys.stdout
        )
    )

    logger.setLevel(
        logging.INFO
    )

    logger.propagate = False


logger.info(
    "[BOOT] Initializing SEED kernel registry"
)


# ---------------------------------------------------------------------
# 2. REGISTRY LOCKS
#
# Registry state can be observed by HUD/runtime while another subsystem
# is registering or updating a node.
# ---------------------------------------------------------------------

_REGISTRY_LOCK = threading.RLock()

_QBIT_PIPELINE_LOCK = threading.RLock()


# ---------------------------------------------------------------------
# 3. QBIT / DATA PIPELINE HOOK
#
# NO QBIT IMPORT HERE.
#
# QbitDialer attaches a callable later during authoritative runtime
# wiring.
#
# SRegistry -> Qbit remains a DATA relationship.
# ---------------------------------------------------------------------

_QBIT_PIPELINE_SINK: Optional[
    Callable[[dict], Any]
] = None

_REGISTRY_SEQUENCE = 0


def attach_qbit_pipeline(
    sink: Optional[
        Callable[[dict], Any]
    ],
) -> None:

    global _QBIT_PIPELINE_SINK

    with _QBIT_PIPELINE_LOCK:
        _QBIT_PIPELINE_SINK = sink

    if sink is None:

        logger.info(
            "[QBIT] Registry pipeline detached"
        )

    else:

        logger.info(
            "[QBIT] Registry pipeline attached | consumer=%s",
            getattr(
                sink,
                "__qualname__",
                repr(sink),
            ),
        )


def get_qbit_pipeline_state() -> dict:

    with _QBIT_PIPELINE_LOCK:

        sink = _QBIT_PIPELINE_SINK

        return {
            "attached": sink is not None,
            "consumer": (
                getattr(
                    sink,
                    "__qualname__",
                    None,
                )
                if sink
                else None
            ),
            "source": "SRegistry",
        }


def _next_registry_sequence() -> int:

    global _REGISTRY_SEQUENCE

    with _QBIT_PIPELINE_LOCK:

        _REGISTRY_SEQUENCE += 1

        return _REGISTRY_SEQUENCE


def _emit_registry_event(
    event: str,
    *,
    data: Optional[dict] = None,
) -> None:

    with _QBIT_PIPELINE_LOCK:
        sink = _QBIT_PIPELINE_SINK

    if sink is None:
        return

    payload = {
        "source": "SRegistry",
        "event": event,
        "sequence": _next_registry_sequence(),
        "timestamp": datetime.utcnow().isoformat(),
        "data": data or {},
    }

    try:

        result = sink(
            payload
        )

        if inspect.isawaitable(
            result
        ):

            try:

                loop = (
                    asyncio.get_running_loop()
                )

            except RuntimeError:

                # Prevent an un-awaited coroutine warning.
                close = getattr(
                    result,
                    "close",
                    None,
                )

                if callable(close):
                    close()

                logger.debug(
                    "[QBIT] Async registry event "
                    "not delivered: no running loop"
                )

                return

            loop.create_task(
                result
            )

    except Exception as exc:

        with _REGISTRY_LOCK:

            SEED_KERNEL_REGISTRY[
                "errors"
            ].append(
                {
                    "context": "qbit_pipeline",
                    "event": event,
                    "error": str(exc),
                    "time": datetime.utcnow().isoformat(),
                }
            )

        logger.error(
            "[QBIT] Registry pipeline delivery failed: %s",
            exc,
        )


# ---------------------------------------------------------------------
# 4. KERNEL REGISTRY STATE
#
# SINGLE SOURCE OF TRUTH
#
# No subsystem names are hard-coded.
# ---------------------------------------------------------------------

SEED_KERNEL_REGISTRY: dict = {

    "boot_time":
        datetime.utcnow().isoformat(),

    "boot_state":
        "INITIALIZING",

    # ---------------------------------------------------------------
    # Dynamic node tree
    # ---------------------------------------------------------------

    "tree": {},

    # ---------------------------------------------------------------
    # Group indexes
    # ---------------------------------------------------------------

    "groups": {},

    # ---------------------------------------------------------------
    # Update-domain indexes
    # ---------------------------------------------------------------

    "update_domains": {},

    # ---------------------------------------------------------------
    # Registered modules
    # ---------------------------------------------------------------

    "modules": {},

    # ---------------------------------------------------------------
    # Registered services
    # ---------------------------------------------------------------

    "services": {},

    # ---------------------------------------------------------------
    # Capability index
    # ---------------------------------------------------------------

    "capabilities": {},

    # ---------------------------------------------------------------
    # Discovered packages
    #
    # Keyed by filesystem path.
    #
    # This allows future SEED package folders to appear in the
    # registry without requiring a hard-coded subsystem list.
    # ---------------------------------------------------------------

    "packages": {},

    # ---------------------------------------------------------------
    # Discovery state
    # ---------------------------------------------------------------

    "discovery": {
        "enabled": True,
        "root": str(
            SEED_ROOT
        ),
        "last_scan": None,
        "scan_count": 0,
        "packages_discovered": 0,
        "nodes_discovered": 0,
        "errors": [],
    },

    # ---------------------------------------------------------------
    # Registry errors
    # ---------------------------------------------------------------

    "errors": [],

    # ---------------------------------------------------------------
    # Registry lifecycle metadata
    # ---------------------------------------------------------------

    "registry": {

        "version":
            "3.0.0",

        "dynamic":
            True,

        "authoritative":
            True,

        "qbit_pipeline":
            True,

        "filesystem_discovery":
            True,

        "package_discovery":
            True,

        "last_change":
            None,

        "change_count":
            0,
    },
}


# ---------------------------------------------------------------------
# 5. INTERNAL HELPERS
# ---------------------------------------------------------------------

def _utc_now() -> str:
    return datetime.utcnow().isoformat()


def _resolve_path(
    path: Path | str,
) -> str:

    return str(
        Path(path).resolve()
    )


def _copy_dict(
    value: Any,
) -> dict:

    try:

        return json.loads(
            json.dumps(
                value,
                default=str,
            )
        )

    except Exception:

        return dict(
            value
        ) if isinstance(
            value,
            dict,
        ) else {}


def _touch_registry() -> None:

    registry_meta = (
        SEED_KERNEL_REGISTRY[
            "registry"
        ]
    )

    registry_meta[
        "last_change"
    ] = _utc_now()

    registry_meta[
        "change_count"
    ] += 1


def _add_index_member(
    index: dict,
    key: Optional[str],
    value: str,
) -> None:

    if not key:
        return

    members = index.setdefault(
        key,
        [],
    )

    if value not in members:
        members.append(
            value
        )


def _remove_index_member(
    index: dict,
    key: Optional[str],
    value: str,
) -> None:

    if not key:
        return

    members = index.get(
        key
    )

    if not members:
        return

    try:
        members.remove(
            value
        )
    except ValueError:
        pass

    if not members:
        index.pop(
            key,
            None,
        )


def _remove_capability_membership(
    registry_key: str,
    identifier: str,
    capabilities: Iterable[str],
) -> None:

    capability_index = (
        SEED_KERNEL_REGISTRY[
            "capabilities"
        ]
    )

    for capability in (
        capabilities or []
    ):

        members = capability_index.get(
            capability
        )

        if not members:
            continue

        try:
            members.remove(
                identifier
            )
        except ValueError:
            pass

        if not members:
            capability_index.pop(
                capability,
                None,
            )


def _add_capability_membership(
    identifier: str,
    capabilities: Iterable[str],
) -> None:

    capability_index = (
        SEED_KERNEL_REGISTRY[
            "capabilities"
        ]
    )

    for capability in (
        capabilities or []
    ):

        _add_index_member(
            capability_index,
            capability,
            identifier,
        )


# ---------------------------------------------------------------------
# 6. PACKAGE DISCOVERY
#
# This is the major expansion.
#
# SRegistry can discover package directories without importing their
# runtime code.
#
# That is deliberate.
#
# Discovery:
#
#     filesystem
#         |
#         v
#     package directory
#         |
#         v
#     __init__.py exists?
#         |
#         v
#     register package node
#
# The package can later establish actual runtime connections through
# its own __init__.py/runtime wiring.
# ---------------------------------------------------------------------

def discover_package(
    path: Path | str,
    *,
    parent: Optional[Path | str] = None,
    group: Optional[str] = None,
    role: str = "package",
    update_domain: Optional[str] = None,
    capabilities: Optional[list] = None,
    metadata: Optional[dict] = None,
) -> Optional[dict]:

    package_path = Path(
        path
    ).resolve()

    if not package_path.is_dir():
        return None

    init_file = (
        package_path
        / "__init__.py"
    )

    if not init_file.is_file():
        return None

    package_name = (
        package_path.name
    )

    package_metadata = dict(
        metadata or {}
    )

    package_metadata.update(
        {
            "package": True,
            "init_file": str(
                init_file
            ),
            "discovered": True,
            "discovery_method":
                "filesystem",
        }
    )

    register_node(
        name=package_name,
        path=package_path,
        parent=(
            Path(parent)
            if parent is not None
            else None
        ),
        group=group,
        role=role,
        update_domain=update_domain,
        state="DISCOVERED",
        capabilities=(
            list(capabilities)
            if capabilities is not None
            else [
                "python_package",
                "registry_discoverable",
            ]
        ),
        metadata=package_metadata,
    )

    with _REGISTRY_LOCK:

        package_record = {
            "name":
                package_name,

            "path":
                str(package_path),

            "init":
                str(init_file),

            "state":
                "DISCOVERED",

            "parent":
                (
                    str(
                        Path(parent).resolve()
                    )
                    if parent is not None
                    else None
                ),

            "discovered_at":
                _utc_now(),
        }

        SEED_KERNEL_REGISTRY[
            "packages"
        ][str(package_path)] = (
            package_record
        )

        SEED_KERNEL_REGISTRY[
            "discovery"
        ][
            "packages_discovered"
        ] = len(
            SEED_KERNEL_REGISTRY[
                "packages"
            ]
        )

        _touch_registry()

    _emit_registry_event(
        "PACKAGE_DISCOVERED",
        data=package_record,
    )

    logger.info(
        "[DISCOVERY] Package discovered: %s",
        package_name,
    )

    return _copy_dict(
        package_record
    )


def discover_packages(
    root: Path | str,
    *,
    recursive: bool = True,
    include_root: bool = True,
    group: Optional[str] = None,
) -> list:

    root_path = Path(
        root
    ).resolve()

    if not root_path.is_dir():

        logger.warning(
            "[DISCOVERY] Root does not exist: %s",
            root_path,
        )

        return []

    discovered = []

    if recursive:

        candidates = [
            p
            for p in root_path.rglob(
                "__init__.py"
            )
            if p.is_file()
        ]

        package_dirs = sorted(
            {
                p.parent
                for p in candidates
            },
            key=lambda p: (
                len(p.parts),
                str(p).lower(),
            ),
        )

    else:

        package_dirs = sorted(
            {
                p.parent
                for p in root_path.glob(
                    "*/__init__.py"
                )
                if p.is_file()
            },
            key=lambda p: str(
                p
            ).lower(),
        )

    if include_root:

        root_init = (
            root_path
            / "__init__.py"
        )

        if root_init.is_file():
            package_dirs.insert(
                0,
                root_path,
            )

    for package_dir in package_dirs:

        if package_dir == SEED_REGISTRY_ROOT:
            continue

        try:

            relative = package_dir.relative_to(
                root_path
            )

            depth = len(
                relative.parts
            )

            if depth == 0:

                parent = None

            else:

                parent = package_dir.parent

            package = discover_package(
                package_dir,
                parent=parent,
                group=group,
            )

            if package is not None:
                discovered.append(
                    package
                )

        except Exception as exc:

            error = {
                "context":
                    "package_discovery",

                "path":
                    str(package_dir),

                "error":
                    str(exc),

                "time":
                    _utc_now(),
            }

            with _REGISTRY_LOCK:

                SEED_KERNEL_REGISTRY[
                    "discovery"
                ][
                    "errors"
                ].append(
                    error
                )

                SEED_KERNEL_REGISTRY[
                    "errors"
                ].append(
                    error
                )

            logger.error(
                "[DISCOVERY] Failed: %s | %s",
                package_dir,
                exc,
            )

    with _REGISTRY_LOCK:

        discovery = (
            SEED_KERNEL_REGISTRY[
                "discovery"
            ]
        )

        discovery[
            "last_scan"
        ] = _utc_now()

        discovery[
            "scan_count"
        ] += 1

        discovery[
            "packages_discovered"
        ] = len(
            SEED_KERNEL_REGISTRY[
                "packages"
            ]
        )

        discovery[
            "nodes_discovered"
        ] = len(
            SEED_KERNEL_REGISTRY[
                "tree"
            ]
        )

    _emit_registry_event(
        "DISCOVERY_COMPLETE",
        data={
            "root":
                str(root_path),

            "recursive":
                recursive,

            "packages":
                len(discovered),

            "total_packages":
                len(
                    SEED_KERNEL_REGISTRY[
                        "packages"
                    ]
                ),

            "total_nodes":
                len(
                    SEED_KERNEL_REGISTRY[
                        "tree"
                    ]
                ),
        },
    )

    logger.info(
        "[DISCOVERY] Scan complete | "
        "root=%s | packages=%d | nodes=%d",
        root_path,
        len(discovered),
        len(
            SEED_KERNEL_REGISTRY[
                "tree"
            ]
        ),
    )

    return discovered


# ---------------------------------------------------------------------
# 7. MODULE REGISTRATION
# ---------------------------------------------------------------------

def register_module(
    name: str,
    *,
    module_type: str = "generic",
    ref=None,
    capabilities: Optional[list] = None,
    autostart: bool = False,
    path: Optional[Path] = None,
    state: str = "REGISTERED",
    metadata: Optional[dict] = None,
) -> None:

    if not name:
        return

    timestamp = _utc_now()

    with _REGISTRY_LOCK:

        existing = (
            SEED_KERNEL_REGISTRY[
                "modules"
            ].get(name)
        )

        if existing is None:

            module = {
                "name":
                    name,

                "type":
                    module_type,

                "ref":
                    ref,

                "path":
                    (
                        str(
                            path.resolve()
                        )
                        if path is not None
                        else None
                    ),

                "capabilities":
                    list(
                        capabilities or []
                    ),

                "autostart":
                    bool(
                        autostart
                    ),

                "state":
                    state,

                "registered_at":
                    timestamp,

                "updated_at":
                    timestamp,

                "metadata":
                    dict(
                        metadata or {}
                    ),
            }

            SEED_KERNEL_REGISTRY[
                "modules"
            ][name] = module

            _add_capability_membership(
                name,
                module[
                    "capabilities"
                ],
            )

            _touch_registry()

            logger.info(
                "[MODULE] Registered: %s (%s)",
                name,
                module_type,
            )

            _emit_registry_event(
                "MODULE_REGISTERED",
                data={
                    "name":
                        name,

                    "type":
                        module_type,

                    "state":
                        state,

                    "path":
                        module.get(
                            "path"
                        ),

                    "capabilities":
                        module[
                            "capabilities"
                        ],
                },
            )

            return

        old_capabilities = list(
            existing.get(
                "capabilities",
                [],
            )
        )

        changed = False

        if (
            module_type
            and existing.get(
                "type"
            ) != module_type
        ):

            existing[
                "type"
            ] = module_type

            changed = True

        if (
            ref is not None
            and existing.get(
                "ref"
            ) is not ref
        ):

            existing[
                "ref"
            ] = ref

            changed = True

        if path is not None:

            resolved_path = str(
                path.resolve()
            )

            if existing.get(
                "path"
            ) != resolved_path:

                existing[
                    "path"
                ] = resolved_path

                changed = True

        if capabilities is not None:

            new_capabilities = list(
                capabilities
            )

            if (
                existing.get(
                    "capabilities"
                )
                != new_capabilities
            ):

                existing[
                    "capabilities"
                ] = new_capabilities

                changed = True

        if (
            existing.get(
                "autostart"
            )
            != bool(autostart)
        ):

            existing[
                "autostart"
            ] = bool(autostart)

            changed = True

        if (
            existing.get(
                "state"
            )
            != state
        ):

            existing[
                "state"
            ] = state

            changed = True

        if metadata:

            existing.setdefault(
                "metadata",
                {}
            ).update(
                metadata
            )

            changed = True

        if not changed:
            return

        existing[
            "updated_at"
        ] = timestamp

        if capabilities is not None:

            _remove_capability_membership(
                "modules",
                name,
                old_capabilities,
            )

            _add_capability_membership(
                name,
                existing.get(
                    "capabilities",
                    [],
                ),
            )

        _touch_registry()

        event_data = {
            "name":
                name,

            "type":
                existing.get(
                    "type"
                ),

            "state":
                existing.get(
                    "state"
                ),

            "path":
                existing.get(
                    "path"
                ),

            "capabilities":
                list(
                    existing.get(
                        "capabilities",
                        [],
                    )
                ),
        }

    logger.info(
        "[MODULE] Updated: %s (%s)",
        name,
        module_type,
    )

    _emit_registry_event(
        "MODULE_UPDATED",
        data=event_data,
    )


# ---------------------------------------------------------------------
# 8. NODE REGISTRATION
# ---------------------------------------------------------------------

def register_node(
    *,
    name: str,
    path: Path | str,
    parent: Optional[Path | str] = None,
    group: Optional[str] = None,
    role: str = "cluster",
    update_domain: Optional[str] = None,
    state: str = "ONLINE",
    capabilities: Optional[list] = None,
    metadata: Optional[dict] = None,
) -> None:

    if not name:
        raise ValueError(
            "register_node requires name"
        )

    node_path = _resolve_path(
        path
    )

    parent_key = (
        _resolve_path(parent)
        if parent is not None
        else None
    )

    timestamp = _utc_now()

    with _REGISTRY_LOCK:

        existing = (
            SEED_KERNEL_REGISTRY[
                "tree"
            ].get(node_path)
        )

        # -------------------------------------------------------------
        # NEW NODE
        # -------------------------------------------------------------

        if existing is None:

            node = {

                "name":
                    name,

                "path":
                    node_path,

                "parent":
                    parent_key,

                "role":
                    role,

                "group":
                    group,

                "update_domain":
                    update_domain,

                "state":
                    state,

                "capabilities":
                    list(
                        capabilities or []
                    ),

                "children":
                    [],

                "registered_at":
                    timestamp,

                "updated_at":
                    timestamp,

                "metadata":
                    dict(
                        metadata or {}
                    ),
            }

            SEED_KERNEL_REGISTRY[
                "tree"
            ][node_path] = node

            # Parent relationship
            if parent_key:

                parent_node = (
                    SEED_KERNEL_REGISTRY[
                        "tree"
                    ].get(
                        parent_key
                    )
                )

                if parent_node:

                    if (
                        node_path
                        not in parent_node[
                            "children"
                        ]
                    ):

                        parent_node[
                            "children"
                        ].append(
                            node_path
                        )

            # Group index
            _add_index_member(
                SEED_KERNEL_REGISTRY[
                    "groups"
                ],
                group,
                node_path,
            )

            # Update domain index
            _add_index_member(
                SEED_KERNEL_REGISTRY[
                    "update_domains"
                ],
                update_domain,
                node_path,
            )

            # Capability index
            _add_capability_membership(
                node_path,
                node[
                    "capabilities"
                ],
            )

            _touch_registry()

            logger.info(
                "[NODE] %s (%s) registered",
                name,
                role,
            )

            _emit_registry_event(
                "NODE_REGISTERED",
                data=_copy_dict(
                    node
                ),
            )

            return

        # -------------------------------------------------------------
        # EXISTING NODE
        # -------------------------------------------------------------

        old_parent = existing.get(
            "parent"
        )

        old_group = existing.get(
            "group"
        )

        old_update_domain = existing.get(
            "update_domain"
        )

        old_capabilities = list(
            existing.get(
                "capabilities",
                [],
            )
        )

        changed = False

        if existing.get(
            "name"
        ) != name:

            existing[
                "name"
            ] = name

            changed = True

        if old_parent != parent_key:

            if old_parent:

                old_parent_node = (
                    SEED_KERNEL_REGISTRY[
                        "tree"
                    ].get(
                        old_parent
                    )
                )

                if old_parent_node:

                    try:
                        old_parent_node[
                            "children"
                        ].remove(
                            node_path
                        )
                    except ValueError:
                        pass

            if parent_key:

                new_parent_node = (
                    SEED_KERNEL_REGISTRY[
                        "tree"
                    ].get(
                        parent_key
                    )
                )

                if new_parent_node:

                    if (
                        node_path
                        not in new_parent_node[
                            "children"
                        ]
                    ):

                        new_parent_node[
                            "children"
                        ].append(
                            node_path
                        )

            existing[
                "parent"
            ] = parent_key

            changed = True

        if existing.get(
            "role"
        ) != role:

            existing[
                "role"
            ] = role

            changed = True

        if old_group != group:

            _remove_index_member(
                SEED_KERNEL_REGISTRY[
                    "groups"
                ],
                old_group,
                node_path,
            )

            _add_index_member(
                SEED_KERNEL_REGISTRY[
                    "groups"
                ],
                group,
                node_path,
            )

            existing[
                "group"
            ] = group

            changed = True

        if (
            old_update_domain
            != update_domain
        ):

            _remove_index_member(
                SEED_KERNEL_REGISTRY[
                    "update_domains"
                ],
                old_update_domain,
                node_path,
            )

            _add_index_member(
                SEED_KERNEL_REGISTRY[
                    "update_domains"
                ],
                update_domain,
                node_path,
            )

            existing[
                "update_domain"
            ] = update_domain

            changed = True

        if existing.get(
            "state"
        ) != state:

            existing[
                "state"
            ] = state

            changed = True

        if capabilities is not None:

            new_capabilities = list(
                capabilities
            )

            if (
                old_capabilities
                != new_capabilities
            ):

                _remove_capability_membership(
                    "tree",
                    node_path,
                    old_capabilities,
                )

                existing[
                    "capabilities"
                ] = new_capabilities

                _add_capability_membership(
                    node_path,
                    new_capabilities,
                )

                changed = True

        if metadata:

            existing.setdefault(
                "metadata",
                {}
            ).update(
                metadata
            )

            changed = True

        if not changed:
            return

        existing[
            "updated_at"
        ] = timestamp

        _touch_registry()

        event_data = {
            "name":
                existing.get(
                    "name"
                ),

            "path":
                node_path,

            "parent":
                existing.get(
                    "parent"
                ),

            "role":
                existing.get(
                    "role"
                ),

            "state":
                existing.get(
                    "state"
                ),

            "group":
                existing.get(
                    "group"
                ),

            "update_domain":
                existing.get(
                    "update_domain"
                ),

            "capabilities":
                list(
                    existing.get(
                        "capabilities",
                        [],
                    )
                ),
        }

    logger.info(
        "[NODE] %s (%s) updated",
        name,
        role,
    )

    _emit_registry_event(
        "NODE_UPDATED",
        data=event_data,
    )


# ---------------------------------------------------------------------
# 9. NODE STATE UPDATE
# ---------------------------------------------------------------------

def update_node_state(
    path: Path | str,
    state: str,
    *,
    metadata: Optional[dict] = None,
) -> bool:

    node_path = _resolve_path(
        path
    )

    with _REGISTRY_LOCK:

        node = (
            SEED_KERNEL_REGISTRY[
                "tree"
            ].get(
                node_path
            )
        )

        if node is None:
            return False

        node[
            "state"
        ] = state

        node[
            "updated_at"
        ] = _utc_now()

        if metadata:

            node.setdefault(
                "metadata",
                {}
            ).update(
                metadata
            )

        _touch_registry()

        event_data = {
            "name":
                node.get(
                    "name"
                ),

            "path":
                node_path,

            "state":
                state,

            "role":
                node.get(
                    "role"
                ),

            "group":
                node.get(
                    "group"
                ),

            "update_domain":
                node.get(
                    "update_domain"
                ),
        }

    logger.info(
        "[NODE] %s state=%s",
        node.get("name"),
        state,
    )

    _emit_registry_event(
        "NODE_STATE_CHANGED",
        data=event_data,
    )

    return True


# ---------------------------------------------------------------------
# 10. SERVICE REGISTRATION
# ---------------------------------------------------------------------

def register_service(
    name: str,
    *,
    service_type: str = "generic",
    ref=None,
    state: str = "REGISTERED",
    capabilities: Optional[list] = None,
    metadata: Optional[dict] = None,
) -> None:

    if not name:
        return

    timestamp = _utc_now()

    with _REGISTRY_LOCK:

        service = (
            SEED_KERNEL_REGISTRY[
                "services"
            ].get(
                name
            )
        )

        if service is None:

            service = {

                "name":
                    name,

                "type":
                    service_type,

                "ref":
                    ref,

                "state":
                    state,

                "capabilities":
                    list(
                        capabilities or []
                    ),

                "registered_at":
                    timestamp,

                "updated_at":
                    timestamp,

                "metadata":
                    dict(
                        metadata or {}
                    ),
            }

            SEED_KERNEL_REGISTRY[
                "services"
            ][name] = service

            _add_capability_membership(
                name,
                service[
                    "capabilities"
                ],
            )

            _touch_registry()

            logger.info(
                "[SERVICE] Registered: %s (%s)",
                name,
                service_type,
            )

            _emit_registry_event(
                "SERVICE_REGISTERED",
                data={
                    "name":
                        name,

                    "type":
                        service_type,

                    "state":
                        state,

                    "capabilities":
                        service[
                            "capabilities"
                        ],
                },
            )

            return

        old_capabilities = list(
            service.get(
                "capabilities",
                [],
            )
        )

        service[
            "state"
        ] = state

        service[
            "updated_at"
        ] = timestamp

        if ref is not None:
            service[
                "ref"
            ] = ref

        if capabilities is not None:

            service[
                "capabilities"
            ] = list(
                capabilities
            )

            _remove_capability_membership(
                "services",
                name,
                old_capabilities,
            )

            _add_capability_membership(
                name,
                service[
                    "capabilities"
                ],
            )

        if metadata:

            service.setdefault(
                "metadata",
                {}
            ).update(
                metadata
            )

        _touch_registry()

    _emit_registry_event(
        "SERVICE_UPDATED",
        data={
            "name":
                name,

            "type":
                service_type,

            "state":
                state,

            "capabilities":
                list(
                    service.get(
                        "capabilities",
                        [],
                    )
                ),
        },
    )


# ---------------------------------------------------------------------
# 11. CAPABILITY LOOKUP
# ---------------------------------------------------------------------

def get_nodes_by_capability(
    capability: str,
) -> list:

    with _REGISTRY_LOCK:

        paths = list(
            SEED_KERNEL_REGISTRY[
                "capabilities"
            ].get(
                capability,
                [],
            )
        )

        return [
            _copy_dict(
                SEED_KERNEL_REGISTRY[
                    "tree"
                ][path]
            )
            for path in paths
            if path
            in SEED_KERNEL_REGISTRY[
                "tree"
            ]
        ]


def get_capability_members(
    capability: str,
) -> dict:

    with _REGISTRY_LOCK:

        members = list(
            SEED_KERNEL_REGISTRY[
                "capabilities"
            ].get(
                capability,
                [],
            )
        )

        nodes = []
        modules = []
        services = []

        tree = (
            SEED_KERNEL_REGISTRY[
                "tree"
            ]
        )

        module_map = (
            SEED_KERNEL_REGISTRY[
                "modules"
            ]
        )

        service_map = (
            SEED_KERNEL_REGISTRY[
                "services"
            ]
        )

        for member in members:

            if member in tree:
                nodes.append(
                    _copy_dict(
                        tree[
                            member
                        ]
                    )
                )

            elif member in module_map:
                modules.append(
                    _copy_dict(
                        module_map[
                            member
                        ]
                    )
                )

            elif member in service_map:
                services.append(
                    _copy_dict(
                        service_map[
                            member
                        ]
                    )
                )

        return {
            "capability":
                capability,

            "count":
                len(members),

            "nodes":
                nodes,

            "modules":
                modules,

            "services":
                services,
        }


# ---------------------------------------------------------------------
# 12. NODE LOOKUP
# ---------------------------------------------------------------------

def get_node(
    path: Path | str,
) -> Optional[dict]:

    node_path = _resolve_path(
        path
    )

    with _REGISTRY_LOCK:

        node = (
            SEED_KERNEL_REGISTRY[
                "tree"
            ].get(
                node_path
            )
        )

        if node is None:
            return None

        return _copy_dict(
            node
        )


def get_node_by_name(
    name: str,
) -> list:

    if not name:
        return []

    with _REGISTRY_LOCK:

        return [
            _copy_dict(node)
            for node in (
                SEED_KERNEL_REGISTRY[
                    "tree"
                ].values()
            )
            if node.get(
                "name"
            ) == name
        ]


def get_package(
    path: Path | str,
) -> Optional[dict]:

    package_path = _resolve_path(
        path
    )

    with _REGISTRY_LOCK:

        package = (
            SEED_KERNEL_REGISTRY[
                "packages"
            ].get(
                package_path
            )
        )

        if package is None:
            return None

        return _copy_dict(
            package
        )


# ---------------------------------------------------------------------
# 13. REGISTRY VIEW
#
# Safe read-only view for HUD / DevHUD / Qbit.
# ---------------------------------------------------------------------

def get_registry_view() -> dict:

    with _REGISTRY_LOCK:

        return {

            "source":
                "SRegistry",

            "authoritative":
                True,

            "kernel": {

                "boot_state":
                    SEED_KERNEL_REGISTRY.get(
                        "boot_state"
                    ),

                "boot_time":
                    SEED_KERNEL_REGISTRY.get(
                        "boot_time"
                    ),
            },

            "counts": {

                "nodes":
                    len(
                        SEED_KERNEL_REGISTRY.get(
                            "tree",
                            {},
                        )
                    ),

                "modules":
                    len(
                        SEED_KERNEL_REGISTRY.get(
                            "modules",
                            {},
                        )
                    ),

                "services":
                    len(
                        SEED_KERNEL_REGISTRY.get(
                            "services",
                            {},
                        )
                    ),

                "packages":
                    len(
                        SEED_KERNEL_REGISTRY.get(
                            "packages",
                            {},
                        )
                    ),

                "groups":
                    len(
                        SEED_KERNEL_REGISTRY.get(
                            "groups",
                            {},
                        )
                    ),

                "update_domains":
                    len(
                        SEED_KERNEL_REGISTRY.get(
                            "update_domains",
                            {},
                        )
                    ),

                "capabilities":
                    len(
                        SEED_KERNEL_REGISTRY.get(
                            "capabilities",
                            {},
                        )
                    ),
            },

            "registry":
                dict(
                    SEED_KERNEL_REGISTRY[
                        "registry"
                    ]
                ),

            "discovery":
                dict(
                    SEED_KERNEL_REGISTRY[
                        "discovery"
                    ]
                ),

            "qbit_pipeline":
                get_qbit_pipeline_state(),
        }


# ---------------------------------------------------------------------
# 14. FULL REGISTRY SNAPSHOT
# ---------------------------------------------------------------------

def snapshot_registry() -> dict:

    with _REGISTRY_LOCK:

        return _copy_dict(
            SEED_KERNEL_REGISTRY
        )


# ---------------------------------------------------------------------
# 15. PERSIST SNAPSHOT
# ---------------------------------------------------------------------

def persist_snapshot() -> None:

    try:

        snapshot = (
            snapshot_registry()
        )

        STATE_FILE.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        with STATE_FILE.open(
            "w",
            encoding="utf-8",
        ) as f:

            json.dump(
                snapshot,
                f,
                indent=2,
            )

        logger.info(
            "[SNAPSHOT] Registry persisted: %s",
            STATE_FILE,
        )

    except Exception as exc:

        logger.error(
            "[SNAPSHOT] Persist failed: %s",
            exc,
        )


# ---------------------------------------------------------------------
# 16. DISCOVERY STATUS
# ---------------------------------------------------------------------

def get_discovery_status() -> dict:

    with _REGISTRY_LOCK:

        discovery = (
            SEED_KERNEL_REGISTRY[
                "discovery"
            ]
        )

        return _copy_dict(
            discovery
        )


# ---------------------------------------------------------------------
# 17. CORE DISCOVERY
#
# First honor the existing seed.core registration hook.
#
# Then perform filesystem discovery.
#
# This preserves the existing architecture while adding a generic
# future-growth path.
#
# IMPORTANT:
#
# We DO NOT import every discovered package.
#
# Discovery only establishes that the package exists.
#
# The package's own __init__.py can later participate in actual
# runtime connection/wiring.
# ---------------------------------------------------------------------

def bootstrap() -> None:

    # ---------------------------------------------------------------
    # Existing authoritative core registration hook
    # ---------------------------------------------------------------

    try:

        import seed.core

        register_function = getattr(
            seed.core,
            "register_seed_nodes",
            None,
        )

        if callable(
            register_function
        ):

            register_function()

            logger.info(
                "[BOOT] Core registration hook completed"
            )

        else:

            logger.info(
                "[BOOT] Core registration hook not present"
            )

    except Exception as exc:

        error = {
            "context":
                "bootstrap",

            "error":
                str(exc),

            "trace":
                traceback.format_exc(),

            "time":
                _utc_now(),
        }

        with _REGISTRY_LOCK:

            SEED_KERNEL_REGISTRY[
                "errors"
            ].append(
                error
            )

        logger.error(
            "[BOOT] Core bootstrap hook failed: %s",
            exc,
        )

    # ---------------------------------------------------------------
    # Dynamic filesystem discovery
    # ---------------------------------------------------------------

    try:

        core_root = (
            SEED_ROOT
            / "seed"
            / "core"
        )

        if core_root.is_dir():

            discover_packages(
                core_root,
                recursive=True,
                include_root=True,
                group="seed.core",
            )

        else:

            logger.warning(
                "[DISCOVERY] Core root not found: %s",
                core_root,
            )

    except Exception as exc:

        error = {
            "context":
                "filesystem_discovery",

            "error":
                str(exc),

            "trace":
                traceback.format_exc(),

            "time":
                _utc_now(),
        }

        with _REGISTRY_LOCK:

            SEED_KERNEL_REGISTRY[
                "discovery"
            ][
                "errors"
            ].append(
                error
            )

            SEED_KERNEL_REGISTRY[
                "errors"
            ].append(
                error
            )

        logger.error(
            "[DISCOVERY] Filesystem discovery failed: %s",
            exc,
        )

    # ---------------------------------------------------------------
    # Final discovery statistics
    # ---------------------------------------------------------------

    with _REGISTRY_LOCK:

        SEED_KERNEL_REGISTRY[
            "discovery"
        ][
            "last_scan"
        ] = _utc_now()

        SEED_KERNEL_REGISTRY[
            "discovery"
        ][
            "scan_count"
        ] += 1

        SEED_KERNEL_REGISTRY[
            "discovery"
        ][
            "packages_discovered"
        ] = len(
            SEED_KERNEL_REGISTRY[
                "packages"
            ]
        )

        SEED_KERNEL_REGISTRY[
            "discovery"
        ][
            "nodes_discovered"
        ] = len(
            SEED_KERNEL_REGISTRY[
                "tree"
            ]
        )

        _touch_registry()

    _emit_registry_event(
        "REGISTRY_BOOTSTRAP_COMPLETE",
        data={
            "nodes":
                len(
                    SEED_KERNEL_REGISTRY[
                        "tree"
                    ]
                ),

            "modules":
                len(
                    SEED_KERNEL_REGISTRY[
                        "modules"
                    ]
                ),

            "services":
                len(
                    SEED_KERNEL_REGISTRY[
                        "services"
                    ]
                ),

            "packages":
                len(
                    SEED_KERNEL_REGISTRY[
                        "packages"
                    ]
                ),

            "discovery":
                get_discovery_status(),
        },
    )


# ---------------------------------------------------------------------
# 18. FINALIZE BOOT
# ---------------------------------------------------------------------

bootstrap()

with _REGISTRY_LOCK:

    SEED_KERNEL_REGISTRY[
        "boot_state"
    ] = "READY"

    _touch_registry()

logger.info(
    "[BOOT] SEED registry READY | "
    "nodes=%d | packages=%d | modules=%d | services=%d",
    len(
        SEED_KERNEL_REGISTRY[
            "tree"
        ]
    ),
    len(
        SEED_KERNEL_REGISTRY[
            "packages"
        ]
    ),
    len(
        SEED_KERNEL_REGISTRY[
            "modules"
        ]
    ),
    len(
        SEED_KERNEL_REGISTRY[
            "services"
        ]
    ),
)


# ---------------------------------------------------------------------
# 19. EXPORTS
# ---------------------------------------------------------------------

__all__ = (

    # ---------------------------------------------------------------
    # Authoritative state
    # ---------------------------------------------------------------

    "SEED_KERNEL_REGISTRY",

    # ---------------------------------------------------------------
    # Registration
    # ---------------------------------------------------------------

    "register_module",
    "register_node",
    "register_service",

    # ---------------------------------------------------------------
    # Dynamic discovery
    # ---------------------------------------------------------------

    "discover_package",
    "discover_packages",

    # ---------------------------------------------------------------
    # Lifecycle
    # ---------------------------------------------------------------

    "update_node_state",

    # ---------------------------------------------------------------
    # Lookup
    # ---------------------------------------------------------------

    "get_node",
    "get_node_by_name",
    "get_package",
    "get_nodes_by_capability",
    "get_capability_members",

    # ---------------------------------------------------------------
    # Registry view
    # ---------------------------------------------------------------

    "get_registry_view",
    "get_discovery_status",

    # ---------------------------------------------------------------
    # Snapshot / persistence
    # ---------------------------------------------------------------

    "snapshot_registry",
    "persist_snapshot",
    "bootstrap",

    # ---------------------------------------------------------------
    # Qbit data pipeline
    # ---------------------------------------------------------------

    "attach_qbit_pipeline",
    "get_qbit_pipeline_state",
)


# ---------------------------------------------------------------------
# 20. PACKAGE LOAD DIAGNOSTIC
# ---------------------------------------------------------------------

logger.debug(
    "[SRegistry] package loaded | "
    "nodes=%d | packages=%d | modules=%d | services=%d",
    len(
        SEED_KERNEL_REGISTRY[
            "tree"
        ]
    ),
    len(
        SEED_KERNEL_REGISTRY[
            "packages"
        ]
    ),
    len(
        SEED_KERNEL_REGISTRY[
            "modules"
        ]
    ),
    len(
        SEED_KERNEL_REGISTRY[
            "services"
        ]
    ),
)