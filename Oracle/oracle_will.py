# ==========================================================
# SEED-AI ORACLE :: WILL COMPONENT
#
# File: oracle_will.py
# Path: C:\SEED_ROOT\Oracle\oracle_will.py
#
# ROLE
# ----
# Intent / decision proposal layer for SEED-AI.
#
# IMPORTANT
# ---------
# Will is NOT command authority.
#
# Will does NOT:
# - consume Qbits from the authoritative queue
# - execute commands
# - directly call submit_command()
# - create Qbits
# - create queues
# - create a Dialer
# - create Heartbeat
#
# Will observes system state and produces proposals.
# ==========================================================

from __future__ import annotations

import logging
import threading
import time
from enum import Enum, auto
from typing import Any, Dict, Optional


# ==========================================================
# LOGGING
# ==========================================================

log = logging.getLogger("ORACLE_WILL")

if not log.handlers:
    log.setLevel(logging.INFO)

    fmt = logging.Formatter(
        "[ORACLE_WILL] %(asctime)s | "
        "%(levelname)s | %(message)s"
    )

    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    log.addHandler(sh)

log.propagate = False


# ==========================================================
# CONFLICT STATES
# ==========================================================

class ConflictState(Enum):
    NONE = auto()
    SOFT = auto()
    HARD = auto()
    DEADLOCK = auto()


# ==========================================================
# WILL COMPONENT
# ==========================================================

