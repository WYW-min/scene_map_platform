from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal


@dataclass(frozen=True)
class DependencyHealthResult:
    name: str
    provider: str
    status: Literal["healthy", "unhealthy"]
    latency_ms: float
    checked_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    message: str = ""
    details: dict[str, Any] = field(default_factory=dict)
    required: bool = True

    @property
    def healthy(self) -> bool:
        return self.status == "healthy"

    @property
    def detail(self) -> dict[str, Any]:
        return self.details

    def to_public_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["checked_at"] = self.checked_at.isoformat()
        return data

    def to_log_extra(self) -> dict[str, Any]:
        return self.to_public_dict()


def summarize_dependency_health_results(results: list[DependencyHealthResult]) -> dict[str, Any]:
    failed = [item for item in results if not item.healthy]
    failed_dependencies = [f"{item.name}({item.provider})" for item in failed]
    return {
        "total_dependencies": len(results),
        "successful_dependencies": len(results) - len(failed),
        "failed_dependencies": failed_dependencies,
        "failed_dependency_count": len(failed),
    }
