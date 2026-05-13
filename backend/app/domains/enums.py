from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


@dataclass(frozen=True)
class EnumOption:
    value: str
    label: str


class ProjectStatus(StrEnum):
    ENABLED = "enabled"
    DISABLED = "disabled"


PROJECT_STATUS_OPTIONS = (
    EnumOption(ProjectStatus.ENABLED.value, "启用"),
    EnumOption(ProjectStatus.DISABLED.value, "停用"),
)

PROJECT_STATUS_LABELS = {item.value: item.label for item in PROJECT_STATUS_OPTIONS}
