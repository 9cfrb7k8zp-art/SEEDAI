# ==========================================================
# FILE: delegated_permission_audit.py
# PATH: SEED_ROOT/seed/security/delegated_permission_audit.py
# VERSION: 1.0 (ESCALATION AUDIT + REPLAY)
# UPDATED: 2026-01-03
# ==========================================================

import time
import threading
from typing import Dict, Any, Optional, List, Callable

from seed.core.track_id import TrackRegistry
from seed.core.tracked_data import TrackedData
from seed.security.delegated_permission_escalation import DelegatedPermissionManager

# ==========================================================
# Escalation Audit & Replay (L4)
# ==========================================================
class EscalationAuditManager:
    _lock = threading.Lock()

    # escalation_id -> audit record
    _audit_log: Dict[str, Dict[str, Any]] = {}

    # --------------------------------------------------
    # LOG ESCALATION
    # --------------------------------------------------
    @classmethod
    def log_escalation(cls, escalation_id: str) -> None:
        with cls._lock:
            active = DelegatedPermissionManager.active()
            record = active.get(escalation_id)
            if record:
                cls._audit_log[escalation_id] = dict(record)
                cls._audit_log[escalation_id]["logged_at"] = time.time()

                TrackedData.emit_event(
                    event="ESCALATION_LOGGED",
                    channel="SECURITY",
                    payload=cls._audit_log[escalation_id],
                )

    # --------------------------------------------------
    # GET AUDIT RECORD
    # --------------------------------------------------
    @classmethod
    def get_record(cls, escalation_id: str) -> Optional[Dict[str, Any]]:
        with cls._lock:
            return cls._audit_log.get(escalation_id)

    # --------------------------------------------------
    # LIST ALL ACTIVE / PAST ESCALATIONS
    # --------------------------------------------------
    @classmethod
    def all_records(cls, include_revoked: bool = True) -> List[Dict[str, Any]]:
        with cls._lock:
            records = list(cls._audit_log.values())
            if not include_revoked:
                records = [r for r in records if not r.get("revoked")]
            return records

    # --------------------------------------------------
    # REPLAY ESCALATION ACTION (SAFE)
    # --------------------------------------------------
    @classmethod
    def replay(cls, escalation_id: str, sandbox_fn: Optional[Callable] = None) -> bool:
        record = cls.get_record(escalation_id)
        if not record:
            return False

        track_id = record.get("track_id")
        action = record.get("action")

        # Retrieve TrackIDTag
        track_obj = TrackRegistry.get(track_id)
        if not track_obj:
            return False

        # Default safe replay
        def default_replay(track_obj, action):
            try:
                # call execute_action on TrackIDTag if exists
                track_obj.execute_action(action)
                TrackedData.emit_event(
                    event="ESCALATION_REPLAYED",
                    channel="SECURITY",
                    payload={
                        "track_id": track_id,
                        "action": action,
                        "sandbox": False,
                        "timestamp": time.time(),
                    },
                )
                return True
            except Exception:
                return False

        fn = sandbox_fn or default_replay
        result = fn(track_obj, action)
        return bool(result)

    # --------------------------------------------------
    # CLEANUP EXPIRED
    # --------------------------------------------------
    @classmethod
    def cleanup(cls) -> None:
        now = time.time()
        with cls._lock:
            expired_ids = [
                eid for eid, rec in cls._audit_log.items()
                if rec.get("expires_at", now + 1) < now
            ]
            for eid in expired_ids:
                cls._audit_log.pop(eid, None)


# ==========================================================
# END OF FILE
# ==========================================================
