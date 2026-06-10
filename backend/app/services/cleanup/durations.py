from __future__ import annotations

import re

_DURATION_PATTERN = re.compile(r"^(?P<number>[1-9]\d*)(?P<unit>S|M|H|D|W|m|Y)$")
_UNIT_SECONDS = {
    "S": 1,
    "M": 60,
    "H": 60 * 60,
    "D": 24 * 60 * 60,
    "W": 7 * 24 * 60 * 60,
    "m": 30 * 24 * 60 * 60,
    "Y": 365 * 24 * 60 * 60,
}


def parse_duration_seconds(value: str | int, *, field_name: str = "duration") -> int:
    if isinstance(value, int):
        if value <= 0:
            raise ValueError(f"{field_name} 必须大于 0")
        return value
    raw = str(value or "").strip()
    matched = _DURATION_PATTERN.match(raw)
    if matched is None:
        raise ValueError(
            f"{field_name} 格式不正确：{value}，请使用 30S、10M、1H、7D、2W、1m 或 1Y"
        )
    return int(matched.group("number")) * _UNIT_SECONDS[matched.group("unit")]


__all__ = ["parse_duration_seconds"]
