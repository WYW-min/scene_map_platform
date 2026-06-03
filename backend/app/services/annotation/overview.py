from __future__ import annotations

from collections import defaultdict
from typing import Any

from sqlalchemy import select

from app.domains.enums import ANNOTATION_BATCH_STATUS_LABELS, AnnotationQualityDecision, AnnotationTaskStatus
from app.models.annotation import AnnotationBatch, AnnotationQualitySnapshot, AnnotationTask, AnnotationTaskResult
from app.schemas.annotation import AnnotationOverview, AnnotationOverviewMetric, AnnotationOverviewMyMetric
from app.services.annotation.context import AnnotationContext
from app.services.annotation.read_models import is_pass_record, rate
from app.services.annotation.types import INVALID_PREDICTION_VALUES
from app.services.project import ProjectActor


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
                ).order_by(AnnotationBatch.created_at.desc(), AnnotationBatch.id.desc())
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
        current_record_lists = self.ctx.read.current_record_lists_by_task([item.id for item in tasks])
        annotation_items = self.ctx.read.annotation_item_dicts(project.id)
        annotation_item_ids = [int(item["id"]) for item in annotation_items]
        total = len(tasks)
        annotated = sum(1 for item in tasks if item.status == AnnotationTaskStatus.ANNOTATED.value)
        pass_count = sum(
            1
            for item in tasks
            if _is_task_pass(current_record_lists.get(item.id, []), annotation_item_ids)
        )
        effective = sum(1 for item in tasks if _is_effective_prediction(item.prediction_result))
        model_tasks = [item for item in tasks if item.prediction_method == "模型"]
        rule_tasks = [item for item in tasks if item.prediction_method == "规则"]
        my_tasks = [item for item in tasks if item.current_handler_id == actor.user_id]
        metrics = AnnotationOverviewMetric(
            total_tasks=total,
            annotated_tasks=annotated,
            annotation_completion_rate=rate(annotated, total),
            recognition_accuracy=rate(pass_count, total),
            prediction_effective_rate=rate(effective, total),
            model_accuracy=rate(
                sum(
                    1
                    for item in model_tasks
                    if _is_task_pass(current_record_lists.get(item.id, []), annotation_item_ids)
                ),
                len(model_tasks),
            ),
            rule_accuracy=rate(
                sum(
                    1
                    for item in rule_tasks
                    if _is_task_pass(current_record_lists.get(item.id, []), annotation_item_ids)
                ),
                len(rule_tasks),
            ),
        )
        display_field_labels = self.ctx.read.condition_field_labels(project.id)
        group_field_name = project.overview_group_field_name.strip()
        quality_snapshots = latest_quality_snapshots(batches, self.ctx.db)
        return AnnotationOverview(
            metrics=metrics,
            my_metrics=_my_metrics(my_tasks, quality_snapshots, actor.user_id),
            annotated_distribution={"annotated": annotated, "unannotated": max(total - annotated, 0)},
            batch_rankings=_batch_rankings(
                batches,
                tasks,
                current_record_lists,
                annotation_item_ids,
                group_field_name,
            ),
            group_field_name=group_field_name,
            group_field_label=display_field_labels.get(group_field_name, group_field_name),
            group_accuracy=_group_accuracy(
                tasks,
                current_record_lists,
                annotation_item_ids,
                group_field_name,
            ),
            annotation_item_accuracy_by_batch=_annotation_item_accuracy_by_batch(
                batches,
                tasks,
                current_record_lists,
                annotation_items,
            ),
            category_accuracy=_category_accuracy(tasks, current_record_lists, annotation_item_ids),
            my_task_batches=_my_task_batches(
                batches,
                tasks,
                actor.user_id,
                quality_snapshots,
            ),
            my_tasks=[
                self.ctx.read.to_batch_list_item(batch, project, actor_user_id=actor.user_id)
                for batch in batches
                if any(task.batch_id == batch.id and task.current_handler_id == actor.user_id for task in tasks)
            ],
        )


