# ==========================================================
# SEED-AI EXTERNAL AI INTERFACE
# ORACLE DECODER
#
# File: oracle_decoder.py
# Path: C:\SEED_ROOT\Oracle\oracle_decoder.py
#
# ROLE
# ----
# External AI / script decoding / mentoring / proposal layer.
#
# IMPORTANT
# ---------
# Decoder does NOT directly execute decoded actions.
#
# Decoded actions become proposals and travel through the
# Oracle / QbitDialer command boundary.
# ==========================================================

from __future__ import annotations

import json
import logging
import threading
import time
import traceback

from pathlib import Path
from typing import Any, Dict, Optional

try:
    from Oracle.oracle_lessons import OLessons
except ImportError:
    OLessons = None


# ==========================================================
# PATHS
# ==========================================================

ROOT = Path(
    __file__
).resolve().parent

RUNTIME = ROOT / "runtime"
LOGS = RUNTIME / "logs"
SCRIPTS = RUNTIME / "scripts"
MODULES = RUNTIME / "modules"

STATE_FILE = (
    RUNTIME / "decoder_state.json"
)

for path in (
    RUNTIME,
    LOGS,
    SCRIPTS,
    MODULES,
):
    path.mkdir(
        parents=True,
        exist_ok=True,
    )


# ==========================================================
# LOGGING
# ==========================================================

logger = logging.getLogger(
    "ORACLE-DECODER"
)

if not logger.handlers:

    logger.setLevel(
        logging.INFO
    )

    handler = logging.StreamHandler()

    handler.setFormatter(
        logging.Formatter(
            "[DECODER] %(asctime)s | "
            "%(levelname)s | %(message)s"
        )
    )

    logger.addHandler(
        handler
    )

logger.propagate = False


# ==========================================================
# DECODER STATE
# ==========================================================

