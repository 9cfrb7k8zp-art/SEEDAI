
# ==========================================================
# FILE: oracle_state.py
# PATH: C:\SEED_ROOT\Oracle\oracle_state.py
#
# SEED-AI ORACLE STATE
#
# ROLE
# ----
# Single state container for the Oracle mentor layer.
#
# ARCHITECTURE
# ------------
# Oracle
#   |
#   +--> observes SEED
#   +--> records reports / warnings
#   +--> tracks conflicts
#   +--> tracks Oracle lifecycle state
#   |
#   +--> does NOT own SEED Qbit queues
#   +--> does NOT own SEED HeartbeatEmitter
#   +--> does NOT execute commands
#
# IMPORTANT
# ---------
# This module is the ONLY OracleState implementation.
# oracle_tools.py imports OracleState from this file.
#
# Do not create another OracleState class in oracle_tools.py.
# ==========================================================

from __future__ import annotations

import json
import time
from collections import deque
from enum import Enum, auto
from pathlib import Path
from threading import RLock


# ==========================================================
# PATHS
# ==========================================================

ORACLE_ROOT = Path(__file__).resolve().parent

RUNTIME_ROOT = (
    ORACLE_ROOT / "runtime"
)

STATE_FILE = (
    RUNTIME_ROOT / "oracle_state.json"
)


# ==========================================================
# CONFLICT STATE
# ==========================================================

class ConflictState(Enum):

    NONE = auto()
    SOFT = auto()
    HARD = auto()
    DEADLOCK = auto()


# ==========================================================
# ORACLE STATE
# ==========================================================

class OracleState:

    def __init__(
        self,
        state_file: Path | None = None,
    ):

        self.boot_time = time.time()

        self.state_file = (
            Path(state_file)
            if state_file is not None
            else STATE_FILE
        )

        self.reports = deque(
            maxlen=500
        )

        self.warnings = []

        self.paused = False

        self.last_heartbeat = None

        self.last_report = None

        self.last_advice = None

        self.last_progress_ts = (
            time.time()
        )

        self.conflict_state = (
            ConflictState.NONE
        )

        self.conflict_ts = None

        self.loaded_modules = {}

        self.errors_seen = 0

        self._lock = RLock()

        self.load()


    # ======================================================
    # REPORTS
    # ======================================================

    def add_report(
        self,
        report,
    ):

        with self._lock:

            self.reports.append(
                report
            )

            self.last_report = report

            self.last_progress_ts = (
                time.time()
            )


    # ======================================================
    # WARNINGS
    # ======================================================

    def add_warning(
        self,
        warning,
    ):

        with self._lock:

            self.warnings.append(
                {
                    "time": time.time(),
                    "warning": str(warning),
                }
            )


    # ======================================================
    # CONFLICT
    # ======================================================

    def set_conflict(
        self,
        state,
    ):

        with self._lock:

            if isinstance(
                state,
                ConflictState,
            ):

                self.conflict_state = state

            else:

                self.conflict_state = (
                    ConflictState.NONE
                )

            self.conflict_ts = (
                time.time()
            )


    # ======================================================
    # MODULE TRACKING
    # ======================================================

    def record_module(
        self,
        name,
        *,
        loaded,
        reason=None,
    ):

        with self._lock:

            self.loaded_modules[
                str(name)
            ] = {

                "loaded":
                    bool(loaded),

                "reason":
                    reason,

                "time":
                    time.time(),
            }


    # ======================================================
    # SNAPSHOT
    # ======================================================

    def snapshot(self):

        with self._lock:

            return {

                "boot_time":
                    self.boot_time,

                "uptime":
                    time.time()
                    - self.boot_time,

                "paused":
                    self.paused,

                "reports":
                    len(self.reports),

                "warnings":
                    len(self.warnings),

                "last_heartbeat":
                    self.last_heartbeat,

                "last_report":
                    self.last_report,

                "last_advice":
                    self.last_advice,

                "last_progress_ts":
                    self.last_progress_ts,

                "conflict_state":
                    self.conflict_state.name,

                "conflict_ts":
                    self.conflict_ts,

                "loaded_modules":
                    dict(
                        self.loaded_modules
                    ),

                "errors_seen":
                    self.errors_seen,
            }


    # ======================================================
    # SAVE
    # ======================================================

    def save(self):

        try:

            self.state_file.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            snapshot = self.snapshot()

            temporary = (
                self.state_file.with_suffix(
                    ".tmp"
                )
            )

            temporary.write_text(
                json.dumps(
                    snapshot,
                    indent=2,
                    default=str,
                ),
                encoding="utf-8",
            )

            temporary.replace(
                self.state_file
            )

            return True

        except Exception:

            return False


    # ======================================================
    # LOAD
    # ======================================================

    def load(self):

        if not self.state_file.exists():

            return False

        try:

            data = json.loads(
                self.state_file.read_text(
                    encoding="utf-8"
                )
            )

            with self._lock:

                self.paused = bool(
                    data.get(
                        "paused",
                        False,
                    )
                )

                self.last_heartbeat = (
                    data.get(
                        "last_heartbeat"
                    )
                )

                self.last_report = (
                    data.get(
                        "last_report"
                    )
                )

                self.last_advice = (
                    data.get(
                        "last_advice"
                    )
                )

                self.last_progress_ts = (
                    data.get(
                        "last_progress_ts",
                        time.time(),
                    )
                )

                conflict_name = (
                    data.get(
                        "conflict_state",
                        "NONE",
                    )
                )

                try:

                    self.conflict_state = (
                        ConflictState[
                            conflict_name
                        ]
                    )

                except Exception:

                    self.conflict_state = (
                        ConflictState.NONE
                    )

                self.conflict_ts = (
                    data.get(
                        "conflict_ts"
                    )
                )

                self.loaded_modules = (
                    data.get(
                        "loaded_modules",
                        {},
                    )
                )

                self.errors_seen = int(
                    data.get(
                        "errors_seen",
                        0,
                    )
                )

            return True

        except Exception:

            return False
