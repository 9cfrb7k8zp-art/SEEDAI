
# ==========================================================
# FILE: oracle_tools.py
# PATH: C:\SEED_ROOT\Oracle\oracle_tools.py
#
# SEED-AI ORACLE :: HYBRID COGNITIVE CONTROL CORE
#
# ROLE
# ----
# Conflict-aware AI OS mentor, observer, diagnostician,
# and command/request proposal layer.
#
# ARCHITECTURE — LOCKED
# ---------------------
#
#                         OBSERVATION
#                              |
#                              v
#                           Oracle
#                              |
#                    diagnosis / proposal
#                              |
#                              v
#                    complete Qbit proposal
#                              |
#                              v
#                       HeartbeatEmitter
#                              |
#                              v
#                       QbitQueueLoop
#                              |
#                              v
#                  QbitDialer.create_task()
#                              |
#                              v
#                        Thought Loop
#                              |
#                              v
#                        ComputeBrain
#                              |
#                              v
#                       ThoughtPacket
#                              |
#                              v
#                     TransformerBrain
#                              |
#                              v
#                       command proposal
#                              |
#                              v
#                  QbitDialer.submit_command()
#                              |
#                              v
#                      AUTHORITATIVE EXECUTION
#
# OWNERSHIP
# ---------
# OracleState       = Oracle state only
# Oracle            = observation / diagnosis / proposal
# HeartbeatEmitter  = heartbeat transport
# QbitQueueLoop     = temporal thought-loop admission
# Qbit              = data + identity + lineage
# TrackSystem       = track ownership/context
# ComputeBrain      = interpretation
# TransformerBrain  = transformation/proposal
# QbitDialer        = command authority
# submit_command()  = sole command admission authority
#
# Oracle NEVER:
#   - creates a competing SEED Qbit queue
#   - consumes the authoritative QbitQueueLoop queue
#   - directly executes commands
#   - calls submit_command() as a shortcut
#   - creates another HeartbeatEmitter
#   - creates another QbitDialer
#   - replaces TrackSystem ownership
#
# ==========================================================

from __future__ import annotations

__all__ = [
    "attach",
    "Oracle",
]


# ==========================================================
# STANDARD LIBRARY
# ==========================================================

import asyncio
import json
import logging
import sys
import threading
import time

from pathlib import Path
from queue import Empty


# ==========================================================
# ORACLE STATE
#
# IMPORTANT:
# OracleState lives ONLY in oracle_state.py.
# ==========================================================

from .oracle_state import (
    ConflictState,
    OracleState,
)


# ==========================================================
# PATHS
# ==========================================================

ORACLE_ROOT = (
    Path(__file__).resolve().parent
)

RUNTIME_ROOT = (
    ORACLE_ROOT / "runtime"
)

LOGS = (
    RUNTIME_ROOT / "logs"
)

REPORTS = (
    RUNTIME_ROOT / "reports"
)

MODULES = (
    RUNTIME_ROOT / "modules"
)

ARCHIVE = (
    RUNTIME_ROOT / "archive"
)

STATE_FILE = (
    RUNTIME_ROOT / "oracle_state.json"
)


for path in (
    RUNTIME_ROOT,
    LOGS,
    REPORTS,
    MODULES,
    ARCHIVE,
):

    path.mkdir(
        parents=True,
        exist_ok=True,
    )


# ==========================================================
# PROTECTED CORE MODULES
# ==========================================================

CORE_MODULES = {

    "oracle_tools.py",

    "oracle_state.py",

    "seed_core.py",

    "devhud.py",
}


# ==========================================================
# LOGGING
# ==========================================================

log = logging.getLogger(
    "ORACLE"
)


if not log.handlers:

    log.setLevel(
        logging.INFO
    )

    formatter = logging.Formatter(
        "[ORACLE] %(asctime)s | "
        "%(levelname)s | %(message)s"
    )

    file_handler = (
        logging.FileHandler(
            LOGS / "oracle.log",
            encoding="utf-8",
        )
    )

    stream_handler = (
        logging.StreamHandler(
            sys.stdout
        )
    )

    file_handler.setFormatter(
        formatter
    )

    stream_handler.setFormatter(
        formatter
    )

    log.addHandler(
        file_handler
    )

    log.addHandler(
        stream_handler
    )


