from __future__ import annotations

import re
from dataclasses import dataclass

from ..command import info


@dataclass(frozen=True)
class TestCategoryResult:
    name: str
    status: str
    duration_seconds: float = 0.0
    exit_code: int | None = None
    detail: str = ""
    passed_items: int | None = None
    total_items: int | None = None
    skipped_items: int = 0
    failed_items: int = 0


@dataclass(frozen=True)
class TestItemCounts:
    passed: int
    total: int
    skipped: int = 0
    failed: int = 0


def _strip_ansi(value: str) -> str:
    return re.sub(r"\x1b\[[0-9;]*m", "", value)


def _counts_from_line(line: str, kinds: set[str]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for match in re.finditer(r"(\d+)\s+([A-Za-z]+)", line):
        kind = match.group(2).lower()
        if kind in kinds:
            counts[kind] = counts.get(kind, 0) + int(match.group(1))
    return counts


def _counts_from_named_counts(counts: dict[str, int]) -> TestItemCounts | None:
    passed = counts.get("passed", 0)
    skipped = counts.get("skipped", 0)
    failed = counts.get("failed", 0) + counts.get("error", 0) + counts.get("errors", 0)
    total = passed + skipped + failed
    if total == 0:
        return None
    return TestItemCounts(passed=passed, total=total, skipped=skipped, failed=failed)


def _parse_pytest_counts(output: str) -> TestItemCounts | None:
    parsed: TestItemCounts | None = None
    kinds = {"passed", "failed", "skipped", "error", "errors"}
    for raw_line in output.splitlines():
        line = _strip_ansi(raw_line)
        if " in " not in line:
            continue
        if not any(f" {kind}" in line for kind in kinds):
            continue
        counts = _counts_from_line(line, kinds)
        parsed = _counts_from_named_counts(counts) or parsed
    return parsed


def _parse_vitest_counts(output: str) -> TestItemCounts | None:
    parsed: TestItemCounts | None = None
    kinds = {"passed", "failed", "skipped"}
    for raw_line in output.splitlines():
        line = _strip_ansi(raw_line)
        if not re.search(r"\bTests\b", line) or "Test Files" in line:
            continue
        counts = _counts_from_line(line, kinds)
        total_match = re.search(r"\((\d+)\)", line)
        if total_match and "passed" in counts:
            parsed = TestItemCounts(
                passed=counts.get("passed", 0),
                total=int(total_match.group(1)),
                skipped=counts.get("skipped", 0),
                failed=counts.get("failed", 0),
            )
        else:
            parsed = _counts_from_named_counts(counts) or parsed
    return parsed


def _parse_playwright_counts(output: str) -> TestItemCounts | None:
    counts = {"passed": 0, "failed": 0, "skipped": 0}
    for raw_line in output.splitlines():
        line = _strip_ansi(raw_line).strip()
        match = re.match(r"^(\d+)\s+(passed|failed|skipped)\b", line)
        if match:
            counts[match.group(2)] += int(match.group(1))
    return _counts_from_named_counts(counts)


def _parse_external_counts(output: str) -> TestItemCounts | None:
    dependency_total = 0
    dependency_passed = 0
    for raw_line in output.splitlines():
        line = _strip_ansi(raw_line).strip()
        match = re.match(r"^\[external\]\s+([A-Za-z0-9_-]+):\s+([A-Za-z]+)", line)
        if match and match.group(1) not in {"service", "dependencies", "overall"}:
            dependency_total += 1
            if match.group(2).lower() in {"healthy", "pass", "ok"}:
                dependency_passed += 1
    if dependency_total:
        return TestItemCounts(
            passed=dependency_passed,
            total=dependency_total,
            failed=dependency_total - dependency_passed,
        )

    check_total = 0
    check_passed = 0
    for raw_line in output.splitlines():
        line = _strip_ansi(raw_line).strip()
        match = re.match(r"^\[external\]\s+(service|dependencies):\s+(PASS|FAIL)", line)
        if not match:
            continue
        check_total += 1
        if match.group(2) == "PASS":
            check_passed += 1
    if check_total:
        return TestItemCounts(
            passed=check_passed,
            total=check_total,
            failed=check_total - check_passed,
        )
    return None


def parse_test_item_counts(cmd: list[str], output: str) -> TestItemCounts | None:
    command_text = " ".join(cmd)
    if "external_connectivity.py" in command_text:
        return _parse_external_counts(output)
    if "pytest" in cmd:
        return _parse_pytest_counts(output)
    if (
        "test:smoke" in command_text
        or "test:e2e" in command_text
        or ("playwright" in command_text and " test " in f" {command_text} ")
    ):
        return _parse_playwright_counts(output)
    if "npm" in cmd and "test" in cmd:
        return _parse_vitest_counts(output)
    return None


def format_test_summary_lines(results: list[TestCategoryResult]) -> list[str]:
    labels = {
        "passed": "PASS",
        "failed": "FAIL",
        "skipped": "SKIP",
    }
    passed_count = sum(1 for item in results if item.status == "passed")
    skipped_count = sum(1 for item in results if item.status == "skipped")
    skipped_text = f", {skipped_count} skipped" if skipped_count else ""
    lines = [f"test summary: {passed_count}/{len(results)} categories passed{skipped_text}"]
    for result in results:
        duration = f"{result.duration_seconds:.1f}s" if result.duration_seconds else "-"
        exit_code = f", exit={result.exit_code}" if result.exit_code not in (None, 0) else ""
        detail = f", {result.detail}" if result.detail else ""
        item_summary = ""
        if result.passed_items is not None and result.total_items is not None:
            skipped = f", {result.skipped_items} skipped" if result.skipped_items else ""
            failed = f", {result.failed_items} failed" if result.failed_items else ""
            item_summary = f" {result.passed_items}/{result.total_items} passed{failed}{skipped}"
        lines.append(
            f"  {result.name}: {labels.get(result.status, result.status)}"
            f"{item_summary} ({duration}{exit_code}{detail})"
        )
    failed = [item for item in results if item.status == "failed"]
    lines.append("overall: FAIL" if failed else "overall: PASS")
    return lines


def print_test_summary(results: list[TestCategoryResult]) -> None:
    for line in format_test_summary_lines(results):
        info(line)
    failed = [item for item in results if item.status == "failed"]
    if failed:
        raise SystemExit(1)
