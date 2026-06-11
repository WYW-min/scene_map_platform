from __future__ import annotations

import json
import base64
import hmac
import hashlib
import time
from dataclasses import dataclass
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from app.adapters.config.base import ConfigHealthStatus, ConfigProvider
from app.adapters.interfaces import ExternalDependencyProvider
from app.adapters.config.pure_functions import normalize_config_format, parse_config_text


@dataclass(frozen=True)
class NacosBootstrap:
    server_addr: str
    namespace: str
    group: str
    data_id: str
    username: str = ""
    password: str = ""
    access_key: str = ""
    secret_key: str = ""
    timeout_seconds: float = 5.0

    def __post_init__(self) -> None:
        if not self.server_addr.strip():
            raise ValueError("Nacos server_addr is required")
        if not self.group.strip():
            raise ValueError("Nacos group is required")
        if not self.data_id.strip():
            raise ValueError("Nacos data_id is required")
        has_user_password = bool(self.username or self.password)
        has_access_key = bool(self.access_key or self.secret_key)
        if has_user_password and not (self.username and self.password):
            raise ValueError("Nacos username and password must be configured together")
        if has_access_key and not (self.access_key and self.secret_key):
            raise ValueError("Nacos access key and secret key must be configured together")
        if has_user_password and has_access_key:
            raise ValueError("Nacos username/password and access key auth cannot be mixed")


class NacosConfigProvider(ConfigProvider, ExternalDependencyProvider):
    provider_name = "nacos"

    def __init__(self, bootstrap: NacosBootstrap, config_format: str = "toml") -> None:
        self.bootstrap = bootstrap
        self.config_format = normalize_config_format(config_format)

    def load(self) -> dict:
        content = self._get_config_text()
        return parse_config_text(content, self.config_format)

    def health_check(self, timeout_seconds: float | None = None) -> ConfigHealthStatus:
        start = time.perf_counter()
        try:
            content = self._get_config_text(timeout_seconds=timeout_seconds)
            parse_config_text(content, self.config_format)
        except Exception as exc:
            return ConfigHealthStatus(
                name=self.adapter_type,
                provider=self.provider_name,
                status="unhealthy",
                latency_ms=round((time.perf_counter() - start) * 1000, 2),
                message="Nacos config load failed.",
                details={
                    "server_addr": self.bootstrap.server_addr,
                    "namespace": self.bootstrap.namespace,
                    "group": self.bootstrap.group,
                    "data_id": self.bootstrap.data_id,
                    "config_format": self.config_format,
                    "error_type": type(exc).__name__,
                },
            )
        return ConfigHealthStatus(
            name=self.adapter_type,
            provider=self.provider_name,
            status="healthy",
            latency_ms=round((time.perf_counter() - start) * 1000, 2),
            message="Nacos config loaded.",
            details={
                "server_addr": self.bootstrap.server_addr,
                "namespace": self.bootstrap.namespace,
                "group": self.bootstrap.group,
                "data_id": self.bootstrap.data_id,
                "config_format": self.config_format,
            },
        )

    def _get_config_text(self, timeout_seconds: float | None = None) -> str:
        params = {
            "dataId": self.bootstrap.data_id,
            "group": self.bootstrap.group,
        }
        if self.bootstrap.namespace:
            params["tenant"] = self.bootstrap.namespace
        token = self._access_token(timeout_seconds=timeout_seconds)
        if token:
            params["accessToken"] = token
        url = f"{self._base_url()}/v1/cs/configs?{urlencode(params)}"
        request = Request(url, headers={"Accept": "text/plain", **self._access_key_headers()})
        with urlopen(
            request,
            timeout=timeout_seconds or self.bootstrap.timeout_seconds,
        ) as response:
            return response.read().decode("utf-8")

    def _access_token(self, timeout_seconds: float | None = None) -> str:
        if not self.bootstrap.username or self.bootstrap.access_key:
            return ""
        data = urlencode(
            {"username": self.bootstrap.username, "password": self.bootstrap.password}
        ).encode("utf-8")
        request = Request(
            f"{self._base_url()}/v1/auth/users/login",
            data=data,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        with urlopen(
            request,
            timeout=timeout_seconds or self.bootstrap.timeout_seconds,
        ) as response:
            payload = json.loads(response.read().decode("utf-8"))
        if not isinstance(payload, dict):
            return ""
        return str(payload.get("accessToken") or "")

    def _access_key_headers(self) -> dict[str, str]:
        if not self.bootstrap.access_key:
            return {}
        timestamp = str(int(time.time() * 1000))
        resource = f"{self.bootstrap.namespace}{self.bootstrap.group}{timestamp}"
        digest = hmac.new(
            self.bootstrap.secret_key.encode("utf-8"),
            resource.encode("utf-8"),
            hashlib.sha1,
        ).digest()
        return {
            "Spas-AccessKey": self.bootstrap.access_key,
            "timeStamp": timestamp,
            "Spas-Signature": base64.b64encode(digest).decode("utf-8"),
        }

    def _base_url(self) -> str:
        raw = self.bootstrap.server_addr.strip().rstrip("/")
        if not raw.startswith(("http://", "https://")):
            raw = f"http://{raw}"
        if raw.endswith("/nacos"):
            return raw
        return f"{raw}/nacos"
