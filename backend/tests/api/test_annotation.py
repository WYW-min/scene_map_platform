from __future__ import annotations

import re
from collections import Counter
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select

from app.core.config import settings
from app.core.session_store import session_store
from app.db import SessionLocal
from app.main import app
from app.services.annotation.types import INVALID_PREDICTION_VALUES
from app.models.annotation import (
    AnnotationBatch,
    AnnotationBatchCondition,
    AnnotationTaskResult,
    AnnotationTask,
    AnnotationTaskAssignment,
)
from app.models.auth import AuthUserSnapshot
from app.models.logs import AuditOperationLog
from app.models.projects import (
    AnnotationItem,
    AnnotationResultOption,
    DataSource,
    DataSourceFieldSnapshot,
    Project,
    ProjectDisplayField,
)

PROJECT_PREFIX = "标注自测项目-"


def cleanup_annotation_projects() -> None:
    with SessionLocal() as db:
        project_ids = list(
            db.scalars(select(Project.id).where(Project.project_name.like(f"{PROJECT_PREFIX}%"))).all()
        )
        if project_ids:
            batch_ids = list(
                db.scalars(select(AnnotationBatch.id).where(AnnotationBatch.project_id.in_(project_ids))).all()
            )
            if batch_ids:
                task_ids = list(
                    db.scalars(select(AnnotationTask.id).where(AnnotationTask.batch_id.in_(batch_ids))).all()
                )
                if task_ids:
                    db.execute(delete(AnnotationTaskResult).where(AnnotationTaskResult.task_id.in_(task_ids)))
                    db.execute(delete(AnnotationTaskAssignment).where(AnnotationTaskAssignment.task_id.in_(task_ids)))
                db.execute(delete(AnnotationTask).where(AnnotationTask.batch_id.in_(batch_ids)))
                db.execute(delete(AnnotationBatchCondition).where(AnnotationBatchCondition.batch_id.in_(batch_ids)))
                db.execute(delete(AnnotationBatch).where(AnnotationBatch.id.in_(batch_ids)))
            db.execute(delete(AuditOperationLog).where(AuditOperationLog.project_id.in_(project_ids)))
            db.execute(delete(DataSourceFieldSnapshot).where(DataSourceFieldSnapshot.project_id.in_(project_ids)))
            db.execute(delete(ProjectDisplayField).where(ProjectDisplayField.project_id.in_(project_ids)))
            db.execute(delete(AnnotationItem).where(AnnotationItem.project_id.in_(project_ids)))
            db.execute(delete(AnnotationResultOption).where(AnnotationResultOption.project_id.in_(project_ids)))
            db.execute(delete(DataSource).where(DataSource.project_id.in_(project_ids)))
            db.execute(delete(Project).where(Project.id.in_(project_ids)))
        db.execute(delete(AuthUserSnapshot).where(AuthUserSnapshot.provider == "mock"))
        db.commit()


def setup_function() -> None:
    session_store.clear()
    cleanup_annotation_projects()


