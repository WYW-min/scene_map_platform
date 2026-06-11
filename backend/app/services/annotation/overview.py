from __future__ import annotations

from sqlalchemy import select

from app.domains.enums import AnnotationTaskStatus
from app.models.annotation import AnnotationBatch, AnnotationTask
from app.schemas.annotation import (
    AnnotationOverview,
    AnnotationOverviewAnnotatedDistribution,
    AnnotationOverviewDisplayConfig,
    AnnotationOverviewMetric,
)
from app.services.annotation.context import AnnotationContext
from app.services.annotation.overview_calculations import (
    annotation_item_accuracy_by_batch,
    batch_completion_rankings,
    batch_recognition_accuracy,
    is_task_pass,
)
from app.services.annotation.overview_config import (
    coverage_conditions,
    display_config,
    display_modules,
    positive_result_codes,
    result_options,
)
from app.services.annotation.overview_personal import (
    latest_quality_snapshots,
    my_metrics,
    my_task_batches,
)
from app.services.annotation.read_models import rate
from app.services.project import ProjectActor


class AnnotationOverviewService:
    def __init__(self, ctx: AnnotationContext) -> None:
        self.ctx = ctx

    def overview(self, project_id: int, *, actor: ProjectActor) -> AnnotationOverview:
        project = self.ctx.require_project(project_id)
        batches = self._list_batches(project.id)
        tasks = self._list_tasks([item.id for item in batches])
        current_record_lists = self.ctx.read.current_record_lists_by_task(
            [item.id for item in tasks]
        )
        annotation_items = self.ctx.read.annotation_item_dicts(project.id)
        annotation_item_ids = [int(item["id"]) for item in annotation_items]
        options = result_options(self.ctx.db, project.id)
        data_display_config = display_config(self.ctx.db, project.id)
        coverage_rule_items = coverage_conditions(self.ctx.db, project.id)
        positive_codes = positive_result_codes(data_display_config, options)
        annotated = sum(1 for item in tasks if item.status == AnnotationTaskStatus.ANNOTATED.value)
        passed = sum(
            1
            for item in tasks
            if is_task_pass(
                current_record_lists.get(item.id, []),
                annotation_item_ids,
                positive_codes,
            )
        )
        quality_snapshots = latest_quality_snapshots(batches, self.ctx.db)
        my_items = [item for item in tasks if item.current_handler_id == actor.user_id]

        return AnnotationOverview(
            metrics=AnnotationOverviewMetric(
                total_tasks=len(tasks),
                annotated_tasks=annotated,
                annotation_completion_rate=rate(annotated, len(tasks)),
                recognition_accuracy=rate(passed, len(tasks)),
            ),
            my_metrics=my_metrics(my_items, quality_snapshots, actor.user_id),
            display_config=AnnotationOverviewDisplayConfig(
                display_modules=display_modules(data_display_config),
                positive_result_codes=sorted(positive_codes),
                coverage_condition_count=len(coverage_rule_items),
            ),
            annotated_distribution=AnnotationOverviewAnnotatedDistribution(
                annotated=annotated,
                unannotated=max(len(tasks) - annotated, 0),
            ),
            batch_completion_rankings=batch_completion_rankings(
                batches,
                tasks,
                current_record_lists,
                coverage_rule_items,
            ),
            batch_recognition_accuracy=batch_recognition_accuracy(
                batches,
                tasks,
                current_record_lists,
                annotation_item_ids,
                positive_codes,
            ),
            annotation_item_accuracy_by_batch=annotation_item_accuracy_by_batch(
                batches,
                tasks,
                current_record_lists,
                annotation_items,
                positive_codes,
            ),
            my_task_batches=my_task_batches(
                batches,
                tasks,
                actor.user_id,
                quality_snapshots,
            ),
        )

    def _list_batches(self, project_id: int) -> list[AnnotationBatch]:
        return list(
            self.ctx.db.scalars(
                select(AnnotationBatch)
                .where(
                    AnnotationBatch.project_id == project_id,
                    AnnotationBatch.is_deleted.is_(False),
                )
                .order_by(AnnotationBatch.created_at.desc(), AnnotationBatch.id.desc())
            ).all()
        )

    def _list_tasks(self, batch_ids: list[int]) -> list[AnnotationTask]:
        if not batch_ids:
            return []
        return list(
            self.ctx.db.scalars(
                select(AnnotationTask).where(
                    AnnotationTask.batch_id.in_(batch_ids),
                    AnnotationTask.is_deleted.is_(False),
                )
            ).all()
        )
