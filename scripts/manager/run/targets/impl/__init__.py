from __future__ import annotations

from manager.run.targets.impl.backend import BackendComposeTarget, BackendProcessTarget
from manager.run.targets.impl.frontend import FrontendComposeTarget, FrontendProcessTarget
from manager.run.targets.impl.gateway import GatewayComposeTarget

__all__ = [
    "BackendComposeTarget",
    "BackendProcessTarget",
    "FrontendComposeTarget",
    "FrontendProcessTarget",
    "GatewayComposeTarget",
]