class DecoderState:

    def __init__(self) -> None:

        self.start_time = time.time()

        self.modules_loaded = []

        self.scripts_discovered = []

        self.scripts_proposed = []

        self.seed_attached = False

        self.last_tick = 0.0

        self.last_proposal = None

        self.load()

    def snapshot(
        self,
    ) -> Dict[str, Any]:

        return dict(
            self.__dict__
        )

    def load(self) -> None:

        if not STATE_FILE.exists():
            return

        try:

            data = json.loads(
                STATE_FILE.read_text(
                    encoding="utf-8"
                )
            )

            if isinstance(
                data,
                dict,
            ):
                self.__dict__.update(
                    data
                )

        except Exception as exc:

            logger.warning(
                "Decoder state load failed: %s",
                exc,
            )

    def save(self) -> None:

        try:

            temporary = (
                STATE_FILE.with_suffix(
                    ".tmp"
                )
            )

            temporary.write_text(
                json.dumps(
                    self.snapshot(),
                    indent=2,
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            temporary.replace(
                STATE_FILE
            )

        except Exception as exc:

            logger.warning(
                "Decoder state save failed: %s",
                exc,
            )


# ==========================================================
# DECODER CORE
# ==========================================================

class ODecoder:

    TICK_SEC = 3.0

    def __init__(
        self,
        seed_core: Any = None,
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
        auto_start: bool = True,
    ) -> None:

        self.seed = seed_core
        self.oracle = oracle_core

        self.registry = registry
        self.dialer = dialer
        self.event_bus = event_bus
        self.track_system = track_system
        self.qbit = qbit
        self.qbit_queue = qbit_queue
        self.heartbeat = heartbeat
        self.compute_brain = compute_brain
        self.transformer_brain = transformer_brain

        self.state = DecoderState()

        self.lessons = None

        if OLessons is not None:

            try:

                self.lessons = OLessons(
                    oracle_core=self
                )

            except Exception as exc:

                logger.warning(
                    "Lessons engine initialization "
                    "failed: %s",
                    exc,
                )

        self.stop_flag = threading.Event()

        self.thread: Optional[
            threading.Thread
        ] = None

        self._discover_systems()

        self._bootstrap_lessons()

        if auto_start:
            self.start()

        logger.info(
            "Decoder online"
        )

    # ======================================================
    # ATTACHMENT
    # ======================================================

    def attach(
        self,
        seed_core: Any = None,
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

        if seed_core is not None:
            self.seed = seed_core

        if oracle_core is not None:
            self.oracle = oracle_core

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

        return True

    # ======================================================
    # SYSTEM DISCOVERY
    # ======================================================

    def _discover_systems(self) -> None:

        core = self.oracle

        if core is None:
            core = self.seed

        if core is None:
            return

        if self.registry is None:
            self.registry = getattr(
                core,
                "registry",
                None,
            )

        if self.dialer is None:
            self.dialer = getattr(
                core,
                "qbit_dialer",
                None,
            )

        if self.event_bus is None:
            self.event_bus = getattr(
                core,
                "event_bus",
                None,
            )

        if self.track_system is None:
            self.track_system = getattr(
                core,
                "track_system",
                None,
            )

        if self.qbit is None:
            self.qbit = getattr(
                core,
                "qbit",
                None,
            )

        if self.qbit_queue is None:
            self.qbit_queue = getattr(
                core,
                "qbit_queue",
                None,
            )

        if self.heartbeat is None:
            self.heartbeat = getattr(
                core,
                "heartbeat_emitter",
                None,
            )

        if self.compute_brain is None:
            self.compute_brain = getattr(
                core,
                "compute_brain",
                None,
            )

        if self.transformer_brain is None:
            self.transformer_brain = getattr(
                core,
                "transformer_brain",
                None,
            )

        self.state.seed_attached = (
            self.seed is not None
        )

    # ======================================================
    # SYSTEM SNAPSHOT
    # ======================================================

    def system_snapshot(
        self,
    ) -> Dict[str, Any]:

        snapshot = {
            "timestamp": time.time(),
            "seed": self.seed is not None,
            "oracle": self.oracle is not None,
            "registry": self.registry is not None,
            "dialer": self.dialer is not None,
            "event_bus": self.event_bus is not None,
            "track_system": self.track_system is not None,
            "qbit": self.qbit is not None,
            "qbit_queue": self.qbit_queue is not None,
            "heartbeat": self.heartbeat is not None,
            "compute_brain": (
                self.compute_brain is not None
            ),
            "transformer_brain": (
                self.transformer_brain is not None
            ),
        }

        queue = self.qbit_queue

        if queue is not None:

            qsize = getattr(
                queue,
                "qsize",
                None,
            )

            if callable(qsize):

                try:
                    snapshot["qbit_count"] = (
                        qsize()
                    )
                except Exception:
                    pass

        track = self.track_system

        if track is not None:

            for name in (
                "current_track",
                "track_id",
            ):

                value = getattr(
                    track,
                    name,
                    None,
                )

                if value is not None:
                    snapshot[name] = str(
                        value
                    )

        return snapshot

    # ======================================================
    # LESSON BOOTSTRAP
    # ======================================================

    def _bootstrap_lessons(
        self,
    ) -> None:

        lessons = self.lessons

        if lessons is None:
            return

        define = getattr(
            lessons,
            "define",
            None,
        )

        if not callable(define):
            return

        definitions = (
            (
                "boot",
                "Boot & Logging",
                None,
                lambda d: True,
            ),
            (
                "modules",
                "Module Discovery",
                "boot",
                lambda d: (
                    len(
                        d.state.modules_loaded
                    ) > 0
                ),
            ),
            (
                "scripts",
                "Script Discovery",
                "modules",
                lambda d: (
                    len(
                        d.state.scripts_discovered
                    ) > 0
                ),
            ),
            (
                "proposals",
                "Command Proposals",
                "scripts",
                lambda d: (
                    len(
                        d.state.scripts_proposed
                    ) > 0
                ),
            ),
            (
                "state",
                "Persistent State",
                "proposals",
                lambda d: (
                    STATE_FILE.exists()
                ),
            ),
            (
                "growth",
                "Autonomous Growth",
                "state",
                lambda d: True,
            ),
        )

        for (
            lesson_id,
            title,
            parent,
            criteria,
        ) in definitions:

            try:

                kwargs = {
                    "criteria": criteria,
                }

                if parent is not None:
                    kwargs["parent"] = parent

                define(
                    lesson_id,
                    title,
                    **kwargs,
                )

            except Exception as exc:

                logger.debug(
                    "Lesson definition skipped | "
                    "%s | %s",
                    lesson_id,
                    exc,
                )

    # ======================================================
    # MAIN TICK
    # ======================================================

    def tick(self) -> Dict[str, Any]:

        self.state.last_tick = (
            time.time()
        )

        self._discover_systems()

        self._discover_modules()

        self._decode_scripts()

        if self.lessons is not None:

            evaluate = getattr(
                self.lessons,
                "evaluate",
                None,
            )

            if callable(evaluate):

                try:
                    evaluate(self)
                except Exception as exc:
                    logger.debug(
                        "Lesson evaluation failed: %s",
                        exc,
                    )

        self.state.save()

        return {
            "timestamp": time.time(),
            "system": self.system_snapshot(),
            "modules": len(
                self.state.modules_loaded
            ),
            "scripts": len(
                self.state.scripts_discovered
            ),
            "proposals": len(
                self.state.scripts_proposed
            ),
        }

    # ======================================================
    # MODULE DISCOVERY
    # ======================================================

    def _discover_modules(
        self,
    ) -> None:

        for py in MODULES.glob(
            "*.py"
        ):

            path = str(
                py.resolve()
            )

            if path in self.state.modules_loaded:
                continue

            self.state.modules_loaded.append(
                path
            )

            logger.info(
                "Module discovered: %s",
                py.name,
            )

            self._emit(
                "oracle_module_discovered",
                path=path,
                name=py.name,
            )

    # ======================================================
    # SCRIPT DECODING
    # ======================================================

    def _decode_scripts(
        self,
    ) -> None:

        for script in SCRIPTS.glob(
            "*.json"
        ):

            path = str(
                script.resolve()
            )

            if path not in (
                self.state.scripts_discovered
            ):
                self.state.scripts_discovered.append(
                    path
                )

            if path in (
                self.state.scripts_proposed
            ):
                continue

            try:

                data = json.loads(
                    script.read_text(
                        encoding="utf-8"
                    )
                )

            except Exception as exc:

                logger.warning(
                    "Script decode failed | %s | %s",
                    script.name,
                    exc,
                )

                continue

            if not isinstance(
                data,
                dict,
            ):

                logger.warning(
                    "Ignoring invalid script | %s",
                    script.name,
                )

                continue

            proposal = self._build_script_proposal(
                script,
                data,
            )

            if proposal is None:
                continue

            result = self._submit_proposal(
                proposal
            )

            self.state.scripts_proposed.append(
                path
            )

            self.state.last_proposal = (
                proposal
            )

            logger.info(
                "Script proposal submitted | %s",
                script.name,
            )

            self._emit(
                "oracle_script_proposal",
                script=script.name,
                proposal=proposal,
                result=result,
            )

    # ======================================================
    # SCRIPT PROPOSAL
    # ======================================================

    def _build_script_proposal(
        self,
        script: Path,
        data: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:

        action = data.get(
            "action"
        )

        payload = data.get(
            "data",
            {},
        )

        if not action:
            logger.warning(
                "Script missing action | %s",
                script.name,
            )
            return None

        if not isinstance(
            payload,
            dict,
        ):
            payload = {}

        return {
            "type": "ORACLE_SCRIPT_PROPOSAL",
            "request": "execute_script",
            "script": script.name,
            "script_path": str(
                script.resolve()
            ),
            "action": action,
            "data": payload,
            "source": "oracle_decoder",
            "timestamp": time.time(),
            "system": self.system_snapshot(),
        }

    # ======================================================
    # PROPOSAL BRIDGE
    # ======================================================

    def _submit_proposal(
        self,
        proposal: Dict[str, Any],
    ) -> Optional[Any]:

        oracle = self.oracle

        proposer = getattr(
            oracle,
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
                    "Oracle proposal deferred: %s",
                    exc,
                )

        dialer = self.dialer

        proposer = getattr(
            dialer,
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
                    "Dialer proposal deferred: %s",
                    exc,
                )

        bus = self.event_bus

        emitter = getattr(
            bus,
            "emit",
            None,
        )

        if callable(emitter):

            try:

                emitter(
                    "oracle_decoder_proposal",
                    proposal=proposal,
                )

            except Exception:
                pass

        return None

    # ======================================================
    # EVENT BRIDGE
    # ======================================================

    def _emit(
        self,
        event_type: str,
        **payload: Any,
    ) -> None:

        bus = self.event_bus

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

            except Exception:
                pass

        oracle_emit = getattr(
            self.oracle,
            "emit",
            None,
        )

        if callable(oracle_emit):

            try:

                oracle_emit(
                    event_type,
                    **payload,
                )

            except Exception:
                pass

    # ======================================================
    # LOOP
    # ======================================================

    def _loop(self) -> None:

        while not self.stop_flag.is_set():

            try:
                self.tick()

            except Exception:

                logger.error(
                    "Decoder tick failed:\n%s",
                    traceback.format_exc(),
                )

            self.stop_flag.wait(
                self.TICK_SEC
            )

    # ======================================================
    # START
    # ======================================================

    def start(self) -> bool:

        if (
            self.thread is not None
            and self.thread.is_alive()
        ):
            return False

        self.stop_flag.clear()

        self.thread = threading.Thread(
            target=self._loop,
            daemon=True,
            name="ORACLE-DECODER",
        )

        self.thread.start()

        logger.info(
            "Decoder started"
        )

        return True

    # ======================================================
    # SHUTDOWN
    # ======================================================

    def shutdown(self) -> None:

        self.stop_flag.set()

        if (
            self.thread is not None
            and self.thread.is_alive()
        ):
            self.thread.join(
                timeout=3.0
            )

        self.state.save()

        logger.info(
            "Decoder shutdown"
        )


# ==========================================================
# FACTORY
# ==========================================================

def create_decoder(
    **dependencies: Any,
) -> ODecoder:

    return ODecoder(
        **dependencies
    )


# ==========================================================
# EXPORTS
# ==========================================================

__all__ = [
    "DecoderState",
    "ODecoder",
    "create_decoder",
]