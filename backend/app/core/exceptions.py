from __future__ import annotations

from typing import Any


class SceneMapError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        *,
        data: Any = None,
        status_code: int = 400,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.data = data
        self.status_code = status_code
