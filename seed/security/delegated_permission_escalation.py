# ==========================================================
# FILE: delegated_permission_escalation.py
# PATH: SEED_ROOT/seed/security/delegated_permission_escalation.py
# VERSION: 1.0 (TEMP AUTHORITY | TRACK-BOUND | EXPIRING)
# UPDATED: 2026-01-03
# ==========================================================

import time
import threading
from typing import Dict, Any, Optional

from seed.core.track_id import TrackRegistry
from seed.core.tracked_data import TrackedData

# ==========================================================
# Delegated Permission Escalation (L4)
# ==========================================================
class DelegatedPermissionManager:
    _lock = threading.Lock()

    # escalation_id -> record
    _active_escalations: Dict[str, Dict[str, Any]] = {}

    DEFAULT_TTL = 120  # seconds (2 minutes)

    # --------------------------------------------------
    # REQUEST ESCALATION
    # --------------------------------------------------
    @classmethod
    def request(
        cls,
        *,
        track_id: str,
        action: str,
        requested_level: int,
        granted_by: str,
        ttl: Optional[int] = None,
        reason: Optional[str] = None,
    ) -> str:
        ttl = ttl or cls.DEFAULT_TTL
        now = time.time()

        escalation_id = f"ESC-{track_id[-6:]}-{int(now)}"

        record = {
            "escalation_id": escalation_id,
            "track_id": track_id,
            "action": action,
            "requested_level": requested_level,
            "granted_by": granted_by,
            "reason": reason or "unspecified",
            "issued_at": now,
            "expires_at": now + ttl,
            "revoked": False,
        }

        with cls._lock:
            cls._active_escalations[escalation_id] = record

        # 🔔 Emit event
        TrackedData.emit_event(
            event="PERMISSION_ESCALATION_GRANTED",
            channel="SECURITY",
            payload=record,
        )

        return escalation_id

    # --------------------------------------------------
    # CHECK PERMISSION (CALLED BY HUD / ACTION GATE)
    # --------------------------------------------------
    @classmethod
    def is_allowed(
        cls,
        *,
        track_id: str,
        action: str,
        required_level: int,
        current_level: int,
    ) -> bool:
        if current_level >= required_level:
            return True

        now = time.time()

        with cls._lock:
            for record in cls._active_escalations.values():
                if (
                    not record["revoked"]
                    and record["track_id"] == track_id
                    and record["action"] == action
                    and record["requested_level"] >= required_level
                    and record["expires_at"] > now
                ):
                    return True

        return False

    # --------------------------------------------------
    # REVOKE ESCALATION
    # --------------------------------------------------
    @classmethod
    def revoke(cls, escalation_id: str, *, reason: Optional[str] = None) -> bool:
        with cls._lock:
            record = cls._active_escalations.get(escalation_id)
            if not record:
                return False

            record["revoked"] = True
            record["revoked_reason"] = reason or "manual revoke"
            record["revoked_at"] = time.time()

        TrackedData.emit_event(
            event="PERMISSION_ESCALATION_REVOKED",
            channel="SECURITY",
            payload=record,
        )

        return True

    # --------------------------------------------------
    # CLEANUP (AUTO-EXPIRE)
    # --------------------------------------------------
    @classmethod
    def cleanup(cls) -> None:
        now = time.time()
        expired = []

        with cls._lock:
            for k, v in cls._active_escalations.items():
                if v["expires_at"] <= now:
                    expired.append(k)

            for k in expired:
                cls._active_escalations.pop(k, None)

    # --------------------------------------------------
    # INTROSPECTION (HUD / ADMIN)
    # --------------------------------------------------
    @classmethod
    def active(cls) -> Dict[str, Dict[str, Any]]:
        with cls._lock:
            return dict(cls._active_escalations)


# ==========================================================
# END OF FILE
# ==========================================================
