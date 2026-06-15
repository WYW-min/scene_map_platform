from __future__ import annotations

import os

from manager.testing.paths import ROOT

RETIRED_MODES = {"test", "prod"}


def clean_passthrough_args(extra_args: list[str] | None) -> list[str]:
    if not extra_args:
        return []
    if extra_args[0] == "--":
        return extra_args[1:]
    return extra_args


def config_mode_exists(mode: str) -> bool:
    return (ROOT / "config" / f"{mode}.toml").exists()


def available_config_modes() -> str:
    preferred = ["dev"]
    existing = {item.stem for item in (ROOT / "config").glob("*.toml")}
    modes = [item for item in preferred if item in existing]
    modes.extend(sorted(existing - set(modes)))
    return ", ".join(modes)


def backend_mode_and_args(
    suite: str,
    selector: str,
    passthrough_args: list[str],
) -> tuple[str, str, str, list[str]]:
    mode = os.environ.get("SCENE_MAP_TEST_MODE") or os.environ.get("PW_TEST_MODE") or "dev"
    args = list(passthrough_args)

    if suite and config_mode_exists(suite):
        mode = suite
        suite = selector
        selector = ""
        if args:
            selector = args[0]
            args = args[1:]
    elif suite in RETIRED_MODES:
        raise SystemExit(
            "Local automated tests only support dev. "
            "Formal test/prod deployments are validated outside this manager."
        )

    if not config_mode_exists(mode):
        raise SystemExit(
            f"Unknown backend test mode: {mode}. Available modes: {available_config_modes()}"
        )
    return mode, suite, selector, args


def playwright_mode_and_filters(
    suite: str,
    selector: str,
    passthrough_args: list[str],
) -> tuple[str, list[str], list[str]]:
    mode = os.environ.get("SCENE_MAP_TEST_MODE") or os.environ.get("PW_TEST_MODE") or "dev"
    filters: list[str] = []
    args = list(passthrough_args)

    if suite:
        if config_mode_exists(suite):
            mode = suite
            if selector:
                filters.append(selector)
        elif suite in RETIRED_MODES:
            raise SystemExit(
                "Playwright tests only support local dev. "
                "Formal test/prod deployments are not test targets for this manager."
            )
        elif suite == "--":
            pass
        elif suite.startswith("-"):
            args = [suite, *([selector] if selector else []), *args]
        else:
            filters.append(suite)
            if selector:
                filters.append(selector)
    elif selector:
        filters.append(selector)

    if not config_mode_exists(mode):
        raise SystemExit(f"Unknown test mode: {mode}. Available modes: {available_config_modes()}")
    return mode, filters, args


def test_all_mode(suite: str, selector: str) -> str:
    mode = os.environ.get("SCENE_MAP_TEST_MODE") or os.environ.get("PW_TEST_MODE") or "dev"
    if suite:
        if config_mode_exists(suite):
            mode = suite
        elif suite in RETIRED_MODES:
            raise SystemExit(
                "Local automated tests only support dev. "
                "Formal test/prod deployments are not test targets for this manager."
            )
        elif suite == "--" or suite.startswith("-"):
            pass
        else:
            raise SystemExit(
                f"Unknown test mode for `test all`: {suite}. "
                f"Available modes: {available_config_modes()}"
            )
    if selector and not selector.startswith("-"):
        raise SystemExit("`test all` only accepts optional passthrough args after `--`.")
    if not config_mode_exists(mode):
        raise SystemExit(f"Unknown test mode: {mode}. Available modes: {available_config_modes()}")
    return mode


def normalize_test_passthrough(
    selector: str,
    extra_args: list[str] | None,
) -> tuple[str, list[str]]:
    passthrough_args = clean_passthrough_args(extra_args)
    if selector == "--":
        return "", passthrough_args
    if selector.startswith("-"):
        return "", [selector, *passthrough_args]
    return selector, passthrough_args
