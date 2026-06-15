from __future__ import annotations

import re
import sys
from dataclasses import dataclass

from manager.logs.test import strip_log_control_chars

PLAYWRIGHT_RUNNING_PATTERN = re.compile(r"Running\s+(\d+)\s+tests?\s+using")
PLAYWRIGHT_RESULT_PATTERN = re.compile(r"^\s*(?:✓|✘|×|-)\s+\d+\s+\[")
PYTEST_COLLECTED_PATTERN = re.compile(r"collected\s+(\d+)\s+items")
PYTEST_PROGRESS_PATTERN = re.compile(r"([.FEfsxX]+)\s+\[\s*\d+%\]")
PYTEST_VERBOSE_RESULT_PATTERN = re.compile(
    r"\b(?:PASSED|FAILED|ERROR|SKIPPED|XFAILED|XPASSED)\s+\[\s*\d+%\]"
)
VITEST_FILE_PATTERN = re.compile(r"^\s*(?:✓|×|✘)\s+\S+.*\((\d+)\s+tests?\)")
EXTERNAL_DEPENDENCY_PATTERN = re.compile(r"^\[external\]\s+([A-Za-z0-9_-]+):\s+([A-Za-z]+)")
EXTERNAL_SUMMARY_NAMES = {"service", "dependencies", "overall"}


@dataclass
class _CommandProgressState:
    mode: str = "steps"
    playwright_seen: int = 0
    pytest_seen: int = 0
    vitest_seen: int = 0
    external_seen: int = 0


class ProgressReporter:
    def __init__(
        self,
        total: int,
        *,
        desc: str = "测试进度",
        unit: str = "项",
        position: int = 0,
        leave: bool = True,
    ) -> None:
        self._total = total
        self._done = 0
        self._desc = desc
        self._unit = unit
        self._state = _CommandProgressState()
        self._bar = self._create_bar(total, desc=desc, unit=unit, position=position, leave=leave)

    @staticmethod
    def _create_bar(total: int, *, desc: str, unit: str, position: int, leave: bool):
        try:
            from tqdm import tqdm
        except Exception:
            return None
        if not sys.stderr.isatty():
            return None
        return tqdm(
            total=total,
            desc=desc,
            unit=unit,
            dynamic_ncols=True,
            position=position,
            leave=leave,
            mininterval=0.5,
        )

    def reset(self, total: int, *, desc: str | None = None, unit: str | None = None) -> None:
        self._total = total
        self._done = 0
        if desc is not None:
            self._desc = desc
        if unit is not None:
            self._unit = unit
        if self._bar is not None:
            if desc is not None:
                self._bar.set_description_str(desc)
            if unit is not None:
                self._bar.unit = unit
            self._bar.reset(total=total)

    def begin_command(self, label: str) -> None:
        self._state = _CommandProgressState()
        self.set_label(label)

    def set_label(self, label: str) -> None:
        if self._bar is not None:
            self._bar.set_postfix_str(label, refresh=False)

    def set_total(self, total: int) -> None:
        total = max(total, self._done)
        self._total = total
        if self._bar is not None:
            self._bar.total = total

    def update(self, label: str, count: int = 1) -> None:
        count = max(count, 0)
        self._done += count
        if self._bar is not None:
            self._bar.set_postfix_str(label, refresh=False)
            if count:
                self._bar.update(count)

    def update_from_output(self, line: str, category_name: str) -> None:
        clean_line = strip_log_control_chars(line)
        if self._state.mode == "steps":
            collected_match = PYTEST_COLLECTED_PATTERN.search(clean_line)
            if collected_match:
                total = max(int(collected_match.group(1)), 1)
                self._state.mode = "pytest"
                self._state.pytest_seen = 0
                self.reset(total, desc=f"{category_name}用例", unit="例")
                return
            running_match = PLAYWRIGHT_RUNNING_PATTERN.search(clean_line)
            if running_match:
                total = max(int(running_match.group(1)), 1)
                self._state.mode = "playwright"
                self._state.playwright_seen = 0
                self.reset(total, desc=f"{category_name}用例", unit="例")
                return
            vitest_match = VITEST_FILE_PATTERN.match(clean_line)
            if vitest_match:
                self._state.mode = "vitest"
                self._state.vitest_seen = 0
                self.reset(int(vitest_match.group(1)), desc=f"{category_name}用例", unit="例")
                self._update_vitest_progress(vitest_match)
                return
            external_match = EXTERNAL_DEPENDENCY_PATTERN.match(clean_line)
            if external_match and external_match.group(1) not in EXTERNAL_SUMMARY_NAMES:
                self._state.mode = "external"
                self._state.external_seen = 0
                self.reset(1, desc=f"{category_name}检查", unit="项")
                self._update_external_progress(external_match)
                return
        if self._state.mode == "pytest":
            if PYTEST_VERBOSE_RESULT_PATTERN.search(clean_line):
                self._state.pytest_seen += 1
                self.update(f"{self._state.pytest_seen}/{self.total} 用例")
                return
            progress_match = PYTEST_PROGRESS_PATTERN.match(clean_line)
            if progress_match:
                count = len(progress_match.group(1))
                self._state.pytest_seen += count
                self.update(f"{self._state.pytest_seen}/{self.total} 用例", count)
            return
        if self._state.mode == "playwright" and PLAYWRIGHT_RESULT_PATTERN.match(clean_line):
            self._state.playwright_seen += 1
            self.update(f"{self._state.playwright_seen}/{self.total} 用例")
            return
        if self._state.mode == "vitest":
            vitest_match = VITEST_FILE_PATTERN.match(clean_line)
            if vitest_match:
                self._update_vitest_progress(vitest_match)
            return
        if self._state.mode == "external":
            external_match = EXTERNAL_DEPENDENCY_PATTERN.match(clean_line)
            if external_match and external_match.group(1) not in EXTERNAL_SUMMARY_NAMES:
                self._update_external_progress(external_match)

    def finish_command(self, command_label: str, category_name: str, returncode: int) -> None:
        status = "PASS" if returncode == 0 else "FAIL"
        if self._state.mode == "playwright":
            if self.remaining:
                self.update(f"{category_name} {status}", self.remaining)
            else:
                self.update(f"{category_name} {status}", 0)
        elif self._state.mode in {"pytest", "vitest", "external"}:
            self.update(f"{category_name} {status}", self.remaining)
        else:
            self.update(f"{command_label} {status}")

    def _update_vitest_progress(self, match: re.Match[str]) -> None:
        count = int(match.group(1))
        next_seen = self._state.vitest_seen + count
        if next_seen >= self.total:
            self.set_total(next_seen + 1)
        self._state.vitest_seen = next_seen
        self.update(f"{self._state.vitest_seen}/{self.total} 用例", count)

    def _update_external_progress(self, match: re.Match[str]) -> None:
        name = match.group(1)
        status = match.group(2)
        self._state.external_seen += 1
        if self._state.external_seen > self.total:
            self.set_total(self._state.external_seen)
        self.update(f"{name} {status}", 1)

    @property
    def remaining(self) -> int:
        return max(self._total - self._done, 0)

    @property
    def total(self) -> int:
        return self._total

    def close(self) -> None:
        if self._bar is not None:
            self._bar.close()