def _is_task_pass(records: list[AnnotationTaskResult], annotation_item_ids: list[int]) -> bool:
    if not records or not annotation_item_ids:
        return False
    record_by_item_id = {record.item_id: record for record in records}
    return all(is_pass_record(record_by_item_id.get(item_id)) for item_id in annotation_item_ids)


def _batch_rankings(
    batches: list[AnnotationBatch],
    tasks: list[AnnotationTask],
    records: dict[int, list[AnnotationTaskResult]],
    annotation_item_ids: list[int],
    group_field_name: str,
) -> list[dict[str, Any]]:
    tasks_by_batch = _tasks_by_batch(tasks)
    result = []
    for batch in batches:
        items = tasks_by_batch.get(batch.id, [])
        annotated = sum(1 for item in items if item.status == AnnotationTaskStatus.ANNOTATED.value)
        passed = sum(
            1 for item in items if _is_task_pass(records.get(item.id, []), annotation_item_ids)
        )
        result.append(
            {
                "batch_id": batch.id,
                "batch_code": batch.batch_code,
                "batch_name": batch.batch_name,
                "accuracy": rate(passed, len(items)),
                "coverage": rate(annotated, len(items)),
                "progress": round(rate(annotated, len(items))),
                "task_total": len(items),
                "annotated_count": annotated,
                "pass_count": passed,
                "group_accuracy": _group_accuracy(
                    items,
                    records,
                    annotation_item_ids,
                    group_field_name,
                ),
            }
        )
    return sorted(result, key=lambda item: (item["accuracy"], item["coverage"], item["task_total"]), reverse=True)


def _group_accuracy(
    tasks: list[AnnotationTask],
    records: dict[int, list[AnnotationTaskResult]],
    annotation_item_ids: list[int],
    group_field_name: str,
) -> list[dict[str, Any]]:
    if not group_field_name:
        return []
    grouped: dict[str, list[AnnotationTask]] = defaultdict(list)
    for task in tasks:
        group_value = _snapshot_text(task.sample_snapshot.get(group_field_name))
        grouped[group_value or "未填写"].append(task)
    result = []
    for group_value, items in grouped.items():
        passed = sum(
            1 for item in items if _is_task_pass(records.get(item.id, []), annotation_item_ids)
        )
        result.append(
            {
                "group_value": group_value,
                "total": len(items),
                "passed": passed,
                "accuracy": rate(passed, len(items)),
            }
        )
    return sorted(result, key=lambda item: (item["accuracy"], item["total"]), reverse=True)


def _annotation_item_accuracy_by_batch(
    batches: list[AnnotationBatch],
    tasks: list[AnnotationTask],
    records: dict[int, list[AnnotationTaskResult]],
    annotation_items: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    tasks_by_batch = _tasks_by_batch(tasks)
    result = []
    for batch in batches:
        items = tasks_by_batch.get(batch.id, [])
        item_metrics = []
        for annotation_item in annotation_items:
            item_id = int(annotation_item["id"])
            passed = sum(
                1
                for task in items
                if is_pass_record(_record_for_item(records.get(task.id, []), item_id))
            )
            item_metrics.append(
                {
                    "item_id": item_id,
                    "source_field_name": annotation_item["source_field_name"],
                    "item_label": annotation_item["item_alias"],
                    "total": len(items),
                    "passed": passed,
                    "accuracy": rate(passed, len(items)),
                }
            )
        result.append(
            {
                "batch_id": batch.id,
                "batch_code": batch.batch_code,
                "batch_name": batch.batch_name,
                "items": item_metrics,
            }
        )
    return result


def _category_accuracy(
    tasks: list[AnnotationTask],
    records: dict[int, list[AnnotationTaskResult]],
    annotation_item_ids: list[int],
) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str], list[AnnotationTask]] = {}
    for task in tasks:
        grouped.setdefault((task.predicted_level_2, task.predicted_level_3), []).append(task)
    result = []
    for (level2, level3), items in grouped.items():
        passed = sum(
            1 for item in items if _is_task_pass(records.get(item.id, []), annotation_item_ids)
        )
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