def teardown_function() -> None:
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
        "data_source": {
            "source_type": "clickhouse",
            "source_name": "ODS_print_records",
            "source_table": "ODS_print_records",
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
    resp = client.post("/api/v1/projects", json=make_project_payload(f"{PROJECT_PREFIX}{uuid4().hex[:8]}"))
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


def save_task(client: TestClient, task: dict, result_option_id: int, annotation_item_ids: list[int]) -> dict:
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


def test_annotation_batch_task_lifecycle_and_overview_metrics() -> None:
    admin = logged_in_client("admin")
    operator = logged_in_client("operator")
    project = create_project(admin)
    pass_id = project["result_options"][0]["id"]
    fail_id = project["result_options"][2]["id"]
    annotation_item_ids = [item["id"] for item in project["annotation_items"]]

    count_resp = admin.post(
        "/api/v1/annotation/batches/sample-count",
        json={"project_id": project["id"], "limit_count": 5, "conditions": []},
    )
    assert count_resp.status_code == 200
    assert count_resp.json()["data"]["count"] == 5
    with SessionLocal() as db:
        assert db.scalar(
            select(func.count()).select_from(AnnotationBatch).where(AnnotationBatch.project_id == project["id"])
        ) == 0

    batch = create_batch(admin, project["id"], limit_count=4)
    assert re.fullmatch(rf"{re.escape(project['project_code'])}\.BATCH-\d{{8}}-\d{{4,}}", batch["batch_code"])
    assert batch["status"] == "unpublished"
    assert batch["task_total"] == 4
    assert batch["my_task_total"] == 4
    assert batch["my_annotated_count"] == 0
    assert batch["my_progress"] == 0
    assert batch["annotator_count"] == 1
    assert batch["sample_condition_count"] == 0
    assert batch["sample_conditions"] == []
    summary_resp = admin.get(f"/api/v1/annotation/batches/{batch['id']}/assignment-summary")
    assert summary_resp.status_code == 200
    summary = summary_resp.json()["data"]
    assert summary["task_total"] == 4
    assert summary["annotated_count"] == 0
    assert summary["my_task_total"] == 4
    assert summary["my_annotated_count"] == 0
    assert summary["my_progress"] == 0
    assert summary["items"] == [
        {
            "handler_id": "mock-user-admin",
            "handler_name": "管理员用户",
            "assigned_count": 4,
            "annotated_count": 0,
            "progress": 0,
        }
    ]

    task_resp = admin.get(f"/api/v1/annotation/batches/{batch['id']}/tasks", params={"page_size": 50})
    assert task_resp.status_code == 200
    task_payload = task_resp.json()["data"]
    assert [field["source_field_name"] for field in task_payload["display_fields"]] == [
        "print_content",
        "print_count",
        "pred_usage",
    ]
    tasks = task_payload["items"]
    assert [task["row_index"] for task in tasks] == [1, 2, 3, 4]
    assert [task["task_code"] for task in tasks] == [
        f"{batch['batch_code']}.TASK-{tasks[index]['task_code'].split('.TASK-')[1].split('-')[0]}-{str(index + 1).zfill(4)}"
        for index in range(4)
    ]
    assert all(re.fullmatch(rf"{re.escape(batch['batch_code'])}\.TASK-\d{{8}}-\d{{4,}}", task["task_code"]) for task in tasks)
    assert {task["current_handler_id"] for task in tasks} == {"mock-user-admin"}
    assert {task["status"] for task in tasks} == {"unannotated"}

    detail_resp = admin.get(f"/api/v1/annotation/tasks/{tasks[2]['id']}")
    assert detail_resp.status_code == 200
    assert detail_resp.json()["data"]["row_index"] == 3
    assert detail_resp.json()["data"]["task_code"] == tasks[2]["task_code"]

    save_task(admin, tasks[0], pass_id, annotation_item_ids)
    stale_resp = admin.post(
        f"/api/v1/annotation/tasks/{tasks[0]['id']}/save-annotation",
        json={
            "task_version": tasks[0]["task_version"],
            "results": [
                {
                    "annotation_item_id": annotation_item_ids[0],
                    "result_option_id": pass_id,
                    "remark": "过期版本",
                }
            ],
        },
    )
    assert stale_resp.status_code == 400
    assert stale_resp.json()["code"] == "VERSION_CONFLICT"

    sorted_status_resp = admin.get(
        f"/api/v1/annotation/batches/{batch['id']}/tasks",
        params={"page_size": 50, "sort_field": "status", "sort_order": "desc"},
    )
    assert sorted_status_resp.status_code == 200
    sorted_statuses = [item["status"] for item in sorted_status_resp.json()["data"]["items"]]
    assert sorted_statuses[:3] == ["unannotated", "unannotated", "unannotated"]
    assert sorted_statuses[-1] == "annotated"
    invalid_sort_resp = admin.get(
        f"/api/v1/annotation/batches/{batch['id']}/tasks",
        params={"sort_field": "sample_snapshot", "sort_order": "asc"},
    )
    assert invalid_sort_resp.status_code == 400
    assert invalid_sort_resp.json()["code"] == "INVALID_PARAM"

    transfer_resp = admin.post(
        f"/api/v1/annotation/tasks/{tasks[1]['id']}/transfer",
        json={
            "task_version": tasks[1]["task_version"],
            "target_user_id": "mock-user-operator",
            "target_user_name": "运营人员用户",
        },
    )
    assert transfer_resp.status_code == 400
    assert transfer_resp.json()["code"] == "INVALID_STATE"

    transfer_resp = admin.post(
        f"/api/v1/annotation/batches/{batch['id']}/tasks/transfer",
        json={
            "target_user_id": "mock-user-general",
            "target_user_name": "通用角色用户",
            "tasks": [
                {"task_id": tasks[1]["id"], "task_version": tasks[1]["task_version"]},
                {"task_id": tasks[2]["id"], "task_version": tasks[2]["task_version"]},
            ],
        },
    )
    assert transfer_resp.status_code == 400
    assert transfer_resp.json()["code"] == "INVALID_STATE"
    with SessionLocal() as db:
        unchanged = db.get(AnnotationTask, tasks[2]["id"])
        assert unchanged is not None
        assert unchanged.current_handler_id == "mock-user-admin"

    publish_resp = admin.post(
        f"/api/v1/annotation/batches/{batch['id']}/publish",
        json={
            "assignments": [
                {
                    "target_user_id": "mock-user-operator",
                    "target_user_name": "运营人员用户",
                    "assign_count": 2,
                    "conditions": [
                        {
                            "source_field_name": "print_content",
                            "field_type": "string",
                            "operator": "等于",
                            "filter_value": tasks[0]["sample_snapshot"]["print_content"],
                            "filter_value_end": "",
                            "logic_relation": "or",
                            "sort_order": 1,
                        },
                        {
                            "source_field_name": "print_content",
                            "field_type": "string",
                            "operator": "等于",
                            "filter_value": tasks[1]["sample_snapshot"]["print_content"],
                            "filter_value_end": "",
                            "logic_relation": "and",
                            "sort_order": 2,
                        },
                    ],
                }
            ],
        },
    )
    assert publish_resp.status_code == 200
    assert publish_resp.json()["data"]["status"] == "in_progress"
    assert publish_resp.json()["data"]["assigned_count"] == 4
    assert publish_resp.json()["data"]["explicit_assigned_count"] == 2
    assert publish_resp.json()["data"]["default_assigned_count"] == 2
    assert publish_resp.json()["data"]["remaining_count"] == 0
    operator_summary_resp = operator.get(f"/api/v1/annotation/batches/{batch['id']}/assignment-summary")
    assert operator_summary_resp.status_code == 200
    operator_summary = operator_summary_resp.json()["data"]
    assert operator_summary["task_total"] == 4
    assert operator_summary["my_task_total"] == 2
    assert operator_summary["my_annotated_count"] == 1
    assert operator_summary["my_progress"] == 50
    assert operator_summary["items"][0]["handler_id"] == "mock-user-operator"

    published_tasks = list_tasks(admin, batch["id"])
    transfer_target = next(task for task in published_tasks if task["current_handler_id"] == "mock-user-admin")
    transfer_resp = admin.post(
        f"/api/v1/annotation/tasks/{transfer_target['id']}/transfer",
        json={
            "task_version": transfer_target["task_version"],
            "target_user_id": "mock-user-general",
            "target_user_name": "通用角色用户",
        },
    )
    assert transfer_resp.status_code == 200, transfer_resp.json()
    assert transfer_resp.json()["data"]["current_handler_id"] == "mock-user-general"
    list_resp = admin.get("/api/v1/annotation/batches", params={"project_id": project["id"]})
    assert list_resp.status_code == 200
    assert list_resp.json()["data"]["items"][0]["annotator_count"] == 3

    conflict_resp = admin.post(
        f"/api/v1/annotation/batches/{batch['id']}/tasks/transfer",
        json={
            "target_user_id": "mock-user-general",
            "target_user_name": "通用角色用户",
            "tasks": [
                {"task_id": transfer_target["id"], "task_version": transfer_target["task_version"]},
                {"task_id": published_tasks[0]["id"], "task_version": published_tasks[0]["task_version"]},
            ],
        },
    )
    assert conflict_resp.status_code == 400
    assert conflict_resp.json()["code"] == "VERSION_CONFLICT"

    operator_tasks = list_tasks(operator, batch["id"])
    assert len(operator_tasks) == 2
    for task in operator_tasks:
        if task["status"] == "unannotated":
            save_task(operator, task, pass_id, annotation_item_ids)
    personal_done = operator.post(f"/api/v1/annotation/batches/{batch['id']}/complete-annotation")
    assert personal_done.status_code == 200
    assert personal_done.json()["data"] == {"batch_completed": False, "status": "in_progress"}

    refreshed = list_tasks(admin, batch["id"])
    for task in refreshed:
        if task["status"] == "unannotated":
            save_task(admin, task, fail_id, annotation_item_ids)

    complete_resp = admin.post(f"/api/v1/annotation/batches/{batch['id']}/complete-annotation")
    assert complete_resp.status_code == 200
    assert complete_resp.json()["data"] == {"batch_completed": True, "status": "annotation_completed"}

    overview_resp = admin.get("/api/v1/annotation/overview", params={"project_id": project["id"]})
    assert overview_resp.status_code == 200
    metrics = overview_resp.json()["data"]["metrics"]
    assert metrics["total_tasks"] == 4
    assert metrics["annotated_tasks"] == 4
    assert metrics["annotation_completion_rate"] == 100
    assert metrics["recognition_accuracy"] == 50
    expected_effective = sum(
        1
        for task in tasks
        if task["prediction_result"].strip().casefold() not in INVALID_PREDICTION_VALUES
    )
    assert metrics["prediction_effective_rate"] == round(expected_effective * 100 / len(tasks), 2)

    with SessionLocal() as db:
        assert db.scalar(
            select(func.count()).select_from(AnnotationTaskResult).where(AnnotationTaskResult.batch_id == batch["id"])
        ) == 8
        assert db.scalar(
            select(func.count())
            .select_from(AnnotationTaskAssignment)
            .where(AnnotationTaskAssignment.batch_id == batch["id"])
        ) >= 3


def test_annotation_sample_limit_uses_runtime_config(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "annotation_sampling_max_sample_count", 2)
    admin = logged_in_client("admin")
    project = create_project(admin)

    count_resp = admin.post(
        "/api/v1/annotation/batches/sample-count",
        json={"project_id": project["id"], "limit_count": 3, "conditions": []},
    )
    assert count_resp.status_code == 400
    assert count_resp.json()["message"] == "单次抽取条数不能超过 2"

    create_resp = admin.post(
        "/api/v1/annotation/batches",
        json={
            "project_id": project["id"],
            "batch_name": f"标注批次-{uuid4().hex[:6]}",
            "description": "标注抽取上限自测",
            "limit_count": 3,
            "conditions": [],
        },
    )
    assert create_resp.status_code == 400
    assert create_resp.json()["message"] == "单次抽取条数不能超过 2"


def test_annotation_publish_preview_and_multi_assignment_plan() -> None:
    admin = logged_in_client("admin")
    project = create_project(admin)
    batch = create_batch(admin, project["id"], limit_count=6)
    first_task = list_tasks(admin, batch["id"])[0]
    payload = {
        "assignments": [
            {
                "target_user_id": "mock-user-operator",
                "target_user_name": "运营人员用户",
                "assign_count": 10,
                "conditions": [
                    {
                        "source_field_name": "print_content",
                        "field_type": "string",
                        "operator": "等于",
                        "filter_value": first_task["sample_snapshot"]["print_content"],
                        "filter_value_end": "",
                        "logic_relation": "and",
                        "sort_order": 1,
                    }
                ],
            },
            {
                "target_user_id": "mock-user-general",
                "target_user_name": "通用角色用户",
                "assign_count": 2,
                "conditions": [],
            },
        ]
    }

    preview_resp = admin.post(f"/api/v1/annotation/batches/{batch['id']}/assignment-preview", json=payload)

    assert preview_resp.status_code == 200
    preview = preview_resp.json()["data"]
    assert preview["task_total"] == 6
    assert preview["assigned_count"] == 3
    assert preview["remaining_count"] == 3
    assert preview["default_assigned_count"] == 3
    assert preview["default_assignee_id"] == "mock-user-admin"
    assert preview["items"][0]["matched_count"] == 1
    assert preview["items"][0]["assigned_count"] == 1
    assert preview["items"][0]["insufficient"] is True
    assert preview["items"][1]["matched_count"] == 5
    assert preview["items"][1]["assigned_count"] == 2

    publish_resp = admin.post(f"/api/v1/annotation/batches/{batch['id']}/publish", json=payload)

    assert publish_resp.status_code == 200
    assert publish_resp.json()["data"]["assigned_count"] == 6
    assert publish_resp.json()["data"]["explicit_assigned_count"] == 3
    assert publish_resp.json()["data"]["default_assigned_count"] == 3
    assert publish_resp.json()["data"]["remaining_count"] == 0
    tasks = list_tasks(admin, batch["id"])
    assert Counter(task["current_handler_id"] for task in tasks) == Counter(
        {
            "mock-user-operator": 1,
            "mock-user-general": 2,
            "mock-user-admin": 3,
        }
    )
    republish_resp = admin.post(f"/api/v1/annotation/batches/{batch['id']}/publish", json=payload)
    assert republish_resp.status_code == 400
    assert republish_resp.json()["code"] == "INVALID_STATE"


def test_assigned_general_user_can_handle_own_annotation_tasks() -> None:
    admin = logged_in_client("admin")
    general = logged_in_client("general")
    operator = logged_in_client("operator")
    project = create_project(admin)
    pass_id = project["result_options"][0]["id"]
    annotation_item_ids = [item["id"] for item in project["annotation_items"]]
    batch = create_batch(admin, project["id"], limit_count=3)

    publish_resp = admin.post(
        f"/api/v1/annotation/batches/{batch['id']}/publish",
        json={
            "assignments": [
                {
                    "target_user_id": "mock-user-general",
                    "target_user_name": "通用角色用户",
                    "assign_count": 3,
                    "conditions": [],
                }
            ],
        },
    )
    assert publish_resp.status_code == 200

    general_tasks = list_tasks(general, batch["id"])
    assert len(general_tasks) == 3
    assert {task["current_handler_id"] for task in general_tasks} == {"mock-user-general"}

    saved = save_task(general, general_tasks[0], pass_id, annotation_item_ids)
    assert saved["status"] == "annotated"

    transfer_resp = general.post(
        f"/api/v1/annotation/tasks/{general_tasks[1]['id']}/transfer",
        json={
            "task_version": general_tasks[1]["task_version"],
            "target_user_id": "mock-user-operator",
            "target_user_name": "运营人员用户",
        },
    )
    assert transfer_resp.status_code == 200, transfer_resp.json()
    assert transfer_resp.json()["data"]["current_handler_id"] == "mock-user-operator"

    remaining_general_tasks = list_tasks(general, batch["id"])
    unannotated = [task for task in remaining_general_tasks if task["status"] == "unannotated"]
    assert len(unannotated) == 1
    save_task(general, unannotated[0], pass_id, annotation_item_ids)

    personal_done = general.post(f"/api/v1/annotation/batches/{batch['id']}/complete-annotation")
    assert personal_done.status_code == 200
    assert personal_done.json()["data"] == {"batch_completed": False, "status": "in_progress"}

    operator_tasks = list_tasks(operator, batch["id"])
    assert len(operator_tasks) == 1
    assert operator_tasks[0]["status"] == "unannotated"


def test_annotation_batch_list_exposes_sample_conditions() -> None:
    admin = logged_in_client("admin")
    project = create_project(admin)
    create_resp = admin.post(
        "/api/v1/annotation/batches",
        json={
            "project_id": project["id"],
            "batch_name": f"条件批次-{uuid4().hex[:6]}",
            "description": "样本条件展示自测",
            "limit_count": 3,
            "conditions": [
                {
                    "source_field_name": "print_count",
                    "field_type": "int",
                    "operator": "大于等于",
                    "filter_value": "1",
                    "filter_value_end": "",
                    "logic_relation": "and",
                    "sort_order": 1,
                }
            ],
        },
    )
    assert create_resp.status_code == 200
    batch = create_resp.json()["data"]
    assert batch["sample_condition_count"] == 1
    assert batch["sample_conditions"][0]["field_label"] == "打印张数"

    list_resp = admin.get("/api/v1/annotation/batches", params={"project_id": project["id"]})
    assert list_resp.status_code == 200
    item = list_resp.json()["data"]["items"][0]
    assert item["sample_condition_count"] == 1
    assert item["sample_conditions"][0]["source_field_name"] == "print_count"
    assert item["sample_conditions"][0]["field_label"] == "打印张数"
    assert item["annotator_count"] == 1


def test_annotation_quality_and_delete_policies() -> None:
    admin = logged_in_client("admin")
    project = create_project(admin)
    pass_id = project["result_options"][0]["id"]
    annotation_item_ids = [item["id"] for item in project["annotation_items"]]

    draft = create_batch(admin, project["id"], limit_count=2)
    hard_delete = admin.post(f"/api/v1/annotation/batches/{draft['id']}/delete")
    assert hard_delete.status_code == 200
    assert hard_delete.json()["data"]["delete_mode"] == "hard"
    assert admin.get(f"/api/v1/annotation/batches/{draft['id']}").status_code == 404

    rejected_batch = create_batch(admin, project["id"], limit_count=3)
    publish_resp = admin.post(
        f"/api/v1/annotation/batches/{rejected_batch['id']}/publish",
        json={
            "assignments": [
                {
                    "target_user_id": "mock-user-admin",
                    "target_user_name": "管理员用户",
                    "assign_count": 3,
                    "conditions": [],
                }
            ],
        },
    )
    assert publish_resp.status_code == 200
    in_progress_delete = admin.post(f"/api/v1/annotation/batches/{rejected_batch['id']}/delete")
    assert in_progress_delete.status_code == 400
    assert in_progress_delete.json()["code"] == "INVALID_STATE"

    annotated_tasks = list_tasks(admin, rejected_batch["id"])
    for task in annotated_tasks:
        save_task(admin, task, pass_id, annotation_item_ids)
    assert admin.post(f"/api/v1/annotation/batches/{rejected_batch['id']}/complete-annotation").status_code == 200

    random_package = admin.post(
        f"/api/v1/annotation/batches/{rejected_batch['id']}/quality/package",
        json={"count": 2, "conditions": []},
    )
    assert random_package.status_code == 200
    assert random_package.json()["data"]["batch_status"] == "annotation_completed"
    assert random_package.json()["data"]["total"] == 2

    usage_counts = Counter(task["sample_snapshot"]["pred_usage"] for task in annotated_tasks)
    filter_value, expected_count = next(iter(usage_counts.items()))
    rule_package = admin.post(
        f"/api/v1/annotation/batches/{rejected_batch['id']}/quality/package",
        json={
            "count": 3,
            "conditions": [
                {
                        "source_field_name": "pred_usage",
                        "field_type": "string",
                        "operator": "等于",
                        "filter_value": filter_value,
                        "filter_value_end": "",
                        "logic_relation": "and",
                        "sort_order": 1,
                }
            ],
        },
    )
    assert rule_package.status_code == 200
    assert rule_package.json()["data"]["total"] == min(expected_count, 3)

    reject_resp = admin.post(
        f"/api/v1/annotation/batches/{rejected_batch['id']}/quality/reject",
        json={"reason": "抽检不通过"},
    )
    assert reject_resp.status_code == 200
    assert reject_resp.json()["data"]["status"] == "rejected"
    rejected_delete = admin.post(f"/api/v1/annotation/batches/{rejected_batch['id']}/delete")
    assert rejected_delete.status_code == 400
    assert rejected_delete.json()["code"] == "INVALID_STATE"
    rejected_tasks = list_tasks(admin, rejected_batch["id"])
    rejected_transfer = admin.post(
        f"/api/v1/annotation/tasks/{rejected_tasks[0]['id']}/transfer",
        json={
            "task_version": rejected_tasks[0]["task_version"],
            "target_user_id": "mock-user-operator",
            "target_user_name": "运营人员用户",
        },
    )
    assert rejected_transfer.status_code == 200
    assert rejected_transfer.json()["data"]["current_handler_id"] == "mock-user-operator"

    relabel_complete = admin.post(f"/api/v1/annotation/batches/{rejected_batch['id']}/complete-annotation")
    assert relabel_complete.status_code == 200
    assert relabel_complete.json()["data"]["status"] == "annotation_completed"
    soft_delete = admin.post(f"/api/v1/annotation/batches/{rejected_batch['id']}/delete")
    assert soft_delete.status_code == 200
    assert soft_delete.json()["data"]["delete_mode"] == "soft"

    quality_batch = create_batch(admin, project["id"], limit_count=2)
    for task in list_tasks(admin, quality_batch["id"]):
        save_task(admin, task, pass_id, annotation_item_ids)
    assert admin.post(f"/api/v1/annotation/batches/{quality_batch['id']}/complete-annotation").status_code == 200
    quality_save = admin.post(f"/api/v1/annotation/batches/{quality_batch['id']}/quality/save")
    assert quality_save.status_code == 200
    assert quality_save.json()["data"]["status"] == "quality_completed"
    quality_delete = admin.post(f"/api/v1/annotation/batches/{quality_batch['id']}/delete")
    assert quality_delete.status_code == 200
    assert quality_delete.json()["data"]["delete_mode"] == "soft"


def test_annotation_api_permissions() -> None:
    admin = logged_in_client("admin")
    project = create_project(admin)
    batch = create_batch(admin, project["id"], limit_count=1)

    general = logged_in_client("general")
    assert general.get("/api/v1/annotation/batches", params={"project_id": project["id"]}).status_code == 200
    forbidden_complete = general.post(f"/api/v1/annotation/batches/{batch['id']}/complete-annotation")
    assert forbidden_complete.status_code == 403
    assert forbidden_complete.json()["code"] == "FORBIDDEN"
    forbidden_create = general.post(
        "/api/v1/annotation/batches",
        json={
            "project_id": project["id"],
            "batch_name": "通用角色越权批次",
            "limit_count": 1,
            "conditions": [],
        },
    )
    assert forbidden_create.status_code == 403

    operator = logged_in_client("operator")
    forbidden_close = operator.post(f"/api/v1/annotation/batches/{batch['id']}/close")
    assert forbidden_close.status_code == 403
    assert forbidden_close.json()["message"] == "不是自己创建的标注批次，无权限关闭"
    forbidden_delete = operator.post(f"/api/v1/annotation/batches/{batch['id']}/delete")
    assert forbidden_delete.status_code == 403
    assert forbidden_delete.json()["code"] == "FORBIDDEN"