class Will:

    def __init__(
        self,
        oracle: Any = None,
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

        self.oracle = oracle

        self.registry = registry
        self.dialer = dialer
        self.event_bus = event_bus
        self.track_system = track_system
        self.qbit = qbit
        self.qbit_queue = qbit_queue
        self.heartbeat = heartbeat
        self.compute_brain = compute_brain
        self.transformer_brain = transformer_brain

        self.seed_core = getattr(
            oracle,
            "seed_core",
            None,
        )

        self.state: Dict[str, Any] = {
            "last_decision": None,
            "confidence": 1.0,
            "last_proposal": None,
            "last_snapshot": None,
            "cycles": 0,
        }
        self.max_cycles_per_session = 300
        self.max_proposals_per_session = 8
        self._proposal_count = 0
        self._last_proposal_signature = None

        self._stop = threading.Event()
        self.thread: Optional[threading.Thread] = None

        self._discover_systems()

        if auto_start:
            self.start()

        log.info(
            "Will initialized"
        )

    # ======================================================
    # SYSTEM ATTACHMENT
    # ======================================================

    def attach(
        self,
        oracle: Any = None,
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

        if oracle is not None:
            self.oracle = oracle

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

        self.seed_core = getattr(
            self.oracle,
            "seed_core",
            self.seed_core,
        )

        self._discover_systems()

        return True

    # ======================================================
    # SYSTEM DISCOVERY
    # ======================================================

    def _discover_systems(self) -> None:

        core = self.oracle

        if core is None:
            core = self.seed_core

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
                    "heartbeat_emitter",
                    "heartbeatemitter",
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
    # SYSTEM SNAPSHOT
    # ======================================================

    def system_snapshot(self) -> Dict[str, Any]:

        snapshot = {
            "timestamp": time.time(),
            "oracle": self.oracle is not None,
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
        }

        queue = self.qbit_queue

        if queue is not None:

            for name in (
                "qsize",
                "size",
            ):

                method = getattr(
                    queue,
                    name,
                    None,
                )

                if callable(method):

                    try:
                        snapshot["qbit_count"] = int(
                            method()
                        )
                        break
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
                    snapshot[name] = str(value)

        qbit = self.qbit

        if qbit is not None:

            for name in (
                "qbit_id",
                "task_id",
                "track_id",
            ):

                value = getattr(
                    qbit,
                    name,
                    None,
                )

                if value is not None:
                    snapshot[name] = str(value)

        return snapshot

    # ======================================================
    # PERCEPTION
    # ======================================================

    def perceive(self) -> Dict[str, Any]:

        snapshot = self.system_snapshot()

        conflict = ConflictState.NONE

        oracle_state = getattr(
            self.oracle,
            "state",
            None,
        )

        if oracle_state is not None:

            conflict = getattr(
                oracle_state,
                "conflict_state",
                ConflictState.NONE,
            )

        modules_loaded = []

        if oracle_state is not None:

            loaded = getattr(
                oracle_state,
                "loaded_modules",
                None,
            )

            if isinstance(
                loaded,
                dict,
            ):
                modules_loaded = list(
                    loaded.keys()
                )

            elif isinstance(
                loaded,
                list,
            ):
                modules_loaded = list(
                    loaded
                )

        snapshot["conflict"] = conflict.name

        return {
            "snapshot": snapshot,
            "conflict": conflict,
            "modules_loaded": modules_loaded,
        }

    # ======================================================
    # EVALUATION
    # ======================================================

    def evaluate(
        self,
        inputs: Dict[str, Any],
    ) -> list:

        actions = []

        conflict = inputs.get(
            "conflict",
            ConflictState.NONE,
        )

        snapshot = inputs.get(
            "snapshot",
            {},
        )

        qbit_count = snapshot.get(
            "qbit_count",
            0,
        )

        if conflict in (
            ConflictState.HARD,
            ConflictState.DEADLOCK,
        ):
            actions.append(
                "resolve_conflict"
            )

        if qbit_count > 0:
            actions.append(
                "process_qbit"
            )

        if not inputs.get(
            "modules_loaded"
        ):
            actions.append(
                "load_module"
            )

        return actions

    # ======================================================
    # PLANNING
    # ======================================================

    def plan(
        self,
        actions: list,
    ) -> Optional[str]:

        priority = (
            "resolve_conflict",
            "process_qbit",
            "load_module",
        )

        for choice in priority:

            if choice in actions:
                return choice

        return None

    # ======================================================
    # PROPOSAL ACTION
    # ======================================================

    def act(
        self,
        decision: Optional[str],
    ) -> Optional[Any]:

        if decision is None:
            return None

        self.state["last_decision"] = decision

        proposal = {
            "type": "ORACLE_WILL_PROPOSAL",
            "decision": decision,
            "source": "oracle_will",
            "timestamp": time.time(),
            "system": self.system_snapshot(),
        }

        self.state["last_proposal"] = proposal

        return self._submit_proposal(
            proposal
        )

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
                log.debug(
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
                log.debug(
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
                    "oracle_will_proposal",
                    **proposal,
                )
            except Exception:
                pass

        return None

    # ======================================================
    # MAIN LOOP
    # ======================================================

    def _loop(self) -> None:

        while not self._stop.is_set():

            try:

                inputs = self.perceive()

                actions = self.evaluate(
                    inputs
                )

                decision = self.plan(
                    actions
                )

                snapshot = inputs.get("snapshot", {}) if isinstance(inputs, dict) else {}
                modules_loaded = inputs.get("modules_loaded", []) if isinstance(inputs, dict) else []
                conflict = inputs.get("conflict", ConflictState.NONE)
                signature = (
                    decision,
                    getattr(conflict, "name", str(conflict)),
                    int(snapshot.get("qbit_count", 0) or 0),
                    tuple(sorted(str(item) for item in modules_loaded)),
                )
                if (
                    decision
                    and signature != self._last_proposal_signature
                    and self._proposal_count < self.max_proposals_per_session
                ):
                    self.act(decision)
                    self._last_proposal_signature = signature
                    self._proposal_count += 1

                self.state["cycles"] += 1
                if (
                    self.state["cycles"] >= self.max_cycles_per_session
                    or self._proposal_count >= self.max_proposals_per_session
                ):
                    log.info(
                        "Will bounded observation session complete | cycles=%s | proposals=%s",
                        self.state["cycles"],
                        self._proposal_count,
                    )
                    self._stop.set()
                    return

            except Exception:

                log.exception(
                    "Will cycle failed"
                )

            self._stop.wait(
                1.0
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

        self._stop.clear()

        self.thread = threading.Thread(
            target=self._loop,
            daemon=True,
            name="ORACLE-WILL",
        )

        self.thread.start()

        log.info(
            "Will running"
        )

        return True

    # ======================================================
    # STOP
    # ======================================================

    def stop(self) -> None:

        self._stop.set()

        if (
            self.thread is not None
            and self.thread.is_alive()
        ):
            self.thread.join(
                timeout=2.0
            )

        log.info(
            "Will stopped"
        )


# ==========================================================
# COMPATIBILITY ALIAS
# ==========================================================

OracleWill = Will


# ==========================================================
# SINGLETON
# ==========================================================

WILL: Optional[Will] = None


def attach_will(
    oracle: Any,
    **dependencies: Any,
) -> Will:

    global WILL

    if WILL is None:

        WILL = Will(
            oracle=oracle,
            **dependencies,
        )

    else:

        WILL.attach(
            oracle=oracle,
            **dependencies,
        )

    return WILL