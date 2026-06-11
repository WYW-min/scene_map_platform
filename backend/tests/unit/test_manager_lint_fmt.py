from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))

from manager.maintenance import commands as maintenance_commands  # noqa: E402
from manager.testing import runner as test_runner  # noqa: E402


def test_lint_steps_support_backend_manager_and_all_targets() -> None:
    backend_steps = test_runner._lint_steps("backend")
    manager_steps = test_runner._lint_steps("manager")
    all_steps = test_runner._lint_steps("all")

    assert backend_steps == [(["uv", "run", "ruff", "check", "."], ROOT / "backend", None)]
    assert manager_steps == [(["uv", "run", "ruff", "check", "scripts"], ROOT, None)]
    assert all_steps == [*backend_steps, *manager_steps]


def test_lint_target_rejects_extra_args() -> None:
    assert test_runner._lint_target("", "", []) == "all"
    assert test_runner._lint_target("backend", "", []) == "backend"

    with pytest.raises(SystemExit):
        test_runner._lint_target("backend", "unit", [])
    with pytest.raises(SystemExit):
        test_runner._lint_target("backend", "", ["--fix"])


def test_fmt_runs_ruff_fix_format_and_check(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[list[str], Path]] = []

    def fake_run(cmd: list[str], *, cwd: Path, **_kwargs) -> None:
        calls.append((cmd, cwd))

    monkeypatch.setattr(maintenance_commands, "run", fake_run)
    monkeypatch.setattr(maintenance_commands, "info", lambda _message: None)

    maintenance_commands.fmt("backend")

    assert calls == [
        (["uv", "run", "ruff", "check", ".", "--fix"], ROOT / "backend"),
        (["uv", "run", "ruff", "format", "."], ROOT / "backend"),
        (["uv", "run", "ruff", "check", "."], ROOT / "backend"),
    ]