# ==========================================================
# ORACLE CORE
# ==========================================================

class Oracle:

    def __init__(
        self,
        loop=None,
        ethics=None,
        intent=None,
        boot_cycle=None,
        SEEDCore=None,
        storage_root="./SEED_ROOT",
        *args,
        **kwargs,
    ):

        self.storage_root = (
            Path(storage_root)
        )

        self.state = (
            OracleState(
                state_file=STATE_FILE
            )
        )

        self.log = logging.getLogger(
            "Oracle"
        )

        # --------------------------------------------------
        # SINGLE CANONICAL SEED REFERENCE
        # --------------------------------------------------

        self.seedcore = SEEDCore

        # --------------------------------------------------
        # COGNITIVE REFERENCES
        # --------------------------------------------------

        self.ethics = ethics

        self.intent = intent

        self.loop = loop

        self.boot_cycle = boot_cycle

        # --------------------------------------------------
        # RUNTIME REFERENCES
        #
        # These are references to authoritative SEED
        # objects. Oracle does not instantiate them.
        # --------------------------------------------------

        self.event_bus = None

        self.qbit = None

        self.qbit_dialer = None

        self.qbit_queue_loop = None

        self.heartbeatemitter = None

        self.track_system = None

        # --------------------------------------------------
        # LIFECYCLE
        # --------------------------------------------------

        self._stop = (
            threading.Event()
        )

        self.active = False

        self._started = False

        # --------------------------------------------------
        # THREADS
        #
        # Threads are created here but started only after
        # attach/start logic has established the SEED
        # references. This prevents the old race where
        # active=False caused the threads to immediately
        # exit during __init__.
        # --------------------------------------------------

        self.left = threading.Thread(
            target=self._execution_loop,
            daemon=True,
            name="ORACLE-EXECUTION",
        )

        self.right = threading.Thread(
            target=self._reflection_loop,
            daemon=True,
            name="ORACLE-REFLECTION",
        )

        self.loader = threading.Thread(
            target=self._module_loader_loop,
            daemon=True,
            name="ORACLE-MODULE-LOADER",
        )

        log.info(
            "Oracle object created | "
            "passive until SEED attachment"
        )


    # ======================================================
    # RUNTIME DISCOVERY
    # ======================================================

    def _discover_runtime_objects(
        self,
        seedcore=None,
    ):

        core = (
            seedcore
            or self.seedcore
        )

        if core is None:

            return False

        self.seedcore = core

        # --------------------------------------------------
        # Direct authoritative references first.
        # --------------------------------------------------

        candidates = {

            "event_bus": (
                "event_bus",
                "EVENT_BUS",
            ),

            "qbit": (
                "qbit",
                "Qbit",
                "qbit_instance",
            ),

            "qbit_dialer": (
                "qbit_dialer",
                "QbitDialer",
                "dialer",
            ),

            "qbit_queue_loop": (
                "qbit_queue_loop",
                "queue_loop",
                "QbitQueueLoop",
            ),

            "heartbeatemitter": (
                "heartbeatemitter",
                "heartbeat_emitter",
                "HeartbeatEmitter",
            ),

            "track_system": (
                "track_system",
                "TrackSystem",
            ),
        }

        for attribute, names in (
            candidates.items()
        ):

            for name in names:

                try:

                    value = getattr(
                        core,
                        name,
                        None,
                    )

                except Exception:

                    value = None

                if value is not None:

                    setattr(
                        self,
                        attribute,
                        value,
                    )

                    break

        return True


    # ======================================================
    # ACTIVATION
    # ======================================================

    async def activate(self):

        if self.boot_cycle is not None:

            try:

                await self.boot_cycle.wait_for(
                    "CORE_READY",
                    "EVENT_BUS_READY",
                )

            except Exception as exc:

                log.debug(
                    "Oracle boot-cycle wait unavailable: %s",
                    exc,
                )

        self._discover_runtime_objects()

        self.active = True

        self._start_threads()

        log.info(
            "Oracle activated"
        )

        return True


    # ======================================================
    # THREAD START
    # ======================================================

    def _start_threads(self):

        if self._started:

            return

        self._started = True

        self.active = True

        self._stop.clear()

        for thread in (
            self.left,
            self.right,
            self.loader,
        ):

            if not thread.is_alive():

                thread.start()


    # ======================================================
    # EXECUTION LOOP
    #
    # IMPORTANT:
    # Oracle DOES NOT pull from the authoritative
    # qbit_queue. That would steal Qbits from the normal
    # Thought Loop.
    # ======================================================

    def _execution_loop(self):

        while not self._stop.is_set():

            if not self.active:

                self._stop.wait(
                    0.25
                )

                continue

            try:

                self.state.last_heartbeat = (
                    time.time()
                )

                self._discover_runtime_objects()

                self.state.last_progress_ts = (
                    time.time()
                )

                self.state.save()

            except Exception as exc:

                self.state.errors_seen += 1

                self.state.add_warning(
                    f"Oracle execution loop: {exc}"
                )

                log.debug(
                    "Oracle execution loop error: %s",
                    exc,
                )

            self._stop.wait(
                0.25
            )


    # ======================================================
    # REFLECTION LOOP
    # ======================================================

    def _reflection_loop(self):

        while not self._stop.is_set():

            if self.active:

                try:

                    self.state.last_heartbeat = (
                        time.time()
                    )

                except Exception as exc:

                    log.debug(
                        "Oracle reflection error: %s",
                        exc,
                    )

            self._stop.wait(
                1.0
            )


    # ======================================================
    # MODULE LOADER LOOP
    #
    # Actual lifecycle gating remains owned by the Oracle
    # package initializer / gate. This loop does not
    # autonomously construct SEED runtime components.
    # ======================================================

    def _module_loader_loop(self):

        while not self._stop.is_set():

            if self.active:

                # Intentionally passive.
                #
                # The lifecycle-gated Oracle __init__.py
                # controls module discovery/loading.
                #
                # Do not auto-create SEED components here.

                pass

            self._stop.wait(
                1.0
            )


    # ======================================================
    # ATTACH
    # ======================================================

    def attach(
        self,
        seedcore,
    ):

        if seedcore is None:

            raise ValueError(
                "Oracle.attach requires SEEDCore"
            )

        self.seedcore = seedcore

        self._discover_runtime_objects(
            seedcore
        )

        # --------------------------------------------------
        # IMPORTANT:
        #
        # Never create seedcore.qbit_queue here.
        #
        # The authoritative QbitQueueLoop belongs to SEED.
        # Creating Queue() here would create a second
        # transport path and break the locked architecture.
        # --------------------------------------------------

        log.info(
            "Oracle attached to SEED Core | "
            "authoritative runtime references discovered"
        )

        if not self._started:

            self._start_threads()

        return self


    # ======================================================
    # CORE COGNITIVE REFERENCES
    # ======================================================

    def attach_core(
        self,
        ethics,
        intent,
    ):

        self.ethics = ethics

        self.intent = intent


    # ======================================================
    # REPORT INPUT
    # ======================================================

    def receive_report(
        self,
        report: dict,
    ):

        if not isinstance(
            report,
            dict,
        ):

            report = {
                "payload": report
            }

        try:

            self.state.add_report(
                report
            )

            self.state.last_report = (
                report
            )

            self.log.debug(
                "Report received | keys=%s",
                list(report.keys()),
            )

            return self.analyze_report(
                report
            )

        except Exception as exc:

            self.state.errors_seen += 1

            self.state.add_warning(
                f"receive_report: {exc}"
            )

            self.log.error(
                "Failed to receive report: %s",
                exc,
            )

            return None


    # ======================================================
    # REPORT ANALYSIS
    # ======================================================

    def analyze_report(
        self,
        report,
    ):

        findings = []

        actions = []

        if report.get(
            "event"
        ) == "SYSTEM_LIMP":

            self.state.paused = True

            self.state.set_conflict(
                ConflictState.SOFT
            )

            findings.append(
                "limp_mode"
            )

            actions.append(
                "pause Oracle proposals"
            )

        if (
            "exception"
            in report
        ):

            findings.append(
                "runtime_exception"
            )

            actions.append(
                "trace dependency chain"
            )

        advice = {

            "time":
                time.time(),

            "findings":
                findings,

            "actions":
                actions,
        }

        self.state.last_advice = (
            advice
        )

        self.state.save()

        return advice


    # ======================================================
    # PAUSE / RESUME
    # ======================================================

    def pause(
        self,
        reason="PAUSED",
    ):

        self.state.paused = True

        self.state.add_warning(
            reason
        )

        self.state.save()

        log.warning(
            "Oracle paused | %s",
            reason,
        )


    def resume(self):

        if self._stop.is_set():

            return False

        self.state.paused = False

        self.state.set_conflict(
            ConflictState.NONE
        )

        self.state.save()

        log.info(
            "Oracle resumed"
        )

        return True


    # ======================================================
    # QBIT PROPOSAL TRANSPORT
    #
    # This is intentionally an ADAPTER boundary.
    #
    # Oracle does not execute commands.
    #
    # The actual Qbit construction contract will be aligned
    # to QbitDialer.create_task() when that module is updated.
    #
    # Oracle's proposal must travel through the authoritative
    # HeartbeatEmitter -> QbitQueueLoop path.
    # ======================================================

    def emit_qbit_proposal(
        self,
        qbit_payload,
    ):

        if self.state.paused:

            log.warning(
                "Oracle Qbit proposal blocked | Oracle paused"
            )

            return False

        self._discover_runtime_objects()

        emitter = (
            self.heartbeatemitter
        )

        if emitter is None:

            log.warning(
                "Oracle Qbit proposal blocked | "
                "HeartbeatEmitter unavailable"
            )

            return False

        if not isinstance(
            qbit_payload,
            dict,
        ):

            log.warning(
                "Oracle Qbit proposal blocked | "
                "payload must be dict"
            )

            return False

        # --------------------------------------------------
        # Oracle supplies DATA to the existing heartbeat
        # transport. It does not create a new queue.
        # --------------------------------------------------

        try:

            push = getattr(
                emitter,
                "push",
                None,
            )

            if callable(push):

                result = push(
                    qbit_payload
                )

            else:

                emit = getattr(
                    emitter,
                    "emit",
                    None,
                )

                if not callable(
                    emit
                ):

                    log.warning(
                        "HeartbeatEmitter has no push/emit interface"
                    )

                    return False

                result = emit(
                    qbit_payload
                )

            self.state.last_progress_ts = (
                time.time()
            )

            self.state.save()

            log.info(
                "Oracle Qbit proposal submitted to "
                "authoritative HeartbeatEmitter"
            )

            return (
                result
                if result is not None
                else True
            )

        except Exception as exc:

            self.state.errors_seen += 1

            self.state.add_warning(
                f"Qbit proposal transport failed: {exc}"
            )

            self.state.save()

            log.exception(
                "Oracle Qbit proposal transport failed"
            )

            return False


    # ======================================================
    # STOP
    # ======================================================

    def stop(self):

        self.active = False

        self._stop.set()

        self.state.paused = True

        self.state.save()

        log.info(
            "Oracle stopped"
        )


