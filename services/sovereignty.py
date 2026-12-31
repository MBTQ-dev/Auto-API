"""In-process consent and authorization enforcement for Auto-API."""

from datetime import datetime
from typing import Dict, List, Optional
import uuid


class SovereigntyService:
    def __init__(self):
        self.grants: Dict[str, Dict] = {}
        self.audit_events: List[Dict] = []

    async def grant(
        self,
        username: str,
        partner_id: str,
        scopes: List[str],
        purpose: str,
        expires_at: Optional[datetime] = None,
    ) -> Dict:
        if expires_at is not None and expires_at <= datetime.utcnow():
            raise ValueError("expires_at must be in the future")

        normalized_scopes = sorted(set(scope.strip() for scope in scopes if scope.strip()))
        if not normalized_scopes:
            raise ValueError("at least one scope is required")

        grant_id = str(uuid.uuid4())
        grant = {
            "grant_id": grant_id,
            "username": username,
            "partner_id": partner_id,
            "scopes": normalized_scopes,
            "purpose": purpose,
            "granted_at": datetime.utcnow().isoformat(),
            "expires_at": expires_at.isoformat() if expires_at else None,
            "revoked_at": None,
        }
        self.grants[grant_id] = grant
        await self.audit(
            username=username,
            action="consent.granted",
            partner_id=partner_id,
            scopes=normalized_scopes,
            purpose=purpose,
        )
        return grant

    async def revoke(self, username: str, partner_id: str) -> List[Dict]:
        revoked = []
        for grant in self.grants.values():
            if (
                grant["username"] == username
                and grant["partner_id"] == partner_id
                and grant["revoked_at"] is None
            ):
                grant["revoked_at"] = datetime.utcnow().isoformat()
                revoked.append(grant.copy())

        await self.audit(
            username=username,
            action="consent.revoked",
            partner_id=partner_id,
            scopes=[],
            purpose="Partner access revoked by user",
        )
        return revoked

    async def authorize(
        self,
        username: str,
        partner_id: str,
        scope: str,
        purpose: str,
    ) -> bool:
        now = datetime.utcnow()
        for grant in self.grants.values():
            if grant["username"] != username or grant["partner_id"] != partner_id:
                continue
            if grant["revoked_at"] is not None:
                continue
            if grant["expires_at"] and datetime.fromisoformat(grant["expires_at"]) <= now:
                continue
            if scope in grant["scopes"] and grant["purpose"] == purpose:
                await self.audit(
                    username=username,
                    action="consent.authorized",
                    partner_id=partner_id,
                    scopes=[scope],
                    purpose=purpose,
                )
                return True

        await self.audit(
            username=username,
            action="consent.denied",
            partner_id=partner_id,
            scopes=[scope],
            purpose=purpose,
        )
        return False

    async def list_grants(self, username: str) -> List[Dict]:
        return [
            grant.copy()
            for grant in self.grants.values()
            if grant["username"] == username
        ]

    async def audit(
        self,
        username: str,
        action: str,
        partner_id: str,
        scopes: List[str],
        purpose: str,
    ) -> Dict:
        event = {
            "event_id": str(uuid.uuid4()),
            "timestamp": datetime.utcnow().isoformat(),
            "username": username,
            "action": action,
            "partner_id": partner_id,
            "scopes": scopes,
            "purpose": purpose,
        }
        self.audit_events.append(event)
        return event

    async def list_audit(self, username: str, limit: int = 100) -> List[Dict]:
        events = [
            event for event in self.audit_events
            if event["username"] == username
        ]
        events.sort(key=lambda event: event["timestamp"], reverse=True)
        return events[:limit]
