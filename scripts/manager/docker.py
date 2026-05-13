from __future__ import annotations

from pathlib import Path

from .command import run


def compose(project_root: Path, mode: str, args: list[str]) -> None:
    compose_file = project_root / "docker" / f"docker-compose.{mode}.yml"
    env_file = project_root / ".generated" / mode / "env"
    run(["docker", "compose", "--env-file", str(env_file), "-f", str(compose_file), *args], cwd=project_root)
