# ==========================================================
# SEED-AI LEARNING ENGINE (ORACLE MODULES)
#
# File: oracle_modules.py
# Path: C:\SEED_ROOT\Oracle\oracle_modules.py
#
# ROLE
# ----
# Oracle module intelligence / module lifecycle / learning
# coordination layer.
#
# ARCHITECTURE
# ------------
#
# Oracle
# |
# +---- Registry
# |
# +---- EventBus
# |
# +---- TrackSystem
# |
# +---- Qbit
# |
# +---- QbitQueueLoop
# |
# +---- QbitDialer
# |
# +---- HeartbeatEmitter
# |
# +---- ComputeBrain
# |
# +---- TransformerBrain
# |
# v
# OModules
# |
# +---- Module State
# |
# +---- OLessons
# |
# +---- Learning / Growth Proposals
#
# IMPORTANT
# ---------
# OModules is NOT a command authority.
#
# OModules does NOT:
#
# - create a Qbit
# - create a QbitQueueLoop
# - create a heartbeat
# - create an EventBus
# - create a QbitDialer
# - directly execute commands
# - bypass QbitQueueLoop
# - bypass QbitDialer
# - bypass submit_command()
#
# OModules observes system state and creates module/lesson
# proposals through existing system boundaries.
# ==========================================================

from __future__ import annotations

import json
import logging
import time

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from Oracle.oracle_lessons import OLessons
except ImportError:
    OLessons = None


# ==========================================================
# LOGGING
# ==========================================================

logger = logging.getLogger("ORACLE-MODULES")

if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter(
            "[ORACLE-MODULES] %(asctime)s | "
            "%(levelname)s | %(message)s"
        )
    )
    logger.addHandler(handler)

logger.setLevel(logging.INFO)
logger.propagate = False


# ==========================================================
# PATHS
# ==========================================================

ORACLE_ROOT = Path(__file__).resolve().parent

MODULES_PATH = ORACLE_ROOT / "modules"
MODULES_FILE = MODULES_PATH / "modules.json"

MODULES_PATH.mkdir(
    parents=True,
    exist_ok=True,
)


# ==========================================================
# MODULE ENGINE
# ==========================================================

