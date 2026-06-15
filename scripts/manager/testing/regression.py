from __future__ import annotations

import os
from pathlib import Path

import yaml
from manager import config
from manager.common.constants import TestTarget
from manager.testing.managed_app import external_base_url, playwright_env
from manager.testing.modes import available_config_modes, config_mode_exists
from manager.testing.paths import ROOT, display_path
from manager.testing.steps import (
    backend_test_args,
    external_connectivity_steps,
    playwright_test_args,
    with_local_auth_test_accounts,
)
from manager.testing.types import TestStep
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator


class RegressionCommand(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    target: str
    suite: str = ""
    selector: str = ""
    args: tuple[str, ...] = ()

    @field_validator("target")
    @classmethod
    def validate_target(cls, value: str) -> str:
        targets = (
            TestTarget.BACKEND.value,
            TestTarget.FRONTEND.value,
            TestTarget.SMOKE.value,
            TestTarget.E2E.value,
            TestTarget.CONNECTIVITY.value,
        )
        if value not in targets:
            raise ValueError("target must be one of backend/frontend/smoke/e2e/connectivity")
        return value


class RegressionCase(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    case_id: str
    title: str
    row: int | None
    commands: tuple[RegressionCommand, ...]


class RegressionPlan(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    mode: str
    source: str
    cases: tuple[RegressionCase, ...] = Field(min_length=1)


def resolve_regression_path(path_text: str) -> Path:
    path = Path(path_text)
    if not path.is_absolute():
        path = ROOT / path
    return path.resolve()


def load_regression_plan(path_text: str) -> RegressionPlan:
    path = resolve_regression_path(path_text)
    if not path.exists():
        raise SystemExit(f"Regression file not found: {display_path(path)}")
    with path.open("r", encoding="utf-8") as file:
        raw = yaml.safe_load(file) or {}
    if not isinstance(raw, dict):
        raise SystemExit("Regression file must be a YAML mapping.")

    mode = str(raw.get("mode") or os.environ.get("SCENE_MAP_TEST_MODE") or "dev").strip()
    if not config_mode_exists(mode):
        raise SystemExit(
            f"Unknown regression mode: {mode}. Available modes: {available_config_modes()}"
        )

    raw_cases = raw.get("cases")
    if not isinstance(raw_cases, list) or not raw_cases:
        raise SystemExit("Regression file must contain non-empty `cases` list.")
    cases: list[dict] = []
    for index, raw_case in enumerate(raw_cases, start=1):
        if not isinstance(raw_case, dict):
            raise SystemExit(f"Regression case #{index} must be a mapping.")
        raw_commands = raw_case.get("commands")
        if not isinstance(raw_commands, list) or not raw_commands:
            raise SystemExit(f"Regression case #{index} must contain non-empty `commands` list.")
        cases.append(
            {
                "case_id": str(raw_case.get("case_id") or raw_case.get("id") or f"CASE-{index:03d}").strip(),
                "title": str(raw_case.get("title") or "").strip(),
                "row": raw_case.get("row"),
                "commands": raw_commands,
            }
        )
    try:
        return RegressionPlan.model_validate(
            {
                "name": str(raw.get("name") or path.stem).strip(),
                "mode": mode,
                "source": str(raw.get("source") or "").strip(),
                "cases": cases,
            }
        )
    except ValidationError as exc:
        lines = ["Regression file validation failed:"]
        for error in exc.errors():
            loc = ".".join(str(item) for item in error["loc"])
            lines.append(f"- {loc}: {error['msg']}" if loc else f"- {error['msg']}")
        raise SystemExit("\n".join(lines)) from exc


def regression_case_name(case: RegressionCase) -> str:
    row_text = f" row={case.row}" if case.row is not None else ""
    title_text = f" {case.title}" if case.title else ""
    return f"{case.case_id}{row_text}{title_text}".strip()


def regression_command_steps(
    command: RegressionCommand,
    mode: str,
) -> list[TestStep]:
    if command.target == TestTarget.BACKEND.value:
        args = backend_test_args(
            command.suite,
            command.selector,
            TestTarget.BACKEND.value,
            list(command.args),
        )
        env = config.merged_env(mode)
        if command.suite == "external":
            env["SCENE_MAP_RUN_EXTERNAL_TESTS"] = "1"
            env = with_local_auth_test_accounts(mode, env)
        return [(args, ROOT / "backend", env)]
    if command.target == TestTarget.FRONTEND.value:
        args = ["npm", "run", "test"]
        filters = [item for item in (command.suite, command.selector) if item]
        if filters or command.args:
            args.append("--")
            args.extend(filters)
            args.extend(command.args)
        return [(args, ROOT / "frontend", None)]
    if command.target in {TestTarget.SMOKE.value, TestTarget.E2E.value}:
        filters = [item for item in (command.suite, command.selector) if item]
        return [
            (
                playwright_test_args(command.target, filters, list(command.args)),
                ROOT / "frontend",
                playwright_env(mode),
            )
        ]
    if command.target == TestTarget.CONNECTIVITY.value:
        return external_connectivity_steps(mode, external_base_url(mode))
    raise AssertionError(f"Unhandled regression target: {command.target}")
