# ==========================================================
# FILE: delegated_permission_voice.py
# PATH: SEED_ROOT/seed/security/delegated_permission_voice.py
# VERSION: 1.0 (VOICE ESCALATION + HUD/Qbit INTEGRATION)
# UPDATED: 2026-01-03
# ==========================================================

import time
import threading
from typing import Optional, Callable

from seed.core.tracked_data import TrackedData
from seed.security.delegated_permission_escalation import DelegatedPermissionManager
from seed.security.delegated_permission_audit import EscalationAuditManager

# ==========================================================
# Voice Escalation Manager (L4)
# ==========================================================
class VoiceEscalationManager:

    _lock = threading.Lock()

    @classmethod
    def request_voice_escalation(
        cls,
        track_id: str,
        action: str,
        requested_by: str,
        ttl: int = 60,
        callback: Optional[Callable] = None,
    ) -> str:
        # Create escalation in DelegatedPermissionManager
        esc_id = DelegatedPermissionManager.request(
            track_id=track_id,
            action=action,
            requested_level=5,
            granted_by=requested_by,
            ttl=ttl,
        )

        # Log in audit
        EscalationAuditManager.log_escalation(esc_id)

        # Emit HUD/Qbit suggestion
        TrackedData.emit_event(
            event="VOICE_ESCALATION_REQUEST",
            channel="SECURITY",
            payload={
                "escalation_id": esc_id,
                "track_id": track_id,
                "action": action,
                "requested_by": requested_by,
                "ttl": ttl,
            },
        )

        if callable(callback):
            callback(escalation_id=esc_id)

        return esc_id

    @classmethod
    def approve(cls, escalation_id: str, approved_by: str) -> bool:
        record = EscalationAuditManager.get_record(escalation_id)
        if not record:
            return False

        DelegatedPermissionManager.grant(escalation_id)
        record["approved_by"] = approved_by
        record["approved_at"] = time.time()
        record["revoked"] = False

        TrackedData.emit_event(
            event="VOICE_ESCALATION_APPROVED",
            channel="SECURITY",
            payload={
                "escalation_id": escalation_id,
                "approved_by": approved_by,
                "timestamp": time.time(),
            },
        )

        return True

    @classmethod
    def deny(cls, escalation_id: str, denied_by: str) -> bool:

        record = EscalationAuditManager.get_record(escalation_id)
        if not record:
            return False

        DelegatedPermissionManager.revoke(escalation_id)
        record["denied_by"] = denied_by
        record["denied_at"] = time.time()
        record["revoked"] = True

        TrackedData.emit_event(
            event="VOICE_ESCALATION_DENIED",
            channel="SECURITY",
            payload={
                "escalation_id": escalation_id,
                "denied_by": denied_by,
                "timestamp": time.time(),
            },
        )

        return True

    @classmethod
    def cleanup_expired(cls):
        active = DelegatedPermissionManager.active()
        now = time.time()

        for esc_id, record in list(active.items()):
            expires_at = record.get("expires_at", now)
            if expires_at <= now:
                cls.deny(esc_id, denied_by="SYSTEM_AUTO")