# ==========================================================
# SINGLETON / ATTACH ENTRY
# ==========================================================

_ORACLE_INSTANCE = None


def attach(
    seedcore,
    loop=None,
):

    global _ORACLE_INSTANCE

    if seedcore is None:

        raise ValueError(
            "attach requires seedcore"
        )

    if _ORACLE_INSTANCE is None:

        if loop is None:

            try:

                loop = (
                    asyncio.get_event_loop()
                )

            except RuntimeError:

                loop = (
                    asyncio.new_event_loop()
                )

                asyncio.set_event_loop(
                    loop
                )

        _ORACLE_INSTANCE = Oracle(
            loop=loop,
            SEEDCore=seedcore,
            ethics=getattr(
                seedcore,
                "ethics_manager",
                None,
            ),
            intent=getattr(
                seedcore,
                "intent_engine",
                None,
            ),
        )

        log.info(
            "Oracle singleton instance created"
        )

    # ------------------------------------------------------
    # Always reattach the authoritative SEED core safely.
    # ------------------------------------------------------

    _ORACLE_INSTANCE.attach(
        seedcore
    )

    _ORACLE_INSTANCE.attach_core(
        ethics=getattr(
            seedcore,
            "ethics_manager",
            None,
        ),
        intent=getattr(
            seedcore,
            "intent_engine",
            None,
        ),
    )

    return _ORACLE_INSTANCE
