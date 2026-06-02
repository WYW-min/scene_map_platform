from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ProjectActor:
    user_id: str
    display_name: str
    role_codes: tuple[str, ...] = ()
