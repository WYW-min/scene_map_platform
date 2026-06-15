from __future__ import annotations

import subprocess

from manager.common import info
from manager.delivery.paths import ROOT


def run_alembic_sql(revision_spec: str, env: dict[str, str]) -> str:
    cmd = ["uv", "run", "alembic", "upgrade", revision_spec, "--sql"]
    info(f"running alembic offline sql: {' '.join(cmd)}")
    result = subprocess.run(
        cmd,
        cwd=ROOT / "backend",
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode != 0:
        if result.stderr:
            print(result.stderr, end="", flush=True)
        if result.stdout:
            print(result.stdout, end="", flush=True)
        raise SystemExit(result.returncode)
    if result.stderr.strip():
        for line in result.stderr.strip().splitlines():
            info(line)
    return result.stdout


def resolve_revision_label(revision: str) -> str:
    value = (revision or "head").strip()
    if value == "head":
        return current_head_revision()
    return value


def current_head_revision() -> str:
    result = subprocess.run(
        ["uv", "run", "alembic", "heads"],
        cwd=ROOT / "backend",
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode != 0:
        if result.stderr:
            print(result.stderr, end="", flush=True)
        raise SystemExit(result.returncode)
    heads = [line.split()[0] for line in result.stdout.splitlines() if line.strip()]
    if len(heads) != 1:
        raise SystemExit(f"Expected exactly one alembic head, got: {heads}")
    return heads[0]
