from __future__ import annotations

from sqlalchemy import select

from app.domains.enums import AnnotationTaskStatus
from app.models.annotation import AnnotationBatch, AnnotationTask
from app.schemas.annotation import AnnotationOverview, AnnotationOverviewMetric
from app.services.annotation.context import AnnotationContext
from app.services.annotation.read_models import is_pass_record, rate
from app.services.annotation.types import INVALID_PREDICTION_VALUES
from app.services.projects import ProjectActor


class AnnotationOverviewService:
    def __init__(self, ctx: AnnotationContext) -> None:
        self.ctx = ctx

    def overview(self, project_id: int, *, actor: ProjectActor) -> AnnotationOverview:
        project = self.ctx.require_project(project_id)
        batches = list(
            self.ctx.db.scalars(
                select(AnnotationBatch).where(
                    AnnotationBatch.project_id == project.id,
                    AnnotationBatch.is_deleted.is_(False),
                )
            ).all()
        )
        batch_ids = [item.id for item in batches]
        tasks = (
            list(
                self.ctx.db.scalars(
                    select(AnnotationTask).where(
                        AnnotationTask.batch_id.in_(batch_ids),
                        AnnotationTask.is_deleted.is_(False),
                    )
                ).all()
            )
            if batch_ids
            else []
        )
        current_records = self.ctx.read.current_records_by_task([item.id for item in tasks])
        total = len(tasks)
        annotated = sum(1 for item in tasks if item.status == AnnotationTaskStatus.ANNOTATED.value)
        pass_count = sum(1 for item in tasks if is_pass_record(current_records.get(item.id)))
        effective = sum(1 for item in tasks if _is_effective_prediction(item.prediction_result))
        model_tasks = [item for item in tasks if item.prediction_method == "模型"]
        rule_tasks = [item for item in tasks if item.prediction_method == "规则"]
        metrics = AnnotationOverviewMetric(
            total_tasks=total,
            annotated_tasks=annotated,
            annotation_completion_rate=rate(annotated, total),
            recognition_accuracy=rate(pass_count, total),
            prediction_effective_rate=rate(effective, total),
            model_accuracy=rate(
                sum(1 for item in model_tasks if is_pass_record(current_records.get(item.id))),
                len(model_tasks),
            ),
            rule_accuracy=rate(
                sum(1 for item in rule_tasks if is_pass_record(current_records.get(item.id))),
                len(rule_tasks),
            ),
        )
        return AnnotationOverview(
            metrics=metrics,
            annotated_distribution={"annotated": annotated, "unannotated": max(total - annotated, 0)},
            batch_rankings=[self.ctx.read.to_batch_ranking(batch, project) for batch in batches],
            category_accuracy=_category_accuracy(tasks, current_records),
            my_tasks=[
                self.ctx.read.to_batch_list_item(batch, project, actor_user_id=actor.user_id)
                for batch in batches
                if any(task.batch_id == batch.id and task.current_handler_id == actor.user_id for task in tasks)
            ],
        )


def _category_accuracy(tasks: list[AnnotationTask], records: dict[int, object]) -> list[dict]:
    grouped: dict[tuple[str, str], list[AnnotationTask]] = {}
    for task in tasks:
        grouped.setdefault((task.predicted_level_2, task.predicted_level_3), []).append(task)
    result = []
    for (level2, level3), items in grouped.items():
        passed = sum(1 for item in items if is_pass_record(records.get(item.id)))  # type: ignore[arg-type]
        result.append(
            {
                "level_2_name": level2,
                "level_3_name": level3,
                "total": len(items),
                "passed": passed,
                "accuracy": rate(passed, len(items)),
            }
        )
    return sorted(result, key=lambda item: item["accuracy"], reverse=True)


def _is_effective_prediction(value: str) -> bool:
    return value.strip().casefold() not in INVALID_PREDICTION_VALUES
