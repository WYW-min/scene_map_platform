from __future__ import annotations

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.core.session_store import session_store
from app.db import SessionLocal
from app.main import app
from app.models.annotation import (
    AnnotationBatch,
    AnnotationBatchCondition,
    AnnotationQualitySnapshot,
    AnnotationTask,
    AnnotationTaskAssignment,
    AnnotationTaskResult,
)
from app.models.auth import AuthUserSnapshot
from app.models.logs import AuditOperationLog
from app.models.projects import (
    AnnotationItem,
    AnnotationResultOption,
    DataSource,
    DataSourceFieldSnapshot,
    Project,
    ProjectCoverageCondition,
    ProjectDataDisplayConfig,
    ProjectDisplayField,
)

PROJECT_PREFIX = "标注自测项目-"


def cleanup_annotation_projects() -> None:
    with SessionLocal() as db:
        project_ids = list(
            db.scalars(
                select(Project.id).where(Project.project_name.like(f"{PROJECT_PREFIX}%"))
            ).all()
        )
        if project_ids:
            batch_ids = list(
                db.scalars(
                    select(AnnotationBatch.id).where(AnnotationBatch.project_id.in_(project_ids))
                ).all()
            )
            if batch_ids:
                task_ids = list(
                    db.scalars(
                        select(AnnotationTask.id).where(AnnotationTask.batch_id.in_(batch_ids))
                    ).all()
                )
                if task_ids:
                    db.execute(
                        delete(AnnotationTaskResult).where(
                            AnnotationTaskResult.task_id.in_(task_ids)
                        )
                    )
                    db.execute(
                        delete(AnnotationTaskAssignment).where(
                            AnnotationTaskAssignment.task_id.in_(task_ids)
                        )
                    )
                db.execute(
                    delete(AnnotationQualitySnapshot).where(
                        AnnotationQualitySnapshot.batch_id.in_(batch_ids)
                    )
                )
                db.execute(delete(AnnotationTask).where(AnnotationTask.batch_id.in_(batch_ids)))
                db.execute(
                    delete(AnnotationBatchCondition).where(
                        AnnotationBatchCondition.batch_id.in_(batch_ids)
                    )
                )
                db.execute(delete(AnnotationBatch).where(AnnotationBatch.id.in_(batch_ids)))
            db.execute(
                delete(AuditOperationLog).where(AuditOperationLog.project_id.in_(project_ids))
            )
            db.execute(
                delete(DataSourceFieldSnapshot).where(
                    DataSourceFieldSnapshot.project_id.in_(project_ids)
                )
            )
            db.execute(
                delete(ProjectDisplayField).where(ProjectDisplayField.project_id.in_(project_ids))
            )
            db.execute(
                delete(ProjectCoverageCondition).where(
                    ProjectCoverageCondition.project_id.in_(project_ids)
                )
            )
            db.execute(
                delete(ProjectDataDisplayConfig).where(
                    ProjectDataDisplayConfig.project_id.in_(project_ids)
                )
            )
            db.execute(delete(AnnotationItem).where(AnnotationItem.project_id.in_(project_ids)))
            db.execute(
                delete(AnnotationResultOption).where(
                    AnnotationResultOption.project_id.in_(project_ids)
                )
            )
            db.execute(delete(DataSource).where(DataSource.project_id.in_(project_ids)))
            db.execute(delete(Project).where(Project.id.in_(project_ids)))
        db.execute(delete(AuthUserSnapshot).where(AuthUserSnapshot.provider == "mock"))
        db.commit()


@pytest.fixture(autouse=True)
def clean_annotation_test_data():
    session_store.clear()
    cleanup_annotation_projects()
    yield
    session_store.clear()
    cleanup_annotation_projects()


def logged_in_client(role_code: str = "admin") -> TestClient:
    client = TestClient(app)
    resp = client.get(
        "/api/auth/login",
        params={"role_code": role_code, "next": "/annotation"},
        follow_redirects=False,
    )
    assert resp.status_code in {302, 307}
    return client


def make_project_payload(name: str) -> dict:
    return {
        "project_name": name,
        "owner_id": "mock-user-operator",
        "owner_name": "运营人员用户",
        "start_date": "2026-05-01",
        "end_date": "2026-12-31",
        "description": "数据标注 API 自测项目",
        "data_display_config": {
            "display_modules": [
                "overview_pie",
                "batch_completion",
                "batch_recognition_accuracy",
                "batch_annotation_item_accuracy",
            ],
            "positive_result_codes": ["pass"],
            "coverage_conditions": [
                {
                    "source_field_name": "print_count",
                    "field_type": "int",
                    "operator": "大于",
                    "filter_value": "0",
                    "filter_value_end": "",
                    "logic_relation": "and",
                    "sort_order": 1,
                }
            ],
        },
        "data_source": {
            "connection_code": "static_local",
            "source_name": "ODS_print_records",
            "source_identifier": "ODS_print_records",
            "description": "开发阶段由后端静态样本源支撑",
        },
        "display_fields": [
            {
                "source_field_name": "print_content",
                "field_type": "string",
                "display_alias": "打印内容",
                "sort_order": 1,
            },
            {
                "source_field_name": "print_count",
                "field_type": "int",
                "display_alias": "打印张数",
                "sort_order": 2,
            },
            {
                "source_field_name": "pred_usage",
                "field_type": "string",
                "display_alias": "用途预测结果",
                "sort_order": 3,
            },
        ],
        "annotation_items": [
            {
                "source_field_name": "pred_scene",
                "field_type": "string",
                "item_alias": "场景预测结果",
                "sort_order": 1,
            },
            {
                "source_field_name": "pred_usage",
                "field_type": "string",
                "item_alias": "用途预测结果",
                "sort_order": 2,
            },
        ],
        "result_options": [
            {"result_name": "通过", "result_code": "pass", "sort_order": 1},
            {"result_name": "待定", "result_code": "pending", "sort_order": 2},
            {"result_name": "不通过", "result_code": "fail", "sort_order": 3},
        ],
    }


def create_project(client: TestClient) -> dict:
    resp = client.post(
        "/api/v1/projects", json=make_project_payload(f"{PROJECT_PREFIX}{uuid4().hex[:8]}")
    )
    assert resp.status_code == 200
    return resp.json()["data"]


def create_batch(client: TestClient, project_id: int, *, limit_count: int = 4) -> dict:
    resp = client.post(
        "/api/v1/annotation/batches",
        json={
            "project_id": project_id,
            "batch_name": f"标注批次-{uuid4().hex[:6]}",
            "description": "标注主链路自测",
            "limit_count": limit_count,
            "conditions": [],
        },
    )
    assert resp.status_code == 200
    return resp.json()["data"]


def list_tasks(client: TestClient, batch_id: int) -> list[dict]:
    resp = client.get(f"/api/v1/annotation/batches/{batch_id}/tasks", params={"page_size": 50})
    assert resp.status_code == 200
    return resp.json()["data"]["items"]


def save_task(
    client: TestClient, task: dict, result_option_id: int, annotation_item_ids: list[int]
) -> dict:
    resp = client.post(
        f"/api/v1/annotation/tasks/{task['id']}/save-annotation",
        json={
            "task_version": task["task_version"],
            "results": [
                {
                    "annotation_item_id": item_id,
                    "result_option_id": result_option_id,
                    "remark": "API 自测保存",
                }
                for item_id in annotation_item_ids
            ],
        },
    )
    assert resp.status_code == 200
    return resp.json()["data"]
