### ==========================================================
# SEED-AI Security Subsystem (EXECUTION SPINE)
# Path: seed/security/__init__.py
#
# Role:
#   - Observer + auditor ONLY
#   - No authority
#   - No emit ownership
#   - No loop control
#   - QbitDialer is sole governor
# ==========================================================

import os
import sys
import importlib
import threading
import time
import traceback
import inspect
from pathlib import Path

from SRegistry import register_node

THIS_PATH = Path(__file__).parent

register_node(
    name="seed.security",
    path=THIS_PATH,
    parent=THIS_PATH.parent,
    group="core",
    role="execution-spine",
    update_domain="runtime-security",
)

# ==========================================================
# RESOLVE QBIT AUTHORITY WITHOUT BLOCKING BOOT
# ==========================================================
# Security is an observer. It must never hold the Main3 boot
# path waiting for QbitDialer and must never construct one.

def resolve_qbit_dialer():
    mod = sys.modules.get("seed.core.dialers.qbit_dialer")
    if mod is not None:
        return getattr(mod, "QbitDialer", None)
    return None

QbitDialer = resolve_qbit_dialer()

if QbitDialer is None:
    sys.stderr.write(
        "[SECURITY] QbitDialer not yet available; passive late-bind mode\n"
    )

# ==========================================================
# SECURITY REGISTRY
# ==========================================================
class SecurityRegistry:
    CYCLE_INTERVAL = 360

    def __init__(self):
        self.modules = {}
        self.module_status = {}
        self.failures = []

        self._stop_flag = threading.Event()
        self._cycle_thread = threading.Thread(
            target=self._cycle_loop, daemon=True
        )

    # ---------------------------
    # SAFE EMIT GUARD
    # ---------------------------
    def _guard_emit(self, module, name):
        emit_attr = getattr(module, "emit", None)
        if emit_attr is None:
            return

        if not callable(emit_attr):
            tb = "".join(traceback.format_stack(limit=6))
            sys.stderr.write(
                f"[SECURITY WARNING] {name}.emit invalid\n"
                f"  type={type(emit_attr)} value={repr(emit_attr)}\n"
                f"{tb}\n"
            )
            module.emit = lambda *a, **k: None

    # ---------------------------
    # REGISTRATION (MODULES ONLY)
    # ---------------------------
    def register(self, name, module):
        if not inspect.ismodule(module):
            return

        status = {
            "registered": True,
            "bind_called": False,
            "emit_safe": True,
            "self_check": None,
        }

        try:
            self._guard_emit(module, name)

            if hasattr(module, "bind_registry"):
                module.bind_registry(self)
                status["bind_called"] = True

            self.modules[name] = module
            self.module_status[name] = status

        except Exception as e:
            self._report_failure(name, e, "Registration Error")

    # ---------------------------
    # CONNECTION CHECKS (PASSIVE)
    # ---------------------------
    def check_connections(self):
        for name, module in self.modules.items():
            status = self.module_status.get(name, {})

            emit_attr = getattr(module, "emit", None)
            if emit_attr is not None and not callable(emit_attr):
                status["emit_safe"] = False
                self._report_failure(name, "emit not callable", "Emit Error")

            if hasattr(module, "self_check"):
                try:
                    module.self_check()
                    status["self_check"] = True
                except Exception as e:
                    status["self_check"] = False
                    self._report_failure(name, e, "SelfCheck Failed")

            self.module_status[name] = status

    # ---------------------------
    # FAILURE REPORTING
    # ---------------------------
    def _report_failure(self, name, exc, category):
        stack = "".join(traceback.format_stack(limit=8))
        self.failures.append(
            (name, f"{exc}\n{stack}", category)
        )

    # ---------------------------
    # CYCLE LOOP (OBSERVE ONLY)
    # ---------------------------
    def _cycle_loop(self):
        while not self._stop_flag.is_set():
            try:
                self.check_connections()

                if self.failures:
                    for name, exc, cat in self.failures:
                        sys.stderr.write(
                            f"[SECURITY WARNING] {name} ({cat})\n{exc}\n"
                        )
                    self.failures.clear()

            except Exception:
                traceback.print_exc()

            time.sleep(self.CYCLE_INTERVAL)

    # ---------------------------
    # CONTROL
    # ---------------------------
    def start(self):
        if not self._cycle_thread.is_alive():
            self._cycle_thread.start()

    def stop(self):
        self._stop_flag.set()

# ==========================================================
# INIT REGISTRY
# ==========================================================
REGISTRY = SecurityRegistry()

# ==========================================================
# AUTOLOAD SECURITY MODULES (FILES ONLY)
# ==========================================================
def _autoload():
    pkg = __name__
    for file in os.listdir(THIS_PATH):
        if not file.endswith(".py"):
            continue
        if file.startswith("_"):
            continue

        name = file[:-3]
        fqmn = f"{pkg}.{name}"

        try:
            mod = importlib.import_module(fqmn)
            REGISTRY.register(name, mod)
        except Exception as e:
            sys.stderr.write(
                f"[SECURITY WARNING] Failed to load {name}: {e}\n"
            )

_autoload()
REGISTRY.start()

# ==========================================================
# ATTACH TO QBIT (OBSERVATION ONLY)
# ==========================================================
if QbitDialer and hasattr(QbitDialer, "attach_security"):
    try:
        QbitDialer.attach_security(REGISTRY)
    except Exception:
        sys.stderr.write(
            "[SECURITY WARNING] Failed to attach to QbitDialer\n"
        )

sys.stdout.write(
    "[SECURITY] Security subsystem active (passive observer mode)\n"
)
