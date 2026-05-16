from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Mapping, Sequence


def run(
    cmd: Sequence[str],
    cwd: Path,
    check: bool = True,
    env: Mapping[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    print(f"$ {' '.join(cmd)}", flush=True)
    return subprocess.run(cmd, cwd=cwd, check=check, text=True, env=env)


def info(message: str) -> None:
    print(f"[scene-map] {message}", flush=True)
