from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from manager.delivery.paths import display_path


def safe_filename_part(value: str) -> str:
    return re.sub(r"[^0-9A-Za-z_.-]+", "_", value).strip("_") or "unknown"


def sql_header(
    *,
    mode: str,
    revision_spec: str,
    resolved_to_revision: str,
    config_path: Path,
) -> str:
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return (
        "\n".join(
            [
                "-- Scene Map Platform DMS SQL",
                f"-- Generated at: {generated_at}",
                f"-- Mode: {mode}",
                f"-- Alembic revision spec: {revision_spec}",
                f"-- Resolved target revision: {resolved_to_revision}",
                f"-- Config source: {display_path(config_path)}",
                "-- Execute this SQL in DMS against the selected target schema.",
                "",
                "SET NAMES utf8mb4;",
                "",
            ]
        )
        + "\n"
    )
