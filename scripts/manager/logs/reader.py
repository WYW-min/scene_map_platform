from __future__ import annotations

import subprocess
from pathlib import Path

from manager.common import info, run

ROOT = Path(__file__).resolve().parents[3]


def tail_file(path: Path, *, lines: int = 200, follow: bool = True) -> None:
    if lines <= 0:
        raise SystemExit("--lines must be greater than 0")
    if not path.exists():
        raise SystemExit(f"日志文件不存在：{_display_path(path)}")
    info(f"log file: {_display_path(path)}")
    cmd = ["tail", "-n", str(lines)]
    if follow:
        cmd.append("-F")
    cmd.append(str(path))
    try:
        run(cmd, cwd=ROOT, check=False)
    except KeyboardInterrupt:
        print("", flush=True)


def print_file(path: Path, *, lines: int = 200) -> None:
    if not path.exists():
        raise SystemExit(f"日志文件不存在：{_display_path(path)}")
    result = subprocess.run(
        ["tail", "-n", str(lines), str(path)],
        cwd=ROOT,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise SystemExit(result.returncode)


def _display_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)
