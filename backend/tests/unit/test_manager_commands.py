from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))

from manager.commands.registry import build_parser, command_registry  # noqa: E402


def test_command_registry_uses_expected_command_order() -> None:
    assert tuple(command.name for command in command_registry()) == (
        "install",
        "check-config",
        "config-export",
        "clear",
        "start",
        "stop",
        "status",
        "logs",
        "restart",
        "test",
        "fmt",
        "health",
        "db-revision",
        "db-upgrade",
        "db-downgrade",
        "db-ddl",
    )


def test_start_command_preserves_arguments(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str | None, bool, str | None]] = []
    parser = build_parser()
    args = parser.parse_args(["start", "local", "-nog", "-c", "config/fat.toml"])

    def fake_start(kind: str | None, *, generate: bool, config_path: str | None) -> None:
        calls.append((kind, generate, config_path))

    monkeypatch.setattr("manager.commands.impl.run.run.start", fake_start)

    args._manager_execute(args)

    assert calls == [("local", False, "config/fat.toml")]


def test_logs_command_preserves_arguments(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, str, int, bool]] = []
    parser = build_parser()
    args = parser.parse_args(["logs", "server", "backend", "-n", "50", "-nof"])

    def fake_logs(scope: str, *, target: str, lines: int, follow: bool) -> None:
        calls.append((scope, target, lines, follow))

    monkeypatch.setattr("manager.commands.impl.run.run.logs", fake_logs)

    args._manager_execute(args)

    assert calls == [("server", "backend", 50, False)]


def test_test_command_preserves_selector_and_extra_args(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, str, str, list[str]]] = []
    parser = build_parser()
    args = parser.parse_args(["test", "smoke", "annotation_flow.smoke.spec.ts", "@case", "--", "--headed"])

    def fake_test(target: str, suite: str, selector: str, extra_args: list[str]) -> None:
        calls.append((target, suite, selector, extra_args))

    monkeypatch.setattr("manager.commands.impl.testing._run_test", fake_test)

    args._manager_execute(args)

    assert calls == [("smoke", "annotation_flow.smoke.spec.ts", "@case", ["--headed"])]


def test_test_command_rejects_unknown_target(capsys: pytest.CaptureFixture[str]) -> None:
    parser = build_parser()

    with pytest.raises(SystemExit):
        parser.parse_args(["test", "unknown-target"])

    assert "invalid choice: 'unknown-target'" in capsys.readouterr().err
