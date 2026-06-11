from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domains.enums import (
    ANNOTATION_BATCH_STATUS_LABELS,
    AnnotationQualityDecision,
    AnnotationTaskStatus,
)
from app.models.annotation import AnnotationBatch, AnnotationQualitySnapshot, AnnotationTask
from app.schemas.annotation import AnnotationOverviewMyMetric, AnnotationOverviewMyTaskBatch
from app.services.annotation.overview_calculations import group_tasks_by_batch
from app.services.annotation.read_models import rate


def my_metrics(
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
        quality_pass_rate=quality_pass_rate_for_actor(snapshots_by_batch.values(), actor_user_id),
    )


def my_task_batches(
    batches: list[AnnotationBatch],
    tasks: list[AnnotationTask],
    actor_user_id: str,
    snapshots_by_batch: dict[int, AnnotationQualitySnapshot],
) -> list[AnnotationOverviewMyTaskBatch]:
    tasks_by_batch = group_tasks_by_batch(tasks)
    result: list[AnnotationOverviewMyTaskBatch] = []
    for index, batch in enumerate(batches, start=1):
        my_items = [
            item
            for item in tasks_by_batch.get(batch.id, [])
            if item.current_handler_id == actor_user_id
        ]
        if not my_items:
            continue
        annotated = sum(
            1 for item in my_items if item.status == AnnotationTaskStatus.ANNOTATED.value
        )
        snapshot = snapshots_by_batch.get(batch.id)
        result.append(
            AnnotationOverviewMyTaskBatch(
                index=index,
                batch_id=batch.id,
                batch_code=batch.batch_code,
                batch_name=batch.batch_name,
                created_by=batch.created_by,
                created_at=batch.created_at,
                assigned_count=len(my_items),
                annotated_count=annotated,
                status=batch.status,
                status_label=ANNOTATION_BATCH_STATUS_LABELS.get(batch.status, batch.status),
                completion_rate=rate(annotated, len(my_items)),
                quality_pass_rate=snapshot.pass_rate if snapshot else None,
            )
        )
    return result


def latest_quality_snapshots(
    batches: list[AnnotationBatch], db: Session
) -> dict[int, AnnotationQualitySnapshot]:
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


def quality_pass_rate_for_actor(
    snapshots: Any,
    actor_user_id: str,
) -> float | None:
    reviewed = 0
    passed = 0
    for snapshot in snapshots:
        for item in snapshot.items or []:
            decision = str(item.get("quality_decision") or "")
            if decision not in {
                AnnotationQualityDecision.PASS.value,
                AnnotationQualityDecision.FAIL.value,
            }:
                continue
            results = item.get("annotation_results") or []
            if not any(
                str(result.get("annotated_by_id") or "") == actor_user_id for result in results
            ):
                continue
            reviewed += 1
            if decision == AnnotationQualityDecision.PASS.value:
                passed += 1
    if reviewed == 0:
        return None
    return rate(passed, reviewed)
