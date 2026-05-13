from __future__ import annotations

import os
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GENERATED_DIR = ROOT / ".generated"


def load_config(mode: str) -> dict:
    path = ROOT / "config" / f"{mode}.toml"
    with path.open("rb") as f:
        return tomllib.load(f)


def public_base_url(cfg: dict) -> str:
    app = cfg["app"]
    if app.get("public_base_url"):
        return str(app["public_base_url"]).rstrip("/")
    scheme = app.get("public_scheme", "http")
    host = app["public_host"]
    port = int(cfg["nginx"]["port"])
    if (scheme == "http" and port == 80) or (scheme == "https" and port == 443):
        return f"{scheme}://{host}"
    return f"{scheme}://{host}:{port}"


def render_env(mode: str) -> Path:
    cfg = load_config(mode)
    datasource_health = cfg.get("datasource", {}).get("health_check", {})
    runtime_dir = GENERATED_DIR / mode
    runtime_dir.mkdir(parents=True, exist_ok=True)
    env_path = runtime_dir / "env"
    lines = [
        f"SCENE_MAP_MODE={mode}",
        f"SCENE_MAP_LOG_LEVEL={cfg.get('app', {}).get('log_level', 'INFO')}",
        f"PUBLIC_BASE_URL={public_base_url(cfg)}",
        f"FRONTEND_PORT={cfg['frontend']['port']}",
        f"BACKEND_PORT={cfg['backend']['port']}",
        f"NGINX_PORT={cfg['nginx']['port']}",
        f"MYSQL_HOST={cfg['mysql']['host']}",
        f"MYSQL_PORT={cfg['mysql']['port']}",
        f"MYSQL_DATABASE={cfg['mysql']['database']}",
        f"SCENE_MAP_DATASOURCE_PROVIDER={cfg.get('datasource', {}).get('provider', 'static')}",
        f"DATASOURCE_HEALTH_CHECK_ENABLED={str(datasource_health.get('enabled', True)).lower()}",
        f"DATASOURCE_HEALTH_CHECK_INTERVAL_SECONDS={datasource_health.get('interval_seconds', 60)}",
        "DATASOURCE_HEALTH_CHECK_INITIAL_DELAY_SECONDS="
        f"{datasource_health.get('initial_delay_seconds', 5)}",
        f"DATASOURCE_HEALTH_CHECK_TIMEOUT_SECONDS={datasource_health.get('timeout_seconds', 3)}",
        f"CLICKHOUSE_SCHEME={cfg['clickhouse'].get('scheme', 'http')}",
        f"CLICKHOUSE_HOST={cfg['clickhouse']['host']}",
        f"CLICKHOUSE_PORT={cfg['clickhouse']['port']}",
        f"CLICKHOUSE_DATABASE={cfg['clickhouse']['database']}",
        f"CLICKHOUSE_TIMEOUT_SECONDS={cfg['clickhouse'].get('timeout_seconds', 5)}",
        f"AUTH_BASE_URL={cfg['auth']['base_url']}",
        f"SCENE_MAP_AUTH_PROVIDER={cfg.get('auth', {}).get('provider', 'mock')}",
        f"SESSION_COOKIE_NAME={cfg.get('session', {}).get('cookie_name', 'scene_map_session')}",
    ]
    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    legacy_env_path = GENERATED_DIR / f"{mode}.env"
    if legacy_env_path.exists():
        legacy_env_path.unlink()
    return env_path


def merged_env(mode: str) -> dict[str, str]:
    env = os.environ.copy()
    env.pop("VIRTUAL_ENV", None)
    env_path = render_env(mode)
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        if not raw or raw.startswith("#") or "=" not in raw:
            continue
        key, value = raw.split("=", 1)
        env[key] = value
    return env
