from __future__ import annotations

import base64
import hmac
import hashlib
from pathlib import Path

import pytest

from app.adapters.config import get_config_provider
from app.adapters.config.implements.local import LocalConfigProvider
from app.adapters.config.implements.nacos import NacosBootstrap, NacosConfigProvider


def test_local_config_provider_loads_toml(tmp_path: Path) -> None:
    path = tmp_path / "backend.toml"
    path.write_text(
        """
        [auth]
        provider = "mock"

        [datasource]
        provider = "static"
        """,
        encoding="utf-8",
    )

    provider = LocalConfigProvider(path)

    assert provider.load()["auth"]["provider"] == "mock"
    assert not hasattr(provider, "health_check")


@pytest.mark.parametrize(
    ("filename", "config_format", "content"),
    [
        ("backend.json", "json", '{"auth": {"provider": "mock"}}'),
        ("backend.yaml", "yaml", "auth:\n  provider: mock\n"),
    ],
)
def test_local_config_provider_loads_json_and_yaml(
    tmp_path: Path,
    filename: str,
    config_format: str,
    content: str,
) -> None:
    path = tmp_path / filename
    path.write_text(content, encoding="utf-8")

    provider = LocalConfigProvider(path, config_format=config_format)

    assert provider.load()["auth"]["provider"] == "mock"


def test_config_provider_factory_uses_local_bootstrap(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    path = tmp_path / "backend.toml"
    path.write_text('[auth]\nprovider = "mock"\n', encoding="utf-8")
    monkeypatch.setenv("SCENE_MAP_CONFIG_PROVIDER", "local")
    monkeypatch.setenv("SCENE_MAP_BACKEND_CONFIG_FORMAT", "toml")
    monkeypatch.setenv("SCENE_MAP_LOCAL_CONFIG_PATH", str(path))
    get_config_provider.cache_clear()

    provider = get_config_provider()

    assert isinstance(provider, LocalConfigProvider)
    assert provider.load()["auth"]["provider"] == "mock"
    get_config_provider.cache_clear()


def test_config_provider_factory_uses_config_format(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    path = tmp_path / "backend.yaml"
    path.write_text("auth:\n  provider: mock\n", encoding="utf-8")
    monkeypatch.setenv("SCENE_MAP_CONFIG_PROVIDER", "local")
    monkeypatch.setenv("SCENE_MAP_BACKEND_CONFIG_FORMAT", "yaml")
    monkeypatch.setenv("SCENE_MAP_LOCAL_CONFIG_PATH", str(path))
    get_config_provider.cache_clear()

    provider = get_config_provider()

    assert isinstance(provider, LocalConfigProvider)
    assert provider.load()["auth"]["provider"] == "mock"
    get_config_provider.cache_clear()


def test_config_provider_factory_detects_generated_yaml_without_bootstrap(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    generated = tmp_path / ".generated"
    generated.mkdir()
    path = generated / "backend.yaml"
    path.write_text("auth:\n  provider: mock\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("SCENE_MAP_CONFIG_PROVIDER", raising=False)
    monkeypatch.delenv("SCENE_MAP_BACKEND_CONFIG_FORMAT", raising=False)
    monkeypatch.delenv("SCENE_MAP_LOCAL_CONFIG_PATH", raising=False)
    get_config_provider.cache_clear()

    provider = get_config_provider()

    assert isinstance(provider, LocalConfigProvider)
    assert provider.load()["auth"]["provider"] == "mock"
    get_config_provider.cache_clear()


def test_nacos_bootstrap_rejects_mixed_auth_modes() -> None:
    with pytest.raises(ValueError):
        NacosBootstrap(
            server_addr="127.0.0.1:8848",
            namespace="ns",
            group="DEFAULT_GROUP",
            data_id="backend",
            username="nacos",
            password="nacos",
            access_key="ak",
            secret_key="sk",
        )


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"server_addr": ""}, "server_addr"),
        ({"username": "nacos"}, "username and password"),
        ({"password": "nacos"}, "username and password"),
        ({"access_key": "ak"}, "access key and secret key"),
        ({"secret_key": "sk"}, "access key and secret key"),
    ],
)
def test_nacos_bootstrap_rejects_incomplete_config(kwargs: dict[str, str], message: str) -> None:
    values = {
        "server_addr": "127.0.0.1:8848",
        "namespace": "ns",
        "group": "DEFAULT_GROUP",
        "data_id": "backend",
    }
    values.update(kwargs)
    with pytest.raises(ValueError, match=message):
        NacosBootstrap(**values)


def test_nacos_access_key_headers_use_aliyun_signature(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.adapters.config.implements.nacos.time.time", lambda: 1234.567)
    bootstrap = NacosBootstrap(
        server_addr="127.0.0.1:8848",
        namespace="namespace-id",
        group="DEFAULT_GROUP",
        data_id="backend",
        access_key="ak",
        secret_key="sk",
    )
    provider = NacosConfigProvider(bootstrap)

    headers = provider._access_key_headers()

    timestamp = "1234567"
    expected = base64.b64encode(
        hmac.new(
            b"sk",
            f"namespace-idDEFAULT_GROUP{timestamp}".encode("utf-8"),
            hashlib.sha1,
        ).digest()
    ).decode("utf-8")
    assert headers == {
        "Spas-AccessKey": "ak",
        "timeStamp": timestamp,
        "Spas-Signature": expected,
    }


def test_nacos_config_provider_parses_yaml(monkeypatch: pytest.MonkeyPatch) -> None:
    bootstrap = NacosBootstrap(
        server_addr="127.0.0.1:8848",
        namespace="namespace-id",
        group="DEFAULT_GROUP",
        data_id="backend.yaml",
    )
    provider = NacosConfigProvider(bootstrap, config_format="yaml")
    monkeypatch.setattr(provider, "_get_config_text", lambda: "auth:\n  provider: unified\n")

    assert provider.load()["auth"]["provider"] == "unified"
