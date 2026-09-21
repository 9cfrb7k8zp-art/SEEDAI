# ==========================================================
# FILE: qos_heritage_adapter.py
# PATH: SEED_ROOT/seed/core/qos/qos_heritage_adapter.py
# SYSTEM: SEED AI OS
# COMPONENT: QOS Heritage / Health Adapter
# VERSION: 1.0.0
# PHASE: AFM/QOS archaeology -> SEED V1
# AUTHORITY: Observer / adapter only
# PURPOSE: Recover useful QOS health, Qbit, QCOMM, and boot metadata
#           without launching the legacy QOS runtime.
# DOES-NOT-OWN: runtime, EventBus, Qbit, QueueLoop, Dialer, execution,
#                recovery authority, credentials, cloud deployment.
# ==========================================================
from __future__ import annotations

import json
import platform
from pathlib import Path
from typing import Any, Dict, Optional


class QOSHeritageAdapter:
    """Translate recoverable QOS state into current SEED telemetry."""

    VERSION = "1.0.0"
    DEFAULT_ROOT = Path("C:/AFM/QOS")

    def __init__(self, qos_root: Optional[str | Path] = None,
                 event_bus=None, dialer=None):
        self.qos_root = Path(qos_root or self.DEFAULT_ROOT)
        self.event_bus = event_bus
        self.dialer = dialer
        self.last_snapshot: Dict[str, Any] = {}

    @staticmethod
    def _read_json(path: Path) -> Dict[str, Any]:
        if not path.exists():
            return {}
        try:
            text = path.read_text(encoding="utf-8-sig")
            decoder = json.JSONDecoder()
            value, _ = decoder.raw_decode(text.lstrip())
            return value if isinstance(value, dict) else {}
        except Exception:
            return {}

    def _paths(self) -> Dict[str, Path]:
        return {
            "qos_config": self.qos_root / "QOS.config",
            "qbit_map": self.qos_root / "configs" / "qbit_map.json",
            "qcomm_config": self.qos_root / "configs" / "QCOMM_CONFIG.json",
            "script_registry": self.qos_root / "configs" / "script_registry.json",
            "qbit_init": self.qos_root / "QBit_Module" / "init.qbit",
            "qos_boot": self.qos_root / "init_qos.bat",
            "resonance_dialer_expected": self.qos_root / "QBit_Module" / "resonance_dialer.py",
            "resonance_dialer_actual": self.qos_root.parent / "modules" / "resonance_dialer.py",
            "guardian_check": self.qos_root.parent / "monitor" / "guardian_check.ps1",
        }

    def inventory(self) -> Dict[str, Any]:
        paths = self._paths()
        return {
            key: {"path": str(path), "exists": path.exists()}
            for key, path in paths.items()
        }

    def seed_qbit_context(self) -> Dict[str, Any]:
        """Normalize old QBit/QCOMM config as data for the current SEED spine."""
        paths = self._paths()
        qbit = self._read_json(paths["qbit_map"])
        qcomm = self._read_json(paths["qcomm_config"])
        return {
            "source": "AFM/QOS",
            "qbit": qbit,
            "qcomm": qcomm,
            "connected_modules": list(qbit.get("CONNECTED_MODULES", [])) if isinstance(qbit, dict) else [],
            "heartbeat_interval": qcomm.get("heartbeat_interval") if isinstance(qcomm, dict) else None,
            "router_enabled": bool(qcomm.get("router_enabled")) if isinstance(qcomm, dict) else False,
            "authority": "observer-adapter-only",
            "command_authority": "QbitDialer",
        }

    def snapshot(self) -> Dict[str, Any]:
        paths = self._paths()
        qbit = self._read_json(paths["qbit_map"])
        qcomm = self._read_json(paths["qcomm_config"])
        registry = self._read_json(paths["script_registry"])
        qos_config = {}
        if paths["qos_config"].exists():
            try:
                for line in paths["qos_config"].read_text(encoding="utf-8").splitlines():
                    if "=" in line and not line.strip().startswith("#"):
                        key, value = line.split("=", 1)
                        qos_config[key.strip()] = value.strip()
            except Exception:
                qos_config = {}

        result = {
            "adapter": "QOSHeritageAdapter",
            "version": self.VERSION,
            "host": platform.node(),
            "source_root": str(self.qos_root),
            "inventory": self.inventory(),
            "qos_config": qos_config,
            "qbit_map": qbit,
            "qcomm_config": qcomm,
            "script_registry": registry,
            "authority": "observer-adapter-only",
            "command_authority": "QbitDialer",
            "legacy_loader": "not_executed",
        }
        self.last_snapshot = result
        return result

    def publish(self, snapshot: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        data = snapshot or self.snapshot()
        bus = self.event_bus
        if bus is not None:
            try:
                bus.emit("QOS_HERITAGE_STATUS", data)
            except Exception:
                try:
                    bus.publish("QOS_HERITAGE_STATUS", payload=data,
                                source="QOSHeritageAdapter")
                except Exception:
                    pass
        return {"status": "observed", "source": str(self.qos_root),
                "snapshot": data}

    def bind(self, *, event_bus=None, dialer=None) -> bool:
        if event_bus is not None:
            self.event_bus = event_bus
        if dialer is not None:
            self.dialer = dialer
        return True


__all__ = ["QOSHeritageAdapter"]
