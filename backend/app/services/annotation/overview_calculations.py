from __future__ import annotations

from collections import defaultdict
from typing import Any

from app.domains.condition_matching import matches_condition_values
from app.domains.enums import AnnotationTaskStatus
from app.models.annotation import AnnotationBatch, AnnotationTask, AnnotationTaskResult
from app.models.projects import ProjectCoverageCondition
from app.schemas.annotation import (
    AnnotationOverviewAnnotationItemAccuracyByBatch,
    AnnotationOverviewAnnotationItemAccuracyMetric,
    AnnotationOverviewBatchCompletionRanking,
    AnnotationOverviewBatchRecognitionAccuracy,
)
from app.services.annotation.read_models import rate


def is_task_pass(
    records: list[AnnotationTaskResult],
    annotation_item_ids: list[int],
    positive_result_codes: set[str],
) -> bool:
    if not records or not annotation_item_ids:
        return False
    record_by_item_id = {record.item_id: record for record in records}
    return all(
        record_is_positive(record_by_item_id.get(item_id), positive_result_codes)
        for item_id in annotation_item_ids
    )


def batch_completion_rankings(
    batches: list[AnnotationBatch],
    tasks: list[AnnotationTask],
    records: dict[int, list[AnnotationTaskResult]],
    coverage_conditions: list[ProjectCoverageCondition],
) -> list[AnnotationOverviewBatchCompletionRanking]:
    tasks_by_batch = group_tasks_by_batch(tasks)
    result: list[AnnotationOverviewBatchCompletionRanking] = []
    for batch in batches:
        items = tasks_by_batch.get(batch.id, [])
        annotated = sum(1 for item in items if item.status == AnnotationTaskStatus.ANNOTATED.value)
        coverage_count = count_covered_tasks(items, coverage_conditions)
        completion_rate = rate(annotated, len(items))
        result.append(
            AnnotationOverviewBatchCompletionRanking(
                batch_id=batch.id,
                batch_code=batch.batch_code,
                batch_name=batch.batch_name,
                task_total=len(items),
                annotated_count=annotated,
                completion_rate=completion_rate,
                progress=round(completion_rate),
                coverage=None if coverage_count is None else rate(coverage_count, len(items)),
                coverage_count=coverage_count,
            )
        )
    return sorted(
        result,
        key=lambda item: (
            item.completion_rate,
            item.coverage if item.coverage is not None else -1,
            item.task_total,
        ),
        reverse=True,
    )


def batch_recognition_accuracy(
    batches: list[AnnotationBatch],
    tasks: list[AnnotationTask],
    records: dict[int, list[AnnotationTaskResult]],
    annotation_item_ids: list[int],
    positive_result_codes: set[str],
) -> list[AnnotationOverviewBatchRecognitionAccuracy]:
    tasks_by_batch = group_tasks_by_batch(tasks)
    result: list[AnnotationOverviewBatchRecognitionAccuracy] = []
    for batch in batches:
        items = tasks_by_batch.get(batch.id, [])
        annotated = sum(1 for item in items if item.status == AnnotationTaskStatus.ANNOTATED.value)
        passed = sum(
            1
            for item in items
            if is_task_pass(records.get(item.id, []), annotation_item_ids, positive_result_codes)
        )
        result.append(
            AnnotationOverviewBatchRecognitionAccuracy(
                batch_id=batch.id,
                batch_code=batch.batch_code,
                batch_name=batch.batch_name,
                task_total=len(items),
                annotated_count=annotated,
                pass_count=passed,
                accuracy=rate(passed, len(items)),
                completion_rate=rate(annotated, len(items)),
            )
        )
    return sorted(result, key=lambda item: (item.accuracy, item.task_total), reverse=True)


def annotation_item_accuracy_by_batch(
    batches: list[AnnotationBatch],
    tasks: list[AnnotationTask],
    records: dict[int, list[AnnotationTaskResult]],
    annotation_items: list[dict[str, Any]],
    positive_result_codes: set[str],
) -> list[AnnotationOverviewAnnotationItemAccuracyByBatch]:
    tasks_by_batch = group_tasks_by_batch(tasks)
    result: list[AnnotationOverviewAnnotationItemAccuracyByBatch] = []
    for batch in batches:
        items = tasks_by_batch.get(batch.id, [])
        item_metrics = []
        for annotation_item in annotation_items:
            item_id = int(annotation_item["id"])
            passed = sum(
                1
                for task in items
                if record_is_positive(
                    record_for_item(records.get(task.id, []), item_id),
                    positive_result_codes,
                )
            )
            item_metrics.append(
                AnnotationOverviewAnnotationItemAccuracyMetric(
                    item_id=item_id,
                    source_field_name=annotation_item["source_field_name"],
                    item_label=annotation_item["item_alias"],
                    total=len(items),
                    passed=passed,
                    accuracy=rate(passed, len(items)),
                )
            )
        result.append(
            AnnotationOverviewAnnotationItemAccuracyByBatch(
                batch_id=batch.id,
                batch_code=batch.batch_code,
                batch_name=batch.batch_name,
                items=item_metrics,
            )
        )
    return result


def count_covered_tasks(
    tasks: list[AnnotationTask],
    conditions: list[ProjectCoverageCondition],
) -> int | None:
    if not conditions:
        return None
    return sum(
        1 for task in tasks if matches_condition_values(task.sample_snapshot or {}, conditions)
    )


def record_is_positive(
    record: AnnotationTaskResult | None,
    positive_result_codes: set[str],
) -> bool:
    if record is None:
        return False
    return record.result_code in positive_result_codes


def group_tasks_by_batch(tasks: list[AnnotationTask]) -> dict[int, list[AnnotationTask]]:
    result: dict[int, list[AnnotationTask]] = defaultdict(list)
    for task in tasks:
        result[task.batch_id].append(task)
    return result


def record_for_item(
    records: list[AnnotationTaskResult], item_id: int
) -> AnnotationTaskResult | None:
    return next((record for record in records if record.item_id == item_id), None)
