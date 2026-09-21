# ==========================================================
# FILE: afm_v3_bridge.py
# PATH: SEED_ROOT/seed/core/afm/afm_v3_bridge.py
# SYSTEM: SEED AI OS
# COMPONENT: AFM V3 Legacy Integration Bridge
# VERSION: 3.1.0
# PHASE: AFM archaeology -> SEED V3
# AUTHORITY: SEED runtime contracts
# PURPOSE: translate selected AFM/QOS concepts into current SEED boundaries
# DOES-NOT-OWN: runtime, EventBus, QbitDialer, QueueLoop, execution, model credentials
# ==========================================================
from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any
import json


@dataclass(frozen=True)
class AFMComponent:
    key: str
    source: str
    role: str
    target: str
    status: str
    authority: str = "adapter-only"


class AFMV3Bridge:
    """Read-only lineage map; adapters are promoted separately."""
    VERSION = "3.1.0"
    SOURCE_ROOT = Path("C:/AFM")
    SNAPSHOT_ROOT = Path("C:/SEED_ROOT/seed/legacy/afm_v3")

    COMPONENTS = (
        AFMComponent("identity_core", "core/identity_core.json",
                      "identity/provenance", "Identity", "blueprint"),
        AFMComponent("mother_manifest", "core/mother_manifest.json",
                      "governance/provenance", "Security + Identity", "blueprint"),
        AFMComponent("growth_cycle", "core/growth_cycle.json",
                      "growth lifecycle", "Cognition + Memory", "adapter"),
        AFMComponent("oracle_core", "modules/afm_core_oracle.py",
                      "oracle/model coordination", "Cognition", "adapter"),
        AFMComponent("oracle_qcore", "modules/afm_oracle_qcore.py",
                      "oracle/qbit bridge", "Qbit + Cognition", "adapter"),
        AFMComponent("oracle_qbridge", "modules/afm_oracle_qbridge.py",
                      "oracle external bridge", "Registry + Nodes", "adapter"),
        AFMComponent("core_nexus", "modules/afm_core_nexus.py",
                      "system integration", "Registry <-> Nodes", "adapter"),
        AFMComponent("oracle_sdk", "modules/oracle_sdk.py",
                      "SDK config discovery", "Registry + Tools", "adapter"),
        AFMComponent("ext_sdk", "modules/afm_ext_sdk.py",
                      "external SDK config typing", "Registry + Tools", "adapter"),
        AFMComponent("local_model_oracle", "modules/local_model_oracle.py",
                      "local model provider", "Cognition", "adapter"),
        AFMComponent("model_artifact", "model.pkl",
                      "serialized ML artifact", "Learning", "blueprint"),
        AFMComponent("afm_bootstrap", "afm_bootstrap.py",
                      "bootstrap/discovery", "Identity + Registry + Cognition", "adapter"),
        AFMComponent("qbit_map", "QOS/configs/qbit_map.json",
                      "Qbit state/config lineage", "Qbit + Track", "adapter"),
        AFMComponent("qcomm_config", "QOS/configs/QCOMM_CONFIG.json",
                      "communications/router lineage", "Registry + Nodes + Dialer", "adapter"),
        AFMComponent("resonance_dialer", "modules/resonance_dialer.py",
                      "legacy resonance input", "Qbit + Cognition", "blueprint"),
        AFMComponent("oracle_qbridge_updated", "modules/afm_oracle_qbridge_updated.py",
                      "legacy Oracle module graph", "Cognition + Registry", "blueprint"),
        AFMComponent("guardian_check", "QOS/../monitor/guardian_check.ps1",
                      "legacy health/recovery supervision", "Security + Recovery", "blueprint"),
        AFMComponent("afm_core_bridge", "core/meta_engine.py + core/network_connect.py",
                      "AFM core I/O, growth, identity, network lineage", "SEED Core", "adapter"),
    )
    @classmethod
    def inventory(cls) -> list[dict[str, Any]]:
        return [asdict(item) for item in cls.COMPONENTS]

    @classmethod
    def existing_sources(cls) -> list[dict[str, Any]]:
        rows = []
        for item in cls.COMPONENTS:
            path = cls.SOURCE_ROOT / item.source
            rows.append({
                **asdict(item),
                "exists": path.exists(),
                "size": path.stat().st_size if path.exists() else 0,
            })
        return rows

    @classmethod
    def growth_cycle(cls) -> tuple[str, ...]:
        return (
            "observe",
            "analyze",
            "propose",
            "validate",
            "checkpoint",
            "promote",
            "measure",
            "learn",
            "store",
        )
    @classmethod
    def to_qbit_metadata(cls, component: AFMComponent) -> dict[str, Any]:
        """Produce lineage metadata only; Qbit remains data/lineage, not command."""
        return {
            "source_system": "AFM",
            "source_component": component.key,
            "source_path": component.source,
            "target_layer": component.target,
            "promotion_status": component.status,
            "authority": component.authority,
            "lifecycle": list(cls.growth_cycle()),
        }

    @classmethod
    def export_manifest(cls, destination: Path) -> Path:
        destination.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": cls.VERSION,
            "source_root": str(cls.SOURCE_ROOT),
            "snapshot_root": str(cls.SNAPSHOT_ROOT),
            "growth_cycle": list(cls.growth_cycle()),
            "components": cls.existing_sources(),
            "rule": "legacy AFM code never becomes a second SEED authority",
        }
        destination.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return destination

    @classmethod
    def register_with_seed(cls, registry) -> int:
        """Expose recovered lineage to the existing registry as non-authoritative nodes."""
        if registry is None:
            return 0
        register = getattr(registry, "register_node", None)
        if not callable(register):
            return 0
        count = 0
        for item in cls.COMPONENTS:
            try:
                register(
                    name=f"AFM::{item.key}",
                    path=cls.SOURCE_ROOT / item.source,
                    parent=cls.SNAPSHOT_ROOT,
                    group="afm-v3",
                    role="legacy-lineage",
                    state=item.status.upper(),
                    capabilities=[item.target, "lineage", "provenance"],
                    metadata={
                        "source_system": "AFM",
                        "source_path": item.source,
                        "authority": "adapter-only",
                        "command_authority": "QbitDialer",
                    },
                )
                count += 1
            except Exception:
                continue
        return count


def get_afm_v3_bridge() -> AFMV3Bridge:
    return AFMV3Bridge()
