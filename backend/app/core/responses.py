from __future__ import annotations

from typing import Any
from uuid import uuid4


def api_response(data: Any = None, code: str = "OK", message: str = "success") -> dict[str, Any]:
    return {
        "code": code,
        "message": message,
        "data": data,
        "request_id": str(uuid4()),
    }
