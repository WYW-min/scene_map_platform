from __future__ import annotations

from app.adapters.auth.implements.mock import MockAuthProvider


class DevAuthProvider(MockAuthProvider):
    """Backward-compatible alias for the local mock auth provider."""
