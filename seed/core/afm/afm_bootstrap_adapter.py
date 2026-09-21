# ==========================================================
# FILE: afm_bootstrap_adapter.py
# PATH: SEED_ROOT/seed/core/afm/afm_bootstrap_adapter.py
# SYSTEM: SEED AI OS
# COMPONENT: AFM Bootstrap Adapter
# VERSION: 1.0.0
# UPDATED: 2026-09-20
# PHASE: AFM bootstrap recovery -> SEED core node
# AUTHORITY: SEED runtime contracts
# PURPOSE: Recover the old AFM bootstrap as discovery/provenance.
# DOES-NOT-OWN: runtime startup, autorun, pip installation, queue,
#               QbitDialer, execution, credentials, or recovery authority.
# ==========================================================
from __future__ import annotations

import ast
import json
from datetime import datetime, timezone
from pathlib import Path

class AFMBootstrapAdapter:
    SOURCE = Path("C:/AFM/afm_bootstrap.py")
    SEED_ROOT = Path("C:/SEED_ROOT")

    def snapshot(self) -> dict:
        exists = self.SOURCE.exists()
        syntax_ok = False
        error = None
        if exists:
            try:
                ast.parse(self.SOURCE.read_text(encoding="utf-8"))
                syntax_ok = True
            except Exception as exc:
                error = str(exc)

        return {
            "component": "AFM Bootstrap",
            "source": str(self.SOURCE),
            "exists": exists,
            "syntax_ok": syntax_ok,
            "syntax_error": error,
            "version": "2.0.0",
            "mode": "discovery-only",
            "authority": "adapter-only",
            "command_authority": "QbitDialer",
            "legacy_autorun_executed": False,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def write_snapshot(self) -> Path:
        destination = self.SEED_ROOT / "seed" / "core" / "afm" / "afm_bootstrap_snapshot.json"
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(json.dumps(self.snapshot(), indent=2), encoding="utf-8")
        return destination
if __name__ == "__main__":
    print(json.dumps(AFMBootstrapAdapter().snapshot(), indent=2))
