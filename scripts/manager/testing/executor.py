from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

from manager.logs.test import TestRunLogger
from manager.testing.progress import ProgressReporter

ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class TestCommandResult:
    exit_code: int
    output: str


class TestStepExecutor:
    def run(
        self,
        cmd: list[str],
        cwd: Path,
        env: dict[str, str] | None,
        *,
        run_log: TestRunLogger,
        progress: ProgressReporter | None,
        category_name: str,
    ) -> TestCommandResult:
        command_env = os.environ.copy() if env is None else dict(env)
        command_env.pop("NO_COLOR", None)
        command_env.pop("FORCE_COLOR", None)
        command_label = self._command_label(cmd)
        if progress is not None:
            progress.begin_command(command_label)
        run_log.append(f"\n$ {' '.join(cmd)}\n[工作目录] {self._display_path(cwd)}\n")
        process = subprocess.Popen(
            cmd,
            cwd=cwd,
            env=command_env,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            bufsize=1,
        )
        output_parts: list[str] = []
        if process.stdout is not None:
            for line in process.stdout:
                run_log.append(line)
                if progress is not None:
                    progress.update_from_output(line, category_name)
                output_parts.append(line)
        returncode = process.wait()
        if progress is not None:
            progress.finish_command(command_label, category_name, returncode)
        return TestCommandResult(exit_code=returncode, output="".join(output_parts))

    @staticmethod
    def _command_label(cmd: list[str]) -> str:
        command_text = " ".join(cmd)
        if "playwright" in command_text:
            return "Playwright"
        if "ruff" in cmd:
            return "ruff"
        if "pytest" in cmd:
            return "pytest"
        if cmd[:3] == ["npm", "run", "typecheck"]:
            return "typecheck"
        if cmd[:3] == ["npm", "run", "test"]:
            return "vitest"
        if "external_connectivity.py" in command_text:
            return "connectivity"
        return cmd[0] if cmd else "command"

    @staticmethod
    def _display_path(path: Path) -> str:
        try:
            return str(path.relative_to(ROOT))
        except ValueError:
            return str(path)
