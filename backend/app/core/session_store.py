from __future__ import annotations

from dataclasses import dataclass, field
from time import time
from uuid import uuid4


@dataclass
class SessionSnapshot:
    authenticated: bool = False
    user: dict = field(default_factory=dict)
    roles: list[dict] = field(default_factory=list)
    menus: list[dict] = field(default_factory=list)
    buttons: list[dict] = field(default_factory=list)
    apis: list[dict] = field(default_factory=list)
    provider: str = ""
    access_token: str | None = None
    refresh_token: str | None = None
    expires_at_epoch: int | None = None

    def to_public_dict(self) -> dict:
        return {
            "user": self.user,
            "roles": self.roles,
            "menus": self.menus,
            "buttons": self.buttons,
            "apis": self.apis,
            "provider": self.provider,
            "expires_at_epoch": self.expires_at_epoch,
        }


@dataclass
class StoredSession:
    session_id: str
    snapshot: SessionSnapshot
    created_at_epoch: int
    updated_at_epoch: int


class InMemorySessionStore:
    def __init__(self) -> None:
        self._sessions: dict[str, StoredSession] = {}

    def create(self, snapshot: SessionSnapshot) -> str:
        session_id = uuid4().hex
        now = int(time())
        self._sessions[session_id] = StoredSession(
            session_id=session_id,
            snapshot=snapshot,
            created_at_epoch=now,
            updated_at_epoch=now,
        )
        return session_id

    def get(self, session_id: str | None) -> SessionSnapshot | None:
        if not session_id:
            return None
        stored = self._sessions.get(session_id)
        if stored is None:
            return None
        if stored.snapshot.expires_at_epoch and stored.snapshot.expires_at_epoch < int(time()):
            self.delete(session_id)
            return None
        return stored.snapshot

    def update(self, session_id: str, snapshot: SessionSnapshot) -> None:
        stored = self._sessions.get(session_id)
        if stored is None:
            self.create(snapshot)
            return
        stored.snapshot = snapshot
        stored.updated_at_epoch = int(time())

    def delete(self, session_id: str | None) -> None:
        if session_id:
            self._sessions.pop(session_id, None)

    def clear(self) -> None:
        self._sessions.clear()


session_store = InMemorySessionStore()
