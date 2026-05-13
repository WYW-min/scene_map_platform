from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from app.core.session_store import SessionSnapshot


@dataclass(frozen=True)
class AuthLoginOption:
    role_code: str
    role_name: str
    description: str


@dataclass(frozen=True)
class AuthLoginResult:
    redirect_url: str | None = None
    session: SessionSnapshot | None = None


@dataclass(frozen=True)
class AuthHealthStatus:
    provider: str
    status: str
    latency_ms: float
    detail: dict = field(default_factory=dict)


class AuthProvider(Protocol):
    provider_name: str

    def list_login_options(self) -> list[AuthLoginOption]:
        ...

    def begin_login(
        self,
        *,
        role_code: str | None,
        state: str,
        redirect_uri: str,
    ) -> AuthLoginResult:
        ...

    def complete_login(self, *, code: str, state: str | None, redirect_uri: str) -> SessionSnapshot:
        ...

    def refresh_session(self, snapshot: SessionSnapshot) -> SessionSnapshot:
        ...

    def logout(self, snapshot: SessionSnapshot | None) -> None:
        ...

    def health_check(self) -> AuthHealthStatus:
        ...
