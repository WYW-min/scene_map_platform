from __future__ import annotations

from pathlib import Path

from manager import config
from manager.common import info
from manager.common.constants import RunMode
from manager.config.schema.env_contract import check_env_contract

ROOT = Path(__file__).resolve().parents[3]
CONFIG_MODE = config.CONFIG_MODE


def _display_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def config_check(config_path: str | Path | None = None) -> None:
    resolved_config_path = config.resolve_config_path(config_path)
    cfg = config.load_config(CONFIG_MODE, config_path=resolved_config_path)
    env_paths = config.render_env(
        CONFIG_MODE,
        run_kind=RunMode.LOCAL.value,
        config_path=resolved_config_path,
    )
    result = check_env_contract()
    info(f"config source {_display_path(resolved_config_path)}")
    for path in (env_paths.backend, env_paths.backend_config, env_paths.frontend, env_paths.docker):
        info(f"rendered {path.relative_to(ROOT)}")
    for path in result.rendered_paths:
        info(f"rendered {path.relative_to(ROOT)}")
    max_size = config.runtime_config(cfg).get("file_storage", {}).get("upload_max_size", "10M")
    info(
        f"warning: 文件上传最大大小配置为 {max_size}；请确认统一网关/Nginx/Ingress "
        "请求体大小限制不小于该值"
    )
    info(f"check-config passed ({result.checked_items} items)")
