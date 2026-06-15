from __future__ import annotations

from manager.common.constants import BACKEND_CONFIG_FORMATS, ConfigProvider
from manager.config.schema.values import _duration_seconds
from manager.config.source.loader import _startup_config_prefix, startup_config
from manager.config.source.secrets import _secret_env, _secret_line


def _config_provider(cfg: dict) -> str:
    provider = str(startup_config(cfg).get("provider", ConfigProvider.LOCAL.value)).strip().lower()
    providers = tuple(item.value for item in ConfigProvider)
    if provider not in providers:
        prefix = _startup_config_prefix(cfg)
        raise SystemExit(f"Unknown {prefix}.provider: {provider}. Available: {', '.join(providers)}")
    return provider


def backend_config_format(cfg: dict) -> str:
    startup = startup_config(cfg)
    backend = startup.get("backend", {})
    config_format = str(backend.get("format", "toml")).strip().lower()
    if config_format not in BACKEND_CONFIG_FORMATS:
        supported = ", ".join(sorted(BACKEND_CONFIG_FORMATS))
        prefix = _startup_config_prefix(cfg)
        raise SystemExit(
            f"Unknown {prefix}.backend.format: {config_format}. Available: {supported}"
        )
    return config_format


def _nacos_bootstrap_lines(cfg: dict) -> list[str]:
    startup = startup_config(cfg)
    nacos = startup.get("nacos", {})
    config_format = backend_config_format(cfg)
    local_values = _secret_env(cfg)
    prefix = _startup_config_prefix(cfg)
    lines = [
        f"SCENE_MAP_CONFIG_PROVIDER={ConfigProvider.NACOS.value}",
        f"SCENE_MAP_BACKEND_CONFIG_FORMAT={config_format}",
        f"NACOS_SERVER_ADDR={nacos.get('server_addr', '')}",
        f"NACOS_NAMESPACE={nacos.get('namespace', '')}",
        f"NACOS_GROUP={nacos.get('group', 'DEFAULT_GROUP')}",
        f"NACOS_DATA_ID={nacos.get('data_id', 'backend')}",
        "NACOS_TIMEOUT_SECONDS="
        f"{_duration_seconds(nacos.get('timeout', '5S'), field_name=f'{prefix}.nacos.timeout')}",
    ]
    secret_sources = [
        ("NACOS_USERNAME", nacos.get("username_env")),
        ("NACOS_PASSWORD", nacos.get("password_env")),
        ("NACOS_ACCESS_KEY", nacos.get("access_key_env")),
        ("NACOS_SECRET_KEY", nacos.get("secret_key_env")),
    ]
    for target_name, source_name in secret_sources:
        line = _secret_line(target_name, source_name, local_values)
        if line is not None:
            lines.append(line)
    return lines
