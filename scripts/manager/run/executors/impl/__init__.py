from __future__ import annotations

from manager.run.executors.impl.compose import DockerComposeExecutionAdapter
from manager.run.executors.impl.process import ProcessExecutionAdapter

__all__ = ["DockerComposeExecutionAdapter", "ProcessExecutionAdapter"]
