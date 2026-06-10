from __future__ import annotations

from abc import ABC


class AdapterProvider(ABC):
    adapter_type: str
    provider_name: str