class OModules:

    def __init__(
        self,
        oracle_core: Any = None,
        registry: Any = None,
        dialer: Any = None,
        event_bus: Any = None,
        track_system: Any = None,
        qbit: Any = None,
        qbit_queue: Any = None,
        heartbeat: Any = None,
        compute_brain: Any = None,
        transformer_brain: Any = None,
    ) -> None:

        self.oracle_core = oracle_core

        self.registry = registry
        self.dialer = dialer
        self.event_bus = event_bus
        self.track_system = track_system
        self.qbit = qbit
        self.qbit_queue = qbit_queue
        self.heartbeat = heartbeat
        self.compute_brain = compute_brain
        self.transformer_brain = transformer_brain

        self.modules: Dict[str, Dict[str, Any]] = {}
        self.event_log: List[Dict[str, Any]] = []
        self.lessons_engines: Dict[str, Any] = {}

        self.ensure_paths()
        self.load_modules()

        self._discover_systems()
        self._restore_lesson_engines()

        logger.info(
            "[MODULES] Oracle Module Engine initialized"
        )


    # ======================================================
    # SYSTEM ATTACHMENT
    # ======================================================

    def attach(
        self,
        oracle_core: Any = None,
        registry: Any = None,
        dialer: Any = None,
        event_bus: Any = None,
        track_system: Any = None,
        qbit: Any = None,
        qbit_queue: Any = None,
        heartbeat: Any = None,
        compute_brain: Any = None,
        transformer_brain: Any = None,
    ) -> bool:

        if oracle_core is not None:
            self.oracle_core = oracle_core

        if registry is not None:
            self.registry = registry

        if dialer is not None:
            self.dialer = dialer

        if event_bus is not None:
            self.event_bus = event_bus

        if track_system is not None:
            self.track_system = track_system

        if qbit is not None:
            self.qbit = qbit

        if qbit_queue is not None:
            self.qbit_queue = qbit_queue

        if heartbeat is not None:
            self.heartbeat = heartbeat

        if compute_brain is not None:
            self.compute_brain = compute_brain

        if transformer_brain is not None:
            self.transformer_brain = transformer_brain

        self._discover_systems()
        self._restore_lesson_engines()

        logger.info(
            "[MODULES] System dependencies attached"
        )

        return True


    # ======================================================
    # SYSTEM DISCOVERY
    # ======================================================

    def _discover_systems(self) -> None:

        core = self.oracle_core

        if core is None:
            return

        if self.registry is None:
            self.registry = self._find_attribute(
                core,
                (
                    "registry",
                    "system_registry",
                    "module_registry",
                ),
            )

        if self.dialer is None:
            self.dialer = self._find_attribute(
                core,
                (
                    "qbit_dialer",
                    "dialer",
                    "command_dialer",
                ),
            )

        if self.event_bus is None:
            self.event_bus = self._find_attribute(
                core,
                (
                    "event_bus",
                    "events",
                ),
            )

        if self.track_system is None:
            self.track_system = self._find_attribute(
                core,
                (
                    "track_system",
                    "tracks",
                ),
            )

        if self.qbit is None:
            self.qbit = self._find_attribute(
                core,
                (
                    "qbit",
                    "current_qbit",
                ),
            )

        if self.qbit_queue is None:
            self.qbit_queue = self._find_attribute(
                core,
                (
                    "qbit_queue",
                    "qbit_queue_loop",
                    "queue_loop",
                ),
            )

        if self.heartbeat is None:
            self.heartbeat = self._find_attribute(
                core,
                (
                    "heartbeatemitter",
                    "heartbeat_emitter",
                    "heartbeat",
                ),
            )

        if self.compute_brain is None:
            self.compute_brain = self._find_attribute(
                core,
                (
                    "compute_brain",
                    "computebrain",
                ),
            )

        if self.transformer_brain is None:
            self.transformer_brain = self._find_attribute(
                core,
                (
                    "transformer_brain",
                    "transformerbrain",
                ),
            )


    @staticmethod
    def _find_attribute(
        obj: Any,
        names: tuple,
    ) -> Any:

        for name in names:
            value = getattr(
                obj,
                name,
                None,
            )

            if value is not None:
                return value

        return None


    # ======================================================
    # LESSON ENGINE RESTORATION
    # ======================================================

    def _restore_lesson_engines(self) -> None:

        if OLessons is None:
            return

        for module_id in self.modules:

            if module_id in self.lessons_engines:
                continue

            try:
                self.lessons_engines[module_id] = (
                    OLessons(
                        oracle_core=self.oracle_core
                    )
                )

            except Exception as exc:

                logger.warning(
                    "[MODULES] Lesson engine restoration "
                    "failed | module=%s | %s",
                    module_id,
                    exc,
                )


    # ======================================================
    # SYSTEM SNAPSHOT
    # ======================================================

    def system_snapshot(self) -> Dict[str, Any]:

        return {
            "timestamp": time.time(),
            "oracle": self.oracle_core is not None,
            "registry": self.registry is not None,
            "dialer": self.dialer is not None,
            "event_bus": self.event_bus is not None,
            "track_system": self.track_system is not None,
            "qbit": self.qbit is not None,
            "qbit_queue": self.qbit_queue is not None,
            "heartbeat": self.heartbeat is not None,
            "compute_brain": self.compute_brain is not None,
            "transformer_brain": (
                self.transformer_brain is not None
            ),
            "module_count": len(self.modules),
            "lesson_engines": len(
                self.lessons_engines
            ),
        }


    # ======================================================
    # PATHS & PERSISTENCE
    # ======================================================

    def ensure_paths(self) -> None:

        MODULES_PATH.mkdir(
            parents=True,
            exist_ok=True,
        )

        if not MODULES_FILE.exists():

            try:
                MODULES_FILE.write_text(
                    "{}",
                    encoding="utf-8",
                )

            except Exception as exc:

                logger.error(
                    "[MODULES] Failed creating module state: %s",
                    exc,
                )


    def load_modules(self) -> None:

        try:

            with MODULES_FILE.open(
                "r",
                encoding="utf-8",
            ) as handle:

                data = json.load(handle)

            if isinstance(data, dict):
                self.modules = data
            else:
                self.modules = {}

        except Exception as exc:

            logger.warning(
                "[MODULES] Module state load failed: %s",
                exc,
            )

            self.modules = {}


    def save_modules(self) -> bool:

        try:

            temporary = MODULES_FILE.with_suffix(
                ".tmp"
            )

            with temporary.open(
                "w",
                encoding="utf-8",
            ) as handle:

                json.dump(
                    self.modules,
                    handle,
                    indent=4,
                    ensure_ascii=False,
                )

            temporary.replace(
                MODULES_FILE
            )

            return True

        except Exception as exc:

            logger.error(
                "[MODULES] Saving modules failed: %s",
                exc,
            )

            return False


    # ======================================================
    # EVENT BRIDGE
    # ======================================================

    def _emit_event(
        self,
        event_type: str,
        **payload: Any,
    ) -> None:

        event = {
            "type": event_type,
            "source": "oracle_modules",
            "timestamp": time.time(),
            "payload": payload,
        }

        self.event_log.append(event)

        if len(self.event_log) > 500:
            del self.event_log[:-500]

        bus = self.event_bus

        if bus is not None:

            emitter = getattr(
                bus,
                "emit",
                None,
            )

            if callable(emitter):

                try:

                    emitter(
                        event_type,
                        **payload,
                    )

                    return

                except TypeError:

                    try:

                        emitter(event)

                        return

                    except Exception:
                        pass

                except Exception as exc:

                    logger.debug(
                        "[MODULES] EventBus emit failed: %s",
                        exc,
                    )

        oracle_emit = getattr(
            self.oracle_core,
            "emit",
            None,
        )

        if callable(oracle_emit):

            try:

                oracle_emit(
                    event_type,
                    **payload,
                )

            except Exception as exc:

                logger.debug(
                    "[MODULES] Oracle event emit failed: %s",
                    exc,
                )


    # ======================================================
    # REGISTRY BRIDGE
    # ======================================================

    def _register_module(
        self,
        module_id: str,
        module: Dict[str, Any],
    ) -> None:

        registry = self.registry

        if registry is None:
            return

        register = getattr(
            registry,
            "register",
            None,
        )

        if not callable(register):
            return

        try:

            register(
                module_id,
                module,
            )

            return

        except TypeError:

            try:

                register(
                    name=module_id,
                    value=module,
                )

            except Exception as exc:

                logger.debug(
                    "[MODULES] Registry registration deferred: %s",
                    exc,
                )

        except Exception as exc:

            logger.debug(
                "[MODULES] Registry registration failed: %s",
                exc,
            )


    # ======================================================
    # MODULE MANAGEMENT
    # ======================================================

    def create_module(
        self,
        module_name: str,
        description: str = "",
    ) -> str:

        module_id = (
            f"module_{len(self.modules) + 1}"
        )

        now = datetime.now().isoformat()

        self.modules[module_id] = {
            "id": module_id,
            "name": module_name,
            "description": description,
            "created": now,
            "updated": now,
            "lessons": [],
            "status": "active",
            "source": "oracle_modules",
        }

        self.save_modules()

        if OLessons is not None:

            try:

                self.lessons_engines[module_id] = (
                    OLessons(
                        oracle_core=self.oracle_core
                    )
                )

            except Exception as exc:

                logger.warning(
                    "[MODULES] Lesson engine initialization "
                    "failed for %s: %s",
                    module_id,
                    exc,
                )

        self._register_module(
            module_id,
            self.modules[module_id],
        )

        self._emit_event(
            "module_created",
            module_id=module_id,
            module_name=module_name,
        )

        logger.info(
            "[MODULES] Module created | id=%s | name=%s",
            module_id,
            module_name,
        )

        return module_id


    def update_module(
        self,
        module_id: str,
        name: Optional[str] = None,
        description: Optional[str] = None,
    ) -> bool:

        if module_id not in self.modules:
            return False

        module = self.modules[module_id]

        if name is not None:
            module["name"] = name

        if description is not None:
            module["description"] = description

        module["updated"] = datetime.now().isoformat()

        self.save_modules()

        self._register_module(
            module_id,
            module,
        )

        self._emit_event(
            "module_updated",
            module_id=module_id,
        )

        return True


    def delete_module(
        self,
        module_id: str,
    ) -> bool:

        if module_id not in self.modules:
            return False

        del self.modules[module_id]

        self.lessons_engines.pop(
            module_id,
            None,
        )

        self.save_modules()

        self._emit_event(
            "module_deleted",
            module_id=module_id,
        )

        logger.info(
            "[MODULES] Module deleted | id=%s",
            module_id,
        )

        return True


    # ======================================================
    # AUTOMATIC MODULE GENERATION
    # ======================================================

    def auto_generate_module(
        self,
        topic: str,
    ) -> Optional[str]:

        if not topic:
            return None

        module_id = self.create_module(
            topic
        )

        lessons_engine = (
            self.lessons_engines.get(
                module_id
            )
        )

        if lessons_engine is None:
            return module_id

        generator = getattr(
            lessons_engine,
            "auto_generate_lesson",
            None,
        )

        if not callable(generator):
            return module_id

        lesson_titles = (
            f"{topic} - Introduction",
            f"{topic} - Core Principles",
            f"{topic} - Advanced Concepts",
        )

        for title in lesson_titles:

            try:

                generator(title)

            except Exception as exc:

                logger.warning(
                    "[MODULES] Lesson generation failed "
                    "| module=%s | title=%s | %s",
                    module_id,
                    title,
                    exc,
                )

        self._sync_module_lessons(
            module_id
        )

        self.save_modules()

        return module_id


    # ======================================================
    # LESSON SYNCHRONIZATION
    # ======================================================

    def _sync_module_lessons(
        self,
        module_id: str,
    ) -> None:

        module = self.modules.get(
            module_id
        )

        engine = self.lessons_engines.get(
            module_id
        )

        if module is None or engine is None:
            return

        lessons = getattr(
            engine,
            "lessons",
            {},
        )

        if isinstance(lessons, dict):

            module["lessons"] = list(
                lessons.keys()
            )

        elif isinstance(lessons, list):

            module["lessons"] = lessons

        module["updated"] = (
            datetime.now().isoformat()
        )


    # ======================================================
    # GROWTH CYCLE
    # ======================================================

    def auto_growth_cycle(self) -> Dict[str, Any]:

        result = {
            "timestamp": time.time(),
            "modules_processed": 0,
            "lessons_updated": 0,
            "system": self.system_snapshot(),
        }

        for module_id, engine in list(
            self.lessons_engines.items()
        ):

            growth = getattr(
                engine,
                "auto_growth_cycle",
                None,
            )

            if not callable(growth):
                continue

            try:

                before = len(
                    self.modules.get(
                        module_id,
                        {},
                    ).get(
                        "lessons",
                        [],
                    )
                )

                growth()

                self._sync_module_lessons(
                    module_id
                )

                after = len(
                    self.modules.get(
                        module_id,
                        {},
                    ).get(
                        "lessons",
                        [],
                    )
                )

                result[
                    "lessons_updated"
                ] += max(
                    0,
                    after - before,
                )

                result[
                    "modules_processed"
                ] += 1

            except Exception as exc:

                logger.warning(
                    "[MODULES] Growth cycle failed "
                    "| module=%s | %s",
                    module_id,
                    exc,
                )

        self.save_modules()

        self._emit_event(
            "module_growth_cycle",
            result=result,
        )

        return result


    # ======================================================
    # DIALER / COGNITION PROPOSAL BRIDGE
    # ======================================================

    def propose_learning(
        self,
        module_id: str,
        lesson_id: Any = None,
        reason: str = "module_learning",
    ) -> Optional[Any]:

        proposal = {
            "type": "MODULE_LEARNING_REQUEST",
            "module_id": module_id,
            "lesson_id": lesson_id,
            "reason": reason,
            "source": "oracle_modules",
            "timestamp": time.time(),
            "system": self.system_snapshot(),
            "data": self.collect_system_data(),
        }

        self._emit_event(
            "module_learning_proposal",
            module_id=module_id,
            lesson_id=lesson_id,
            reason=reason,
        )

        if self.oracle_core is not None:

            proposer = getattr(
                self.oracle_core,
                "propose_learning",
                None,
            )

            if callable(proposer):

                try:

                    return proposer(
                        proposal
                    )

                except Exception as exc:

                    logger.warning(
                        "[MODULES] Learning proposal failed: %s",
                        exc,
                    )

        if self.dialer is not None:

            proposer = getattr(
                self.dialer,
                "propose",
                None,
            )

            if callable(proposer):

                try:

                    return proposer(
                        proposal
                    )

                except Exception as exc:

                    logger.debug(
                        "[MODULES] Dialer proposal deferred: %s",
                        exc,
                    )

        logger.debug(
            "[MODULES] Learning proposal deferred"
        )

        return None


    # ======================================================
    # MODULE PROPOSAL
    # ======================================================

    def propose_module(
        self,
        module_name: str,
        proposal: Optional[Dict[str, Any]] = None,
    ) -> Optional[Any]:

        if not module_name:
            return None

        proposal_data = {
            "type": "MODULE_PROPOSAL",
            "module_name": module_name,
            "source": "oracle_modules",
            "timestamp": time.time(),
            "system": self.system_snapshot(),
            "data": self.collect_system_data(),
        }

        if isinstance(proposal, dict):
            proposal_data.update(proposal)

        self._emit_event(
            "module_proposal",
            module_name=module_name,
            proposal=proposal_data,
        )

        if self.oracle_core is not None:

            proposer = getattr(
                self.oracle_core,
                "propose_module",
                None,
            )

            if callable(proposer):

                try:

                    return proposer(
                        module_name,
                        proposal_data,
                    )

                except Exception as exc:

                    logger.warning(
                        "[MODULES] Oracle module proposal "
                        "failed: %s",
                        exc,
                    )

        if self.dialer is not None:

            proposer = getattr(
                self.dialer,
                "propose",
                None,
            )

            if callable(proposer):

                try:

                    return proposer(
                        proposal_data
                    )

                except Exception as exc:

                    logger.debug(
                        "[MODULES] Dialer module proposal "
                        "deferred: %s",
                        exc,
                    )

        return None


    # ======================================================
    # DATA COLLECTION
    # ======================================================

    def collect_system_data(self) -> Dict[str, Any]:

        snapshot = self.system_snapshot()

        components = {
            "registry": self.registry,
            "dialer": self.dialer,
            "event_bus": self.event_bus,
            "track_system": self.track_system,
            "qbit": self.qbit,
            "qbit_queue": self.qbit_queue,
            "heartbeat": self.heartbeat,
            "compute_brain": self.compute_brain,
            "transformer_brain": self.transformer_brain,
        }

        data: Dict[str, Any] = {
            "snapshot": snapshot,
            "components": {},
            "event_log": self.event_log[-25:],
            "modules": self.modules,
        }

        for name, component in components.items():

            if component is None:
                continue

            component_data: Dict[str, Any] = {}

            for attribute in (
                "status",
                "state",
                "active",
                "running",
                "online",
                "current_track",
                "track_id",
                "qbit_id",
                "current_qbit",
                "current_task",
                "queue_size",
                "pending",
                "health",
            ):

                try:

                    value = getattr(
                        component,
                        attribute,
                        None,
                    )

                    if value is None:
                        continue

                    if isinstance(
                        value,
                        (
                            str,
                            int,
                            float,
                            bool,
                        ),
                    ):
                        component_data[
                            attribute
                        ] = value

                except Exception:
                    continue

            data["components"][name] = (
                component_data
            )

        return data


    # ======================================================
    # INTELLIGENCE SNAPSHOT
    # ======================================================

    def intelligence_snapshot(self) -> Dict[str, Any]:

        data = self.collect_system_data()

        return {
            "timestamp": time.time(),
            "system": data["snapshot"],
            "modules": data["modules"],
            "components": data["components"],
            "recent_events": data["event_log"],
            "learning_ready": bool(
                self.lessons_engines
                or self.modules
            ),
        }


    # ======================================================
    # TREE VIEW
    # ======================================================

    def display_modules_tree(self) -> None:

        for module_id, module in self.modules.items():

            print(
                f"[MODULE] "
                f"{module.get('name', module_id)}: "
                f"{module.get('description', '')}"
            )

            engine = self.lessons_engines.get(
                module_id
            )

            if engine is not None:

                display = getattr(
                    engine,
                    "display_tree",
                    None,
                )

                if callable(display):

                    try:
                        display()

                    except Exception as exc:

                        logger.warning(
                            "[MODULES] Tree display failed "
                            "| module=%s | %s",
                            module_id,
                            exc,
                        )

            print()


    # ======================================================
    # STATUS
    # ======================================================

    def status(self) -> Dict[str, Any]:

        return {
            "modules": len(self.modules),
            "lesson_engines": len(
                self.lessons_engines
            ),
            "events": len(
                self.event_log
            ),
            "system": self.system_snapshot(),
            "intelligence": self.intelligence_snapshot(),
        }


# ==========================================================
# FACTORY
# ==========================================================

def create_modules_engine(
    oracle_core: Any = None,
    **dependencies: Any,
) -> OModules:

    return OModules(
        oracle_core=oracle_core,
        **dependencies,
    )


# ==========================================================
# EXPORTS
# ==========================================================

__all__ = [
    "OModules",
    "create_modules_engine",
]