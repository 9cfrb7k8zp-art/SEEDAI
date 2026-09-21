# ==========================================================
# FILE: afm_core_bridge.py
# PATH: SEED_ROOT/seed/core/afm/afm_core_bridge.py
# SYSTEM: SEED AI OS
# COMPONENT: AFM Core Lineage Bridge
# VERSION: 1.0.0
# UPDATED: 2026-09-20
# PHASE: AFM core recovery -> SEED integration
# AUTHORITY: SEED runtime contracts
# PURPOSE: Translate the old AFM core layer into observable SEED data,
#          identity/growth/network lineage, and governed model I/O contracts.
# DOES-NOT-OWN: runtime startup, command execution, network writes,
#               package installation, model credentials, recovery authority.
# ==========================================================

from pathlib import Path
import ast
import json
from datetime import datetime, timezone
from typing import Any, Dict, Optional


class AFMCoreBridge:
    VERSION = "1.0.0"
    SOURCE_ROOT = Path("C:/AFM")
    CORE_ROOT = SOURCE_ROOT / "core"

    CORE_FILES = {
        "meta_engine": CORE_ROOT / "meta_engine.py",
        "network_connect": CORE_ROOT / "network_connect.py",
        "growth_cycle": CORE_ROOT / "growth_cycle.json",
        "mother_manifest": CORE_ROOT / "mother_manifest.json",
        "seed_state": CORE_ROOT / "seed_state.json",
        "afmbrain_memory": CORE_ROOT / "afmbrain_memory.json",
    }

    def _read_json(self, path: Path) -> Dict[str, Any]:
        if not path.exists():
            return {}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {"value": data}
        except Exception:
            return {}

    def _syntax_ok(self, path: Path) -> bool:
        if not path.exists():
            return False
        try:
            ast.parse(path.read_text(encoding="utf-8"))
            return True
        except Exception:
            return False

    def inventory(self) -> Dict[str, Dict[str, Any]]:
        return {
            name: {
                "source": str(path),
                "exists": path.exists(),
                "syntax_ok": self._syntax_ok(path) if path.suffix == ".py" else None,
                "size": path.stat().st_size if path.exists() else 0,
            }
            for name, path in self.CORE_FILES.items()
        }

    def snapshot(self) -> Dict[str, Any]:
        growth = self._read_json(self.CORE_FILES["growth_cycle"])
        mother = self._read_json(self.CORE_FILES["mother_manifest"])
        state = self._read_json(self.CORE_FILES["seed_state"])
        memory = self._read_json(self.CORE_FILES["afmbrain_memory"])
        return {
            "component": "AFM_CORE",
            "version": self.VERSION,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "inventory": self.inventory(),
            "growth_cycle": growth,
            "mother_manifest": self._safe_manifest(mother),
            "seed_state": state,
            "memory_records": len(memory) if isinstance(memory, list) else 0,
            "io_contract": {
                "input": "source observations, model/data payloads, runtime signals",
                "processing": "observe -> analyze -> propose -> validate",
                "output": "SEED-readable lineage/result/telemetry",
                "command_authority": "QbitDialer",
            },
            "authority": "adapter-only",
            "legacy_execution": False,
        }

    def _safe_manifest(self, manifest: Dict[str, Any]) -> Dict[str, Any]:
        result = dict(manifest)
        wallet = result.get("wallet_binding")
        if isinstance(wallet, dict):
            result["wallet_binding"] = {
                "crypto_enabled": wallet.get("crypto_enabled"),
                "binding_present": True,
                "value_redacted": True,
            }
        return result

    def model_io_contract(self, *, source: str = "AFM") -> Dict[str, Any]:
        return {
            "source": source,
            "input_boundary": "SEED input/Qbit payload",
            "model_boundary": "AIModelOracle",
            "output_boundary": "CognitiveResult/ThoughtFeedback",
            "replication": "model-independent adapter contract",
            "authority": "SEED runtime",
            "execution_required": False,
        }
    def growth_context(self) -> Dict[str, Any]:
        cycle = self._read_json(self.CORE_FILES["growth_cycle"])
        return {
            "cycle_id": cycle.get("cycle_id"),
            "stage": cycle.get("stage"),
            "focus": cycle.get("current_focus"),
            "modules_to_build": cycle.get("modules_to_build", []),
            "networks_to_connect": cycle.get("networks_to_connect", []),
            "learning_goals": cycle.get("learning_goals", []),
            "seed_cycle": [
                "observe",
                "analyze",
                "propose",
                "validate",
                "checkpoint",
                "promote",
                "measure",
                "learn",
                "store",
            ],
        }

    def register_with_seed(self, registry: Optional[Any] = None) -> int:
        if registry is None:
            return 0
        count = 0
        for name, data in self.inventory().items():
            try:
                fn = getattr(registry, "register_node", None)
                if callable(fn):
                    fn(
                        f"afm.core.{name}",
                        {
                            "type": "afm-core-lineage",
                            "source": data["source"],
                            "authority": "adapter-only",
                            "command_authority": "QbitDialer",
                            "exists": data["exists"],
                        },
                    )
                    count += 1
            except Exception:
                continue
        return count


def get_afm_core_bridge() -> AFMCoreBridge:
    return AFMCoreBridge()
