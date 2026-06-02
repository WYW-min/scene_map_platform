from __future__ import annotations

from typing import Any

from app.core.request_context import current_request_id, new_request_id


def api_response(data: Any = None, code: str = "OK", message: str = "success") -> dict[str, Any]:
    return {
        "code": code,
        "message": message,
        "data": data,
        "request_id": current_request_id() or new_request_id(),
    }
