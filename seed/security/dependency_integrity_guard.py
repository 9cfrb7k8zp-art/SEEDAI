# ======================================================
# SEED-AI Dependency Integrity Guard (Cyclic / Stateful)
# ======================================================
# File: dependency_integrity_guard.py
# Path: SEED_ROOT/seed/security/dependency_integrity_guard.py
#
# Role:
#   Long-lived system observer that respects delayed
#   cognition, phased wake-up, and interdependent loops.
#
# Core Rules:
#   - Core code is immutable
#   - No hot patching
#   - Observe → Reason → Intend → Build → Promote
# ======================================================

import sys
import os
import inspect
import hashlib
import traceback
import json
import platform
import time
import threading
from types import ModuleType
from datetime import datetime


# ------------------------------------------------------
# Optional core interfaces (late-bound)
# ------------------------------------------------------
try:
    from seed.core.qbit_dialer import QbitDialer
except Exception:
    QbitDialer = None

try:
    from seed.build.build_manager import BuildManager
except Exception:
    BuildManager = None


# ======================================================
# Dependency Integrity Guard
# ======================================================
class DependencyIntegrityGuard:
    OUTBOX_PATH = os.path.join(
        "SEED_ROOT", "seed", "skills", "outbox"
    )

    # -----------------------------
    # Timing model (seconds)
    # -----------------------------
    WAKE_DELAY = 60          # allow system to "wake"
    STABILIZE_TIME = 540      # allow loops to sync
    SCAN_INTERVAL = 180       # normal observation cycle
    DEEP_SCAN_INTERVAL = 600 # heavier inspection
    EMIT_COOLDOWN = 360      # prevent intent spam

    # -----------------------------
    def __init__(self, qbit=None, build_manager=None):
        # Observer-only: never construct QbitDialer during security import.
        # Main3 binds the authoritative runtime object later.
        self.qbit = qbit
        self.build_manager = build_manager

        self.environment = self._snapshot_environment()
        self.issues = []
        self.last_emit_time = 0
        self.last_deep_scan = 0
        self.running = False

        self._thread = threading.Thread(
            target=self._run_loop,
            daemon=True
        )

    # ==================================================
    # AUTO START (called by __init__.py)
    # ==================================================
    def bind_runtime(self, *, qbit=None, build_manager=None):
        if qbit is not None:
            self.qbit = qbit
        if build_manager is not None:
            self.build_manager = build_manager

    def start(self):
        if not self.running:
            self.running = True
            if self.qbit is None:
                self.running = False
                return False
            self._thread.start()
        return True

    # ==================================================
    # MAIN LIFE CYCLE LOOP
    # ==================================================
    def _run_loop(self):
        # Phase 1: Wake
        time.sleep(self.WAKE_DELAY)

        # Phase 2: Stabilize
        time.sleep(self.STABILIZE_TIME)

        # Phase 3: Observe continuously
        while self.running:
            cycle_start = time.time()

            self._light_scan()

            if (cycle_start - self.last_deep_scan) >= self.DEEP_SCAN_INTERVAL:
                self._deep_scan()
                self.last_deep_scan = cycle_start

            self._evaluate_and_emit()

            elapsed = time.time() - cycle_start
            sleep_time = max(1, self.SCAN_INTERVAL - elapsed)
            time.sleep(sleep_time)

    # ==================================================
    # ENVIRONMENT SNAPSHOT
    # ==================================================
    def _snapshot_environment(self):
        return {
            "python_version": sys.version,
            "platform": platform.platform(),
            "architecture": platform.machine(),
            "executable": sys.executable,
            "boot_time": datetime.utcnow().isoformat(),
        }

    # ==================================================
    # LIGHT SCAN (cheap, frequent)
    # ==================================================
    def _light_scan(self):
        self.issues.clear()

        # Check EventBus / Qbit health indirectly
        if self.qbit and not callable(getattr(self.qbit, "emit", None)):
            self._flag_issue(
                category="QBIT_DEGRADED",
                detail="QbitDialer emit not callable"
            )

        # Detect exception pressure
        if hasattr(sys, "last_traceback") and sys.last_traceback:
            self._flag_issue(
                category="RUNTIME_EXCEPTION_PRESSURE",
                detail="Unhandled exception residue detected"
            )

    # ==================================================
    # DEEP SCAN (expensive, sparse)
    # ==================================================
    def _deep_scan(self):
        for name, module in list(sys.modules.items()):
            if not isinstance(module, ModuleType):
                continue

            try:
                path = getattr(module, "__file__", None)
                if not path or not path.endswith(".py"):
                    continue

                source = inspect.getsource(module)
                digest = hashlib.sha256(source.encode()).hexdigest()

                # Heuristic markers
                if any(k in source for k in ("FIXME", "TODO", "HACK")):
                    self._flag_issue(
                        category="CODE_INSTABILITY_MARKER",
                        module=name,
                        path=path,
                        fingerprint=digest,
                        detail="Unresolved development markers"
                    )

            except SyntaxError as e:
                self._flag_issue(
                    category="SYNTAX_FAILURE",
                    module=name,
                    path=path,
                    detail=str(e),
                    trace=traceback.format_exc()
                )

            except Exception:
                self._flag_issue(
                    category="INSPECTION_FAILURE",
                    module=name,
                    path=path,
                    detail="Deep inspection failed",
                    trace=traceback.format_exc()
                )

    # ==================================================
    # ISSUE HANDLING
    # ==================================================
    def _flag_issue(
        self,
        category,
        detail,
        module=None,
        path=None,
        fingerprint=None,
        trace=None
    ):
        self.issues.append({
            "category": category,
            "detail": detail,
            "module": module,
            "path": path,
            "fingerprint": fingerprint,
            "trace": trace,
            "risk": self._risk_score(category),
            "time": datetime.utcnow().isoformat()
        })

    def _risk_score(self, category):
        return {
            "SYNTAX_FAILURE": 9,
            "QBIT_DEGRADED": 8,
            "RUNTIME_EXCEPTION_PRESSURE": 7,
            "INSPECTION_FAILURE": 6,
            "CODE_INSTABILITY_MARKER": 4
        }.get(category, 5)

    # ==================================================
    # EMISSION LOGIC (THOUGHTFUL, NOT REACTIVE)
    # ==================================================
    def _evaluate_and_emit(self):
        if not self.issues:
            return

        now = time.time()
        if now - self.last_emit_time < self.EMIT_COOLDOWN:
            return  # allow reasoning loops to settle

        payload = {
            "intent": "SYSTEM_STABILITY_REGENERATION",
            "environment": self.environment,
            "issues": self.issues,
            "constraints": {
                "no_core_modification": True,
                "sandbox_rebuild_only": True,
                "signature_required": True,
                "promotion_via_outbox": True
            },
            "output_path": self.OUTBOX_PATH,
            "cycle_time": now
        }

        if self.qbit:
            self.qbit.emit("STABILITY_INTENT", payload)

        if self.build_manager:
            self.build_manager.queue_repair(payload)

        self._write_manifest(payload)
        self.last_emit_time = now

    # ==================================================
    # MANIFEST OUTPUT
    # ==================================================
    def _write_manifest(self, payload):
        os.makedirs(self.OUTBOX_PATH, exist_ok=True)
        fname = f"stability_intent_{int(time.time())}.json"
        path = os.path.join(self.OUTBOX_PATH, fname)

        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
        except Exception:
            pass
