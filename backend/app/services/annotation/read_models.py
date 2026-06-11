from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domains.projects import clean_field_display_name
from app.domains.enums import (
    ANNOTATION_BATCH_STATUS_LABELS,
    ANNOTATION_TASK_STATUS_LABELS,
    AnnotationConditionType,
    AnnotationQualityResult,
    AnnotationTaskStatus,
)
from app.models.annotation import (
    AnnotationBatch,
    AnnotationBatchCondition,
    AnnotationQualitySnapshot,
    AnnotationTaskResult,
    AnnotationTask,
)
from app.models.projects import AnnotationItem, AnnotationResultOption, Project, ProjectDisplayField
from app.schemas.annotation import (
    AnnotationBatchListItem,
    AnnotationCondition,
    AnnotationTaskListItem,
)
from app.services.annotation.types import PASS_RESULT_CODES


class AnnotationReadModels:
    def __init__(self, db: Session) -> None:
        self.db = db

    def to_batch_list_item(
        self,
        batch: AnnotationBatch,
        project: Project,
        *,
        actor_user_id: str | None = None,
    ) -> AnnotationBatchListItem:
        summary = self.task_summary(batch.id)
        total = summary["total"]
        annotated = summary["annotated"]
        my_summary = (
            self.task_summary(batch.id, handler_id=actor_user_id)
            if actor_user_id
            else {"total": 0, "annotated": 0, "unannotated": 0}
        )
        sample_conditions = self.sample_conditions(batch.id, project.id)
        reject_count, latest_reject_reason = self.reject_summary(batch.id)
        return AnnotationBatchListItem(
            id=batch.id,
            batch_code=batch.batch_code,
            batch_name=batch.batch_name,
            project_id=project.id,
            project_code=project.project_code,
            project_name=project.project_name,
            description=batch.description,
            status=batch.status,
            status_label=ANNOTATION_BATCH_STATUS_LABELS.get(batch.status, batch.status),
            task_total=total,
            annotated_count=annotated,
            progress=round(rate(annotated, total)),
            my_task_total=my_summary["total"],
            my_annotated_count=my_summary["annotated"],
            my_progress=round(rate(my_summary["annotated"], my_summary["total"])),
            reject_count=reject_count,
            latest_reject_reason=latest_reject_reason,
            annotator_count=self.annotator_count(batch.id),
            sample_condition_count=len(sample_conditions),
            sample_conditions=sample_conditions,
            created_by_id=batch.created_by_id,
            created_by=batch.created_by,
            created_at=batch.created_at,
            updated_by_id=batch.updated_by_id,
            updated_by=batch.updated_by,
            updated_at=batch.updated_at,
            published_at=batch.published_at,
            completed_at=batch.completed_at,
            quality_completed_at=batch.quality_completed_at,
            closed_at=batch.closed_at,
        )

    def reject_summary(self, batch_id: int) -> tuple[int, str]:
        filters = (
            AnnotationQualitySnapshot.batch_id == batch_id,
            AnnotationQualitySnapshot.quality_result == AnnotationQualityResult.REJECTED.value,
        )
        reject_count = int(
            self.db.scalar(
                select(func.count()).select_from(AnnotationQualitySnapshot).where(*filters)
            )
            or 0
        )
        latest_reason = (
            self.db.scalar(
                select(AnnotationQualitySnapshot.remark)
                .where(*filters)
                .order_by(AnnotationQualitySnapshot.id.desc())
                .limit(1)
            )
            or ""
        )
        return reject_count, latest_reason

    def to_batch_ranking(self, batch: AnnotationBatch, project: Project) -> dict[str, Any]:
        item = self.to_batch_list_item(batch, project)
        return {
            "batch_id": item.id,
            "batch_code": item.batch_code,
            "batch_name": item.batch_name,
            "accuracy": self.batch_accuracy(batch.id),
            "progress": item.progress,
            "task_total": item.task_total,
        }

    def to_condition(
        self,
        item: AnnotationBatchCondition,
        field_labels: dict[str, str] | None = None,
    ) -> AnnotationCondition:
        return AnnotationCondition(
            id=item.id,
            source_field_name=item.source_field_name,
            field_label=(field_labels or {}).get(item.source_field_name, item.source_field_name),
            field_type=item.field_type,
            operator=item.operator,
            filter_value=item.filter_value,
            filter_value_end=item.filter_value_end,
            logic_relation=item.logic_relation,
            sort_order=item.sort_order,
        )

    def sample_conditions(self, batch_id: int, project_id: int) -> list[AnnotationCondition]:
        field_labels = self.condition_field_labels(project_id)
        rows = self.db.scalars(
            select(AnnotationBatchCondition)
            .where(
                AnnotationBatchCondition.batch_id == batch_id,
                AnnotationBatchCondition.condition_type == AnnotationConditionType.SAMPLE.value,
            )
            .order_by(AnnotationBatchCondition.sort_order.asc(), AnnotationBatchCondition.id.asc())
        ).all()
        return [self.to_condition(item, field_labels) for item in rows]

    def condition_field_labels(self, project_id: int) -> dict[str, str]:
        fields = self.db.scalars(
            select(ProjectDisplayField)
            .where(
                ProjectDisplayField.project_id == project_id,
                ProjectDisplayField.is_deleted.is_(False),
            )
            .order_by(ProjectDisplayField.sort_order.asc(), ProjectDisplayField.id.asc())
        ).all()
        return {
            item.source_field_name: clean_field_display_name(
                item.display_alias, item.source_field_name
            )
            for item in fields
        }

    def annotator_count(self, batch_id: int) -> int:
        return int(
            self.db.scalar(
                select(func.count(func.distinct(AnnotationTask.current_handler_id))).where(
                    AnnotationTask.batch_id == batch_id,
                    AnnotationTask.is_deleted.is_(False),
                    AnnotationTask.current_handler_id != "",
                )
            )
            or 0
        )

    def to_task_list_item(self, task: AnnotationTask, row_index: int) -> AnnotationTaskListItem:
        return AnnotationTaskListItem(
            id=task.id,
            task_code=task.task_code,
            row_index=row_index,
            current_handler_id=task.current_handler_id,
            current_handler=task.current_handler,
            status=task.status,
            status_label=ANNOTATION_TASK_STATUS_LABELS.get(task.status, task.status),
            task_version=task.task_version,
            sample_snapshot=task.sample_snapshot,
            prediction_result=task.prediction_result,
            prediction_method=task.prediction_method,
        )

    def task_summary(self, batch_id: int, *, handler_id: str | None = None) -> dict[str, int]:
        filters = [
            AnnotationTask.batch_id == batch_id,
            AnnotationTask.is_deleted.is_(False),
        ]
        if handler_id:
            filters.append(AnnotationTask.current_handler_id == handler_id)
        total = int(
            self.db.scalar(select(func.count()).select_from(AnnotationTask).where(*filters)) or 0
        )
        annotated = int(
            self.db.scalar(
                select(func.count())
                .select_from(AnnotationTask)
                .where(
                    *filters,
                    AnnotationTask.status == AnnotationTaskStatus.ANNOTATED.value,
                )
            )
            or 0
        )
        rejected = int(
            self.db.scalar(
                select(func.count())
                .select_from(AnnotationTask)
                .where(
                    *filters,
                    AnnotationTask.status == AnnotationTaskStatus.REJECTED.value,
                )
            )
            or 0
        )
        unannotated = int(
            self.db.scalar(
                select(func.count())
                .select_from(AnnotationTask)
                .where(
                    *filters,
                    AnnotationTask.status == AnnotationTaskStatus.UNANNOTATED.value,
                )
            )
            or 0
        )
        return {
            "total": total,
            "annotated": annotated,
            "unannotated": unannotated,
            "rejected": rejected,
        }

    def display_field_dicts(self, project_id: int) -> list[dict[str, Any]]:
        return [
            {
                "id": item.id,
                "source_field_name": item.source_field_name,
                "field_type": item.field_type,
                "display_alias": clean_field_display_name(
                    item.display_alias, item.source_field_name
                ),
                "sort_order": item.sort_order,
            }
            for item in self.db.scalars(
                select(ProjectDisplayField)
                .where(
                    ProjectDisplayField.project_id == project_id,
                    ProjectDisplayField.is_deleted.is_(False),
                )
                .order_by(ProjectDisplayField.sort_order.asc(), ProjectDisplayField.id.asc())
            ).all()
        ]

    def annotation_item_dicts(self, project_id: int) -> list[dict[str, Any]]:
        return [
            {
                "id": item.id,
                "source_field_name": item.source_field_name,
                "field_type": item.field_type,
                "item_alias": item.item_alias,
                "sort_order": item.sort_order,
            }
            for item in self.db.scalars(
                select(AnnotationItem)
                .where(
                    AnnotationItem.project_id == project_id, AnnotationItem.is_deleted.is_(False)
                )
                .order_by(AnnotationItem.sort_order.asc(), AnnotationItem.id.asc())
            ).all()
        ]

    def result_option_dicts(self, project_id: int) -> list[dict[str, Any]]:
        return [
            {
                "id": item.id,
                "result_name": item.result_name,
                "result_code": item.result_code,
                "sort_order": item.sort_order,
            }
            for item in self.db.scalars(
                select(AnnotationResultOption)
                .where(
                    AnnotationResultOption.project_id == project_id,
                    AnnotationResultOption.is_deleted.is_(False),
                )
                .order_by(AnnotationResultOption.sort_order.asc(), AnnotationResultOption.id.asc())
            ).all()
        ]

    def current_records(self, task_id: int) -> list[AnnotationTaskResult]:
        return list(
            self.db.scalars(
                select(AnnotationTaskResult)
                .where(
                    AnnotationTaskResult.task_id == task_id,
                    AnnotationTaskResult.is_current.is_(True),
                )
                .order_by(AnnotationTaskResult.id.asc())
            ).all()
        )

    def current_records_by_task(self, task_ids: list[int]) -> dict[int, AnnotationTaskResult]:
        if not task_ids:
            return {}
        records = list(
            self.db.scalars(
                select(AnnotationTaskResult)
                .where(
                    AnnotationTaskResult.task_id.in_(task_ids),
                    AnnotationTaskResult.is_current.is_(True),
                )
                .order_by(AnnotationTaskResult.id.asc())
            ).all()
        )
        result: dict[int, AnnotationTaskResult] = {}
        for record in records:
            result.setdefault(record.task_id, record)
        return result

    def current_record_lists_by_task(
        self, task_ids: list[int]
    ) -> dict[int, list[AnnotationTaskResult]]:
        if not task_ids:
            return {}
        records = list(
            self.db.scalars(
                select(AnnotationTaskResult)
                .where(
                    AnnotationTaskResult.task_id.in_(task_ids),
                    AnnotationTaskResult.is_current.is_(True),
                )
                .order_by(AnnotationTaskResult.task_id.asc(), AnnotationTaskResult.id.asc())
            ).all()
        )
        result: dict[int, list[AnnotationTaskResult]] = {}
        for record in records:
            result.setdefault(record.task_id, []).append(record)
        return result

    def record_to_dict(self, record: AnnotationTaskResult) -> dict[str, Any]:
        return {
            "id": record.id,
            "annotation_item_id": record.item_id,
            "result_option_id": record.result_option_id,
            "result_code": record.result_code,
            "result_name": record.result_name,
            "annotated_by_id": record.annotated_by_id,
            "annotated_by": record.annotated_by,
            "annotated_at": record.annotated_at,
            "remark": record.remark,
        }

    def batch_accuracy(self, batch_id: int) -> float:
        tasks = list(
            self.db.scalars(
                select(AnnotationTask)
                .where(AnnotationTask.batch_id == batch_id, AnnotationTask.is_deleted.is_(False))
                .order_by(AnnotationTask.id.asc())
            ).all()
        )
        records = self.current_records_by_task([item.id for item in tasks])
        return rate(sum(1 for item in tasks if is_pass_record(records.get(item.id))), len(tasks))


def is_pass_record(record: AnnotationTaskResult | None) -> bool:
    if record is None:
        return False
    return (
        record.result_code.strip().casefold() in PASS_RESULT_CODES or record.result_name == "通过"
    )


def rate(numerator: int, denominator: int) -> float:
    if denominator <= 0:
        return 0.0
    return round(numerator * 100 / denominator, 2)
