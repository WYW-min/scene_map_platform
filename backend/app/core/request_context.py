from __future__ import annotations

from contextvars import ContextVar, Token
from uuid import uuid4


_request_id: ContextVar[str] = ContextVar("scene_map_request_id", default="")


def new_request_id() -> str:
    return str(uuid4())


def current_request_id() -> str:
    return _request_id.get()


def set_request_id(value: str | None = None) -> Token[str]:
    return _request_id.set((value or "").strip() or new_request_id())


def reset_request_id(token: Token[str]) -> None:
    _request_id.reset(token)
