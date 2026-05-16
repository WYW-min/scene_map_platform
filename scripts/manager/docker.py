from __future__ import annotations

from pathlib import Path

from .command import run


def compose(project_root: Path, args: list[str]) -> None:
    compose_file = project_root / "docker" / "docker-compose.dev.yml"
    env_file = project_root / "docker" / ".generated" / "env"
    run(
        [
            "docker",
            "compose",
            "--project-name",
            "scene-map-platform-dev",
            "--env-file",
            str(env_file),
            "-f",
            str(compose_file),
            *args,
        ],
        cwd=project_root,
    )
