from __future__ import annotations

from pathlib import Path

from manager.common.constants import RuntimeKind
from manager.run.executors import ExecutionAdapter
from manager.run.runtime.process import ManagedProcess, ProcessStatus, ProcessSupervisor
from manager.run.targets import RunTargetSpec


class ProcessExecutionAdapter(ExecutionAdapter):
    kind = RuntimeKind.PROCESS

    def __init__(self, *, runtime_dir: Path, log_dir: Path, run_id: str) -> None:
        self.runtime_dir = runtime_dir
        self.log_dir = log_dir
        self.run_id = run_id

    def start(self, spec: RunTargetSpec) -> ProcessStatus:
        if spec.port is None:
            raise RuntimeError(f"{spec.service} process target missing port")
        return self._supervisor().start(
            ManagedProcess(
                name=spec.service,
                command=spec.command,
                cwd=spec.cwd,
                port=spec.port,
                env=spec.env,
            )
        )

    def stop(self, spec: RunTargetSpec) -> ProcessStatus:
        if spec.port is None:
            raise RuntimeError(f"{spec.service} process target missing port")
        return self._supervisor().stop(spec.service, spec.port)

    def status(self, spec: RunTargetSpec) -> ProcessStatus:
        if spec.port is None:
            raise RuntimeError(f"{spec.service} process target missing port")
        return self._supervisor().status(spec.service, spec.port)

    def _supervisor(self) -> ProcessSupervisor:
        return ProcessSupervisor(
            runtime_dir=self.runtime_dir,
            log_dir=self.log_dir,
            run_id=self.run_id,
        )
