from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))

from manager.tasks import ops as manager_ops  # noqa: E402
from manager.testing import steps as test_steps  # noqa: E402
from manager.testing.targets import (  # noqa: E402
    TEST_TARGET_STRATEGY_REGISTRY,
    TestTargetStrategy,
    resolve_test_strategy,
)


def test_lint_steps_support_backend_manager_and_all_targets() -> None:
    backend_steps = test_steps.lint_steps("backend")
    frontend_steps = test_steps.lint_steps("frontend")
    manager_steps = test_steps.lint_steps("manager")
    all_steps = test_steps.lint_steps("all")

    assert backend_steps == [(["uv", "run", "ruff", "check", "."], ROOT / "backend", None)]
    assert frontend_steps == [(["npm", "run", "typecheck"], ROOT / "frontend", None)]
    assert manager_steps == [(["uv", "run", "ruff", "check", "scripts"], ROOT, None)]
    assert all_steps == [*backend_steps, *manager_steps, *frontend_steps]


def test_lint_target_rejects_extra_args() -> None:
    assert test_steps.lint_target("", "", []) == "all"
    assert test_steps.lint_target("backend", "", []) == "backend"
    assert test_steps.lint_target("frontend", "", []) == "frontend"
    assert test_steps.lint_target("manager", "", []) == "manager"

    with pytest.raises(SystemExit):
        test_steps.lint_target("backend", "unit", [])
    with pytest.raises(SystemExit):
        test_steps.lint_target("backend", "", ["--fix"])


def test_fmt_runs_ruff_fix_format_and_check(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[list[str], Path]] = []

    def fake_run(cmd: list[str], *, cwd: Path, **_kwargs) -> None:
        calls.append((cmd, cwd))

    monkeypatch.setattr(manager_ops, "run", fake_run)
    monkeypatch.setattr(manager_ops, "info", lambda _message: None)

    manager_ops.fmt("backend")

    assert calls == [
        (["uv", "run", "ruff", "check", ".", "--fix"], ROOT / "backend"),
        (["uv", "run", "ruff", "format", "."], ROOT / "backend"),
        (["uv", "run", "ruff", "check", "."], ROOT / "backend"),
    ]


def test_clear_keeps_user_requested_delivery_exports(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    generated = tmp_path / ".generated"
    generated.mkdir()
    export_file = tmp_path / "exports" / "db" / "ddl" / "fat" / "20260615" / "upgrade.sql"
    export_file.parent.mkdir(parents=True)
    export_file.write_text("-- user requested export\n", encoding="utf-8")

    monkeypatch.setattr(manager_ops, "CLEAR_PATHS", (generated,))
    monkeypatch.setattr(manager_ops, "ROOT", tmp_path)
    monkeypatch.setattr(manager_ops, "stop", lambda: None)
    monkeypatch.setattr(manager_ops, "_remove_python_caches", lambda: None)
    monkeypatch.setattr(manager_ops, "info", lambda _message: None)

    manager_ops.clear()

    assert not generated.exists()
    assert export_file.read_text(encoding="utf-8") == "-- user requested export\n"


def test_manager_test_steps_cover_unit_just_and_smoke_commands() -> None:
    steps = test_steps.manager_test_steps()
    expected_manager_tests = sorted(
        str(path.relative_to(ROOT / "backend"))
        for path in (ROOT / "backend" / "tests" / "unit").glob("test_manager_*.py")
    )

    assert steps[0][0][:4] == ["uv", "run", "pytest", "-q"]
    assert steps[0][1] == ROOT / "backend"
    assert steps[0][0][4:] == expected_manager_tests
    assert test_steps.manager_unit_test_paths() == expected_manager_tests
    assert (["just", "--list"], ROOT, None) in steps
    assert (["just", "help", "test"], ROOT, None) in steps
    assert (["uv", "run", "python", "scripts/manage.py", "check-config"], ROOT, None) in steps
    assert (["uv", "run", "python", "scripts/manage.py", "status"], ROOT, None) in steps


def test_test_target_registry_resolves_standard_targets_and_connectivity_aliases() -> None:
    assert TEST_TARGET_STRATEGY_REGISTRY.keys() == (
        "all",
        "backend",
        "connectivity",
        "e2e",
        "external-connectivity",
        "external_connectivity",
        "frontend",
        "lint",
        "manager",
        "regression",
        "smoke",
    )
    assert resolve_test_strategy("lint").__class__.__name__ == "LintTestStrategy"
    assert resolve_test_strategy("manager").__class__.__name__ == "ManagerTestStrategy"
    assert resolve_test_strategy("smoke").__class__.__name__ == "SmokeTestStrategy"
    assert resolve_test_strategy("e2e").__class__.__name__ == "E2ETestStrategy"
    assert resolve_test_strategy("external-connectivity").__class__.__name__ == (
        "ConnectivityTestStrategy"
    )
    assert resolve_test_strategy("external_connectivity").__class__.__name__ == (
        "ConnectivityTestStrategy"
    )
    strategies = TEST_TARGET_STRATEGY_REGISTRY.values()
    assert all(isinstance(strategy, TestTargetStrategy) for strategy in strategies)
    assert all(strategy.target_names for strategy in strategies)


def test_test_target_registry_rejects_unknown_target() -> None:
    with pytest.raises(SystemExit, match="Unknown test target"):
        resolve_test_strategy("unknown")
