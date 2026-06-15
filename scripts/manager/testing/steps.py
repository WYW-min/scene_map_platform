from __future__ import annotations

from manager import config
from manager.common.constants import TestTarget
from manager.testing.managed_app import playwright_env
from manager.testing.paths import ROOT
from manager.testing.types import TestStep


def backend_test_args(
    suite: str,
    selector: str,
    target: str,
    extra_args: list[str] | None = None,
) -> list[str]:
    args = ["uv", "run", "pytest", "-v"]
    extra_args = list(extra_args or [])
    if suite == "--":
        suite = ""
    elif suite.startswith("-"):
        extra_args = [suite, *([selector] if selector else []), *extra_args]
        suite = ""
        selector = ""
    if target == TestTarget.BACKEND.value and not suite:
        args.append("--ignore=tests/external")
    suite_path = f"tests/{suite}" if suite and target != TestTarget.ALL.value else ""
    if selector:
        if selector.endswith(".py") and suite_path and "/" not in selector:
            args.append(f"{suite_path}/{selector}")
        elif "/" in selector or selector.endswith(".py"):
            args.append(selector)
        else:
            if suite_path:
                args.append(suite_path)
            args.extend(["-k", selector])
    elif suite_path:
        args.append(suite_path)
    args.extend(extra_args)
    return args


def lint_steps(target: str) -> list[TestStep]:
    target = target.strip() or TestTarget.ALL.value
    lint_targets = (
        TestTarget.ALL.value,
        TestTarget.BACKEND.value,
        TestTarget.FRONTEND.value,
        TestTarget.MANAGER.value,
    )
    if target not in lint_targets:
        raise SystemExit(f"Unknown lint target: {target}. Available: all/backend/frontend/manager")
    steps: list[TestStep] = []
    if target in {TestTarget.ALL.value, TestTarget.BACKEND.value}:
        steps.append((["uv", "run", "ruff", "check", "."], ROOT / "backend", None))
    if target in {TestTarget.ALL.value, TestTarget.MANAGER.value}:
        steps.append((["uv", "run", "ruff", "check", "scripts"], ROOT, None))
    if target in {TestTarget.ALL.value, TestTarget.FRONTEND.value}:
        steps.append((["npm", "run", "typecheck"], ROOT / "frontend", None))
    return steps


def lint_target(suite: str, selector: str, passthrough_args: list[str]) -> str:
    if selector or passthrough_args:
        raise SystemExit("Usage: just test lint [all|backend|frontend|manager]")
    return suite.strip() or TestTarget.ALL.value


def manager_unit_test_paths() -> list[str]:
    unit_dir = ROOT / "backend" / "tests" / "unit"
    test_paths = sorted(path.relative_to(ROOT / "backend") for path in unit_dir.glob("test_manager_*.py"))
    if not test_paths:
        raise SystemExit(f"No manager unit tests found in {unit_dir}")
    return [str(path) for path in test_paths]


def manager_test_steps() -> list[TestStep]:
    return [
        (
            ["uv", "run", "pytest", "-q", *manager_unit_test_paths()],
            ROOT / "backend",
            None,
        ),
        (["just", "--list"], ROOT, None),
        (["just", "help", "test"], ROOT, None),
        (["uv", "run", "python", "scripts/manage.py", "check-config"], ROOT, None),
        (["uv", "run", "python", "scripts/manage.py", "status"], ROOT, None),
        (["uv", "run", "python", "scripts/manage.py", "logs", "test", "view", "-n", "1", "-nof"], ROOT, None),
    ]


def with_local_auth_test_accounts(mode: str, env: dict[str, str]) -> dict[str, str]:
    next_env = dict(env)
    cfg = config.load_config(mode)
    for key, value in config.local_test_auth_account_env(cfg).items():
        if value and not next_env.get(key):
            next_env[key] = value
    return next_env


def external_connectivity_steps(mode: str, base_url: str) -> list[TestStep]:
    env = playwright_env(mode)
    env["PW_BASE_URL"] = base_url
    return [
        (
            [
                "uv",
                "run",
                "python",
                "tests/external_connectivity.py",
                "--base-url",
                base_url,
                "--dependencies-only",
            ],
            ROOT,
            env,
        )
    ]


def playwright_test_args(
    target: str,
    filters: list[str] | None = None,
    passthrough_args: list[str] | None = None,
) -> list[str]:
    args = ["npx", "playwright", "test", "--config", "playwright.config.ts"]
    filters = playwright_filter_args(target, filters or [])
    passthrough_args = passthrough_args or []
    args.extend(filters)
    args.extend(passthrough_args)
    return args


def playwright_filter_args(target: str, filters: list[str]) -> list[str]:
    base_dir = f"../tests/{target}"
    if not filters:
        return [base_dir]

    resolved: list[str] = []
    grep_values: list[str] = []
    for raw_filter in filters:
        value = raw_filter.strip()
        if not value:
            continue
        if value.endswith(".spec.ts") and "/" not in value:
            resolved.append(f"{base_dir}/{value}")
        elif value.startswith("tests/"):
            resolved.append(f"../{value}")
        elif value.startswith("../") or "/" in value:
            resolved.append(value)
        else:
            grep_values.append(value)

    if grep_values:
        resolved.insert(0, base_dir)
        for value in grep_values:
            resolved.extend(["--grep", value])
    return resolved or [base_dir]
