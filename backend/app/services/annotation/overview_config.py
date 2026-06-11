from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domains.project_display import default_display_modules, infer_positive_result_codes
from app.models.projects import (
    AnnotationResultOption,
    ProjectCoverageCondition,
    ProjectDataDisplayConfig,
)


def result_options(db: Session, project_id: int) -> list[AnnotationResultOption]:
    return list(
        db.scalars(
            select(AnnotationResultOption)
            .where(
                AnnotationResultOption.project_id == project_id,
                AnnotationResultOption.is_deleted.is_(False),
            )
            .order_by(
                AnnotationResultOption.sort_order.asc(),
                AnnotationResultOption.id.asc(),
            )
        ).all()
    )


def display_config(db: Session, project_id: int) -> ProjectDataDisplayConfig | None:
    return db.scalar(
        select(ProjectDataDisplayConfig).where(ProjectDataDisplayConfig.project_id == project_id)
    )


def coverage_conditions(db: Session, project_id: int) -> list[ProjectCoverageCondition]:
    return list(
        db.scalars(
            select(ProjectCoverageCondition)
            .where(ProjectCoverageCondition.project_id == project_id)
            .order_by(
                ProjectCoverageCondition.sort_order.asc(),
                ProjectCoverageCondition.id.asc(),
            )
        ).all()
    )


def display_modules(config: ProjectDataDisplayConfig | None) -> list[str]:
    modules = list(config.display_modules or []) if config else []
    return modules or default_display_modules()


def positive_result_codes(
    config: ProjectDataDisplayConfig | None,
    options: list[AnnotationResultOption],
) -> set[str]:
    valid_codes = {item.result_code for item in options}
    configured = [
        str(item or "").strip()
        for item in (list(config.positive_result_codes or []) if config else [])
        if str(item or "").strip()
    ]
    positive_codes = [item for item in configured if item in valid_codes]
    if not positive_codes:
        positive_codes = infer_positive_result_codes(options)
    return set(positive_codes)
