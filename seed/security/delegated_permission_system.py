# ==========================================================
# FILE: delegated_permission_system.py
# PATH: SEED_ROOT/seed/security/delegated_permission_system.py
# VERSION: 1.0 (FULL INTEGRATED L4)
# UPDATED: 2026-01-03
# ==========================================================

import time
import threading
from typing import Optional, Callable, Dict, Any, List

from seed.core.tracked_data import TrackedData
from seed.core.track_id_manager import TrackIDManager

# ==========================================================
# Delegated Permission System (Unified)
# ==========================================================
class DelegatedPermissionSystem:
    _lock = threading.Lock()
    _escalations: Dict[str, Dict[str, Any]] = {}
    _audit: Dict[str, Dict[str, Any]] = {}

    # --------------------------------------------------
    # 1️⃣ REQUEST ESCALATION
    # --------------------------------------------------
    @classmethod
    def request_escalation(
        cls,
        track_id: str,
        action: str,
        requested_by: str,
        ttl: int = 60,
        qbit_callback: Optional[Callable] = None,
    ) -> str:
        esc_id = f"ESC-{track_id}-{int(time.time()*1000)}"
        expires_at = time.time() + ttl

        with cls._lock:
            cls._escalations[esc_id] = {
                "track_id": track_id,
                "action": action,
                "requested_by": requested_by,
                "created_at": time.time(),
                "expires_at": expires_at,
                "approved": False,
                "revoked": False,
                "approved_by": None,
                "denied_by": None,
            }
            cls._audit[esc_id] = dict(cls._escalations[esc_id])

        # Emit Qbit/HUD suggestion
        TrackedData.emit_event(
            event="ESCALATION_REQUESTED",
            channel="SECURITY",
            payload=cls._escalations[esc_id],
            qbit_callback=qbit_callback,
        )

        return esc_id

    # --------------------------------------------------
    # 2️⃣ APPROVE ESCALATION
    # --------------------------------------------------
    @classmethod
    def approve(cls, esc_id: str, approved_by: str, qbit_callback: Optional[Callable] = None) -> bool:
        with cls._lock:
            esc = cls._escalations.get(esc_id)
            if not esc or esc["revoked"]:
                return False
            esc["approved"] = True
            esc["approved_by"] = approved_by
            esc["revoked"] = False
            esc["approved_at"] = time.time()

            # Audit update
            cls._audit[esc_id] = dict(esc)

        TrackedData.emit_event(
            event="ESCALATION_APPROVED",
            channel="SECURITY",
            payload=esc,
            qbit_callback=qbit_callback,
        )

        return True

    # --------------------------------------------------
    # 3️⃣ DENY ESCALATION
    # --------------------------------------------------
    @classmethod
    def deny(cls, esc_id: str, denied_by: str, qbit_callback: Optional[Callable] = None) -> bool:
        with cls._lock:
            esc = cls._escalations.get(esc_id)
            if not esc or esc["revoked"]:
                return False
            esc["revoked"] = True
            esc["denied_by"] = denied_by
            esc["denied_at"] = time.time()

            # Audit update
            cls._audit[esc_id] = dict(esc)

        TrackedData.emit_event(
            event="ESCALATION_DENIED",
            channel="SECURITY",
            payload=esc,
            qbit_callback=qbit_callback,
        )

        return True

    # --------------------------------------------------
    # 4️⃣ CHECK STATUS
    # --------------------------------------------------
    @classmethod
    def status(cls, esc_id: str) -> Optional[Dict[str, Any]]:
        with cls._lock:
            return dict(cls._escalations.get(esc_id, {}))

    # --------------------------------------------------
    # 5️⃣ CLEANUP / AUTO-REVOKE
    # --------------------------------------------------
    @classmethod
    def cleanup_expired(cls):
        now = time.time()
        with cls._lock:
            for esc_id, esc in list(cls._escalations.items()):
                if esc["expires_at"] <= now and not esc["revoked"]:
                    esc["revoked"] = True
                    esc["denied_by"] = "SYSTEM_AUTO"
                    esc["denied_at"] = now
                    cls._audit[esc_id] = dict(esc)
                    TrackedData.emit_event(
                        event="ESCALATION_AUTO_REVOKED",
                        channel="SECURITY",
                        payload=esc,
                        qbit_callback=None,
                    )

    # --------------------------------------------------
    # 6️⃣ LIST / QUERY ESCALATIONS
    # --------------------------------------------------
    @classmethod
    def active(cls) -> List[Dict[str, Any]]:
        with cls._lock:
            return [dict(e) for e in cls._escalations.values() if not e["revoked"]]

    @classmethod
    def all_audit(cls) -> List[Dict[str, Any]]:
        with cls._lock:
            return [dict(e) for e in cls._audit.values()]

    # --------------------------------------------------
    # 7️⃣ TRACKID-INTEGRATION (OPTIONAL CALLBACK)
    # --------------------------------------------------
    @classmethod
    def trackid_callback(cls, esc_id: str):
        esc = cls.status(esc_id)
        if not esc:
            return
        TrackIDManager.generate_sub_id(
            channel="SEC",
            parent_id=esc["track_id"],
            skill="ESCALATION",
            metadata={"escalation_id": esc_id, "approved": esc["approved"]},
        )
