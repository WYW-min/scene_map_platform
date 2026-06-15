from __future__ import annotations

import re

_DURATION_PATTERN = re.compile(r"^(?P<number>[1-9]\d*)(?P<unit>S|M|H|D|W|m|Y)$")
_DURATION_UNIT_SECONDS = {
    "S": 1,
    "M": 60,
    "H": 60 * 60,
    "D": 24 * 60 * 60,
    "W": 7 * 24 * 60 * 60,
    "m": 30 * 24 * 60 * 60,
    "Y": 365 * 24 * 60 * 60,
}


def _duration_seconds(value: object, *, field_name: str) -> int:
    if isinstance(value, bool):
        raise ValueError(f"{field_name} 格式不正确：{value}")
    if isinstance(value, int | float):
        if value <= 0:
            raise ValueError(f"{field_name} 必须大于 0")
        return int(value)
    raw = str(value or "").strip()
    matched = _DURATION_PATTERN.match(raw)
    if matched is None:
        raise ValueError(f"{field_name} 格式不正确：{value}，请使用 30S、10M、1H、7D、2W、1m 或 1Y")
    return int(matched.group("number")) * _DURATION_UNIT_SECONDS[matched.group("unit")]


def _nginx_client_max_body_size(value: object) -> str:
    raw = str(value or "10M").strip().upper()
    units = (
        ("GB", "g"),
        ("G", "g"),
        ("MB", "m"),
        ("M", "m"),
        ("KB", "k"),
        ("K", "k"),
        ("B", ""),
    )
    for suffix, nginx_suffix in units:
        if raw.endswith(suffix):
            number = raw[: -len(suffix)].strip()
            break
    else:
        number = raw
        nginx_suffix = ""
    if not number.isdigit() or int(number) <= 0:
        raise ValueError(f"gateway 上传大小配置格式不正确：{value}")
    return f"{int(number)}{nginx_suffix}"
