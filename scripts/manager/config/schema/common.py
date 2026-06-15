from __future__ import annotations

from pydantic import ValidationError


def raise_config_error(source: str, exc: ValidationError) -> None:
    lines = [f"{source} 配置校验失败:"]
    for error in exc.errors():
        loc = ".".join(str(item) for item in error["loc"])
        message = error["msg"]
        lines.append(f"- {loc}: {message}" if loc else f"- {message}")
    raise SystemExit("\n".join(lines)) from exc
