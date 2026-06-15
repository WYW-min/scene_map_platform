from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING

from manager.common import info
from manager.common.constants import LogScope
from manager.logs import paths as log_paths
from manager.logs.writer import write_view

if TYPE_CHECKING:
    from manager.testing.summary import TestCategoryResult

ROOT = Path(__file__).resolve().parents[4]
ANSI_ESCAPE_PATTERN = re.compile(r"\x1B(?:\][^\x07]*(?:\x07|\x1B\\)|[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")


def strip_log_control_chars(text: str) -> str:
    return ANSI_ESCAPE_PATTERN.sub("", text)


def _display_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


class TestRunLogger:
    def __init__(
        self,
        *,
        run_id: str,
        path: Path,
        view_path: Path,
        current_view_path: Path,
    ) -> None:
        self.run_id = run_id
        self.path = path
        self.view_path = view_path
        self.current_view_path = current_view_path

    @classmethod
    def start(cls) -> TestRunLogger:
        run_id = log_paths.new_run_id()
        run_dir = log_paths.run_dir(LogScope.TEST.value, run_id)
        run_dir.mkdir(parents=True, exist_ok=True)
        path = run_dir / "test.log"
        view_path = log_paths.run_view_path(LogScope.TEST.value, run_id)
        current_view_path = log_paths.current_view_path(LogScope.TEST.value)
        logger = cls(
            run_id=run_id,
            path=path,
            view_path=view_path,
            current_view_path=current_view_path,
        )
        path.write_text(f"[scene-map] 测试运行开始：run_id={run_id}\n", encoding="utf-8")
        write_view(
            LogScope.TEST.value,
            run_id,
            [
                f"[scene-map] 测试运行开始：run_id={run_id}",
                f"[scene-map] 细节日志：{_display_path(path)}",
            ],
        )
        info(f"测试日志：{_display_path(path)}")
        return logger

    def append(self, text: str) -> None:
        with self.path.open("a", encoding="utf-8") as file:
            file.write(strip_log_control_chars(text))

    def section_start(self, name: str) -> None:
        line = "=" * 96
        self.append(f"\n{line}\n>>> {name} 开始\n{line}\n")

    def section_end(self, result: TestCategoryResult) -> None:
        line = "=" * 96
        exit_code = "-" if result.exit_code is None else str(result.exit_code)
        item_summary = ""
        if result.passed_items is not None and result.total_items is not None:
            item_summary = (
                f", 用例={result.passed_items}/{result.total_items} 通过"
                f", 失败={result.failed_items}, 跳过={result.skipped_items}"
            )
        status_label = "通过" if result.status == "passed" else "失败"
        self.append(
            f"{line}\n"
            f"<<< {result.name} {status_label} "
            f"耗时={result.duration_seconds:.1f}s, 退出码={exit_code}{item_summary}\n"
            f"{line}\n",
        )

    def write_summary(self, results: list[TestCategoryResult]) -> None:
        from manager.testing.summary import format_test_summary_lines

        line = "=" * 96
        summary_lines = [f"[scene-map] {item}" for item in format_test_summary_lines(results)]
        summary = "\n".join(summary_lines)
        self.append(f"\n{line}\n测试总结\n{line}\n{summary}\n{line}\n")
        write_view(
            LogScope.TEST.value,
            self.run_id,
            [
                f"[scene-map] 测试运行：run_id={self.run_id}",
                f"[scene-map] 细节日志：{_display_path(self.path)}",
                *summary_lines,
            ],
        )