def _my_metrics(
    tasks: list[AnnotationTask],
    snapshots_by_batch: dict[int, AnnotationQualitySnapshot],
    actor_user_id: str,
) -> AnnotationOverviewMyMetric:
    assigned = len(tasks)
    annotated = sum(1 for item in tasks if item.status == AnnotationTaskStatus.ANNOTATED.value)
    return AnnotationOverviewMyMetric(
        assigned_tasks=assigned,
        annotated_tasks=annotated,
        pending_tasks=max(assigned - annotated, 0),
        completion_rate=rate(annotated, assigned),
        quality_pass_rate=_quality_pass_rate_for_actor(snapshots_by_batch.values(), actor_user_id),
    )


def _my_task_batches(
    batches: list[AnnotationBatch],
    tasks: list[AnnotationTask],
    actor_user_id: str,
    snapshots_by_batch: dict[int, AnnotationQualitySnapshot],
) -> list[dict[str, Any]]:
    tasks_by_batch = _tasks_by_batch(tasks)
    result = []
    for index, batch in enumerate(batches, start=1):
        my_items = [item for item in tasks_by_batch.get(batch.id, []) if item.current_handler_id == actor_user_id]
        if not my_items:
            continue
        annotated = sum(1 for item in my_items if item.status == AnnotationTaskStatus.ANNOTATED.value)
        snapshot = snapshots_by_batch.get(batch.id)
        result.append(
            {
                "index": index,
                "batch_id": batch.id,
                "batch_code": batch.batch_code,
                "batch_name": batch.batch_name,
                "created_by": batch.created_by,
                "created_at": batch.created_at,
                "assigned_count": len(my_items),
                "annotated_count": annotated,
                "status": batch.status,
                "status_label": ANNOTATION_BATCH_STATUS_LABELS.get(batch.status, batch.status),
                "completion_rate": rate(annotated, len(my_items)),
                "quality_pass_rate": snapshot.pass_rate if snapshot else None,
            }
        )
    return result


def latest_quality_snapshots(batches: list[AnnotationBatch], db: Any) -> dict[int, AnnotationQualitySnapshot]:
    if not batches:
        return {}
    batch_ids = [item.id for item in batches]
    snapshots = list(
        db.scalars(
            select(AnnotationQualitySnapshot)
            .where(AnnotationQualitySnapshot.batch_id.in_(batch_ids))
            .order_by(AnnotationQualitySnapshot.batch_id.asc(), AnnotationQualitySnapshot.id.desc())
        ).all()
    )
    result: dict[int, AnnotationQualitySnapshot] = {}
    for snapshot in snapshots:
        result.setdefault(snapshot.batch_id, snapshot)
    return result


def _quality_pass_rate_for_actor(
    snapshots: Any,
    actor_user_id: str,
) -> float | None:
    reviewed = 0
    passed = 0
    for snapshot in snapshots:
        for item in snapshot.items or []:
            decision = str(item.get("quality_decision") or "")
            if decision not in {AnnotationQualityDecision.PASS.value, AnnotationQualityDecision.FAIL.value}:
                continue
            results = item.get("annotation_results") or []
            if not any(str(result.get("annotated_by_id") or "") == actor_user_id for result in results):
                continue
            reviewed += 1
            if decision == AnnotationQualityDecision.PASS.value:
                passed += 1
    if reviewed == 0:
        return None
    return rate(passed, reviewed)


def _tasks_by_batch(tasks: list[AnnotationTask]) -> dict[int, list[AnnotationTask]]:
    result: dict[int, list[AnnotationTask]] = defaultdict(list)
    for task in tasks:
        result[task.batch_id].append(task)
    return result


def _record_for_item(records: list[AnnotationTaskResult], item_id: int) -> AnnotationTaskResult | None:
    return next((record for record in records if record.item_id == item_id), None)


def _snapshot_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _is_effective_prediction(value: str) -> bool:
    return value.strip().casefold() not in INVALID_PREDICTION_VALUES
