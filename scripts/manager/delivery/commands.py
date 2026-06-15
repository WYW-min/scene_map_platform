from __future__ import annotations

from pathlib import Path

from manager.common import info
from manager.common.constants import ConfigExportTarget, CONFIG_EXPORT_TARGETS
from manager.delivery.impl.config import export_nacos_config

ROOT = Path(__file__).resolve().parents[3]


def _display_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def config_export(
    target: str = ConfigExportTarget.NACOS.value,
    config_path: str | Path | None = None,
    output_dir: str | Path | None = None,
) -> None:
    target = (target or ConfigExportTarget.NACOS.value).strip().lower()
    if target != ConfigExportTarget.NACOS.value:
        raise SystemExit(
            f"Unknown config-export target: {target}. Available: {', '.join(CONFIG_EXPORT_TARGETS)}"
        )
    result = export_nacos_config(config_path=config_path, output_dir=output_dir)
    info(
        "config-export completed: "
        f"target={ConfigExportTarget.NACOS.value}, env={result.env}, format={result.config_format}, "
        f"path={_display_path(result.path)}"
    )
