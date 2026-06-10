from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.adapters.base import AdapterProvider
from app.adapters.auth.normalizer import build_session_snapshot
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


class AuthProvider(AdapterProvider, ABC):
    adapter_type = "auth"

    def build_session(
        self,
        *,
        token_data: Mapping[str, Any],
        user: Any,
        roles: Any,
        menus: Any,
        buttons: Any,
        apis: Any,
    ) -> SessionSnapshot:
        return build_session_snapshot(
            provider=self.provider_name,
            token_data=token_data,
            user=user,
            roles=roles,
            menus=menus,
            buttons=buttons,
            apis=apis,
        )

    @abstractmethod
    def list_login_options(self) -> list[AuthLoginOption]:
        ...

    @abstractmethod
    def begin_login(
        self,
        *,
        role_code: str | None,
        state: str,
        redirect_uri: str,
    ) -> AuthLoginResult:
        ...

    @abstractmethod
    def complete_login(self, *, code: str, state: str | None, redirect_uri: str) -> SessionSnapshot:
        ...

    @abstractmethod
    def refresh_session(self, snapshot: SessionSnapshot) -> SessionSnapshot:
        ...

    @abstractmethod
    def logout(self, snapshot: SessionSnapshot | None) -> None:
        ...

    @abstractmethod
    def list_application_users(self, snapshot: SessionSnapshot) -> list[dict]:
        ...
