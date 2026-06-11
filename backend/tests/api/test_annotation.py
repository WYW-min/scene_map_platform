from __future__ import annotations

import re
from collections import Counter
from uuid import uuid4

import pytest
from sqlalchemy import delete, func, select

from app.core.config import settings
from app.db import SessionLocal
from app.models.annotation import (
    AnnotationBatch,
    AnnotationTask,
    AnnotationTaskAssignment,
    AnnotationTaskResult,
)
from app.models.logs import AuditOperationLog
from app.models.projects import ProjectCoverageCondition, ProjectDataDisplayConfig
from tests.api.annotation_test_support import (
    clean_annotation_test_data,
    create_batch,
    create_project,
    list_tasks,
    logged_in_client,
    make_project_payload,
    save_task,
)

pytestmark = pytest.mark.usefixtures(clean_annotation_test_data.__name__)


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
        assert (
            db.scalar(
                select(func.count())
                .select_from(AnnotationBatch)
                .where(AnnotationBatch.project_id == project["id"])
            )
            == 0
        )

    batch = create_batch(admin, project["id"], limit_count=4)
    assert re.fullmatch(
        rf"{re.escape(project['project_code'])}\.BATCH-\d{{8}}-\d{{4,}}", batch["batch_code"]
    )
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

    task_resp = admin.get(
        f"/api/v1/annotation/batches/{batch['id']}/tasks", params={"page_size": 50}
    )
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
    assert all(
        re.fullmatch(rf"{re.escape(batch['batch_code'])}\.TASK-\d{{8}}-\d{{4,}}", task["task_code"])
        for task in tasks
    )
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

    transfer_request_id = f"test-annotation-transfer-{uuid4().hex[:8]}"
    transfer_resp = admin.post(
        f"/api/v1/annotation/tasks/{tasks[1]['id']}/transfer",
        json={
            "task_version": tasks[1]["task_version"],
            "target_user_id": "mock-user-operator",
            "target_user_name": "运营人员用户",
        },
        headers={"x-request-id": transfer_request_id},
    )
    assert transfer_resp.status_code == 400
    assert transfer_resp.headers["x-request-id"] == transfer_request_id
    assert transfer_resp.json()["request_id"] == transfer_request_id
    assert transfer_resp.json()["code"] == "INVALID_STATE"
    with SessionLocal() as db:
        failure_audit = db.scalar(
            select(AuditOperationLog).where(
                AuditOperationLog.operation_code == "annotation.task.transfer",
                AuditOperationLog.target_id == str(tasks[1]["id"]),
                AuditOperationLog.result == "failure",
                AuditOperationLog.request_id == transfer_request_id,
            )
        )
    assert failure_audit is not None
    assert failure_audit.error_code == "INVALID_STATE"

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
    operator_summary_resp = operator.get(
        f"/api/v1/annotation/batches/{batch['id']}/assignment-summary"
    )
    assert operator_summary_resp.status_code == 200
    operator_summary = operator_summary_resp.json()["data"]
    assert operator_summary["task_total"] == 4
    assert operator_summary["my_task_total"] == 2
    assert operator_summary["my_annotated_count"] == 1
    assert operator_summary["my_progress"] == 50
    assert operator_summary["items"][0]["handler_id"] == "mock-user-operator"

    published_tasks = list_tasks(admin, batch["id"])
    transfer_target = next(
        task for task in published_tasks if task["current_handler_id"] == "mock-user-admin"
    )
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
                {
                    "task_id": published_tasks[0]["id"],
                    "task_version": published_tasks[0]["task_version"],
                },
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
    personal_done = operator.post(f"/api/v1/annotation/batches/{batch['id']}/complete-assignment")
    assert personal_done.status_code == 200
    assert personal_done.json()["data"] == {"batch_completed": False, "status": "in_progress"}

    refreshed = list_tasks(admin, batch["id"])
    for task in refreshed:
        if task["status"] == "unannotated":
            save_task(admin, task, fail_id, annotation_item_ids)

    complete_resp = admin.post(f"/api/v1/annotation/batches/{batch['id']}/complete-annotation")
    assert complete_resp.status_code == 200
    assert complete_resp.json()["data"] == {
        "batch_completed": True,
        "status": "annotation_completed",
    }

    overview_resp = admin.get("/api/v1/annotation/overview", params={"project_id": project["id"]})
    assert overview_resp.status_code == 200
    metrics = overview_resp.json()["data"]["metrics"]
    assert metrics["total_tasks"] == 4
    assert metrics["annotated_tasks"] == 4
    assert metrics["annotation_completion_rate"] == 100
    assert metrics["recognition_accuracy"] == 50
    assert "prediction_effective_rate" not in metrics
    assert "model_accuracy" not in metrics
    assert "rule_accuracy" not in metrics
    overview_data = overview_resp.json()["data"]
    assert overview_data["display_config"]["positive_result_codes"] == ["pass"]
    assert overview_data["display_config"]["coverage_condition_count"] == 1
    assert "batch_rankings" not in overview_data
    assert "group_field_name" not in overview_data
    assert "group_accuracy" not in overview_data
    assert "category_accuracy" not in overview_data
    assert "my_tasks" not in overview_data
    completion_row = overview_data["batch_completion_rankings"][0]
    assert completion_row["batch_id"] == batch["id"]
    assert completion_row["batch_code"] == batch["batch_code"]
    assert completion_row["batch_name"] == batch["batch_name"]
    assert "accuracy" not in completion_row
    assert "recognition_accuracy" not in completion_row
    assert "pass_count" not in completion_row
    assert completion_row["coverage"] == 100
    assert completion_row["coverage_count"] == 4
    assert completion_row["completion_rate"] == 100
    assert completion_row["progress"] == 100
    assert completion_row["task_total"] == 4
    assert completion_row["annotated_count"] == 4
    recognition_row = overview_data["batch_recognition_accuracy"][0]
    assert recognition_row["batch_id"] == batch["id"]
    assert recognition_row["accuracy"] == 50
    assert recognition_row["pass_count"] == 2
    item_accuracy = overview_data["annotation_item_accuracy_by_batch"]
    assert len(item_accuracy) == 1
    assert item_accuracy[0]["batch_id"] == batch["id"]
    assert {item["item_label"] for item in item_accuracy[0]["items"]} == {
        "场景预测结果",
        "用途预测结果",
    }
    assert {item["accuracy"] for item in item_accuracy[0]["items"]} == {50}
    assert overview_data["my_metrics"]["assigned_tasks"] == 1
    assert overview_data["my_metrics"]["annotated_tasks"] == 1
    assert overview_data["my_metrics"]["completion_rate"] == 100
    assert overview_data["my_metrics"]["quality_pass_rate"] is None
    assert len(overview_data["my_task_batches"]) == 1
    assert overview_data["my_task_batches"][0]["batch_id"] == batch["id"]
    assert overview_data["my_task_batches"][0]["assigned_count"] == 1
    assert overview_data["my_task_batches"][0]["annotated_count"] == 1

    with SessionLocal() as db:
        assert (
            db.scalar(
                select(func.count())
                .select_from(AnnotationTaskResult)
                .where(AnnotationTaskResult.batch_id == batch["id"])
            )
            == 8
        )
        assert (
            db.scalar(
                select(func.count())
                .select_from(AnnotationTaskAssignment)
                .where(AnnotationTaskAssignment.batch_id == batch["id"])
            )
            >= 3
        )


def test_annotation_overview_uses_default_display_config_when_project_config_missing() -> None:
    admin = logged_in_client("admin")
    payload = make_project_payload(f"标注自测项目-{uuid4().hex[:8]}")
    payload["data_display_config"] = {
        "display_modules": [],
        "positive_result_codes": [],
        "coverage_conditions": [],
    }
    create_resp = admin.post("/api/v1/projects", json=payload)
    assert create_resp.status_code == 200
    project = create_resp.json()["data"]

    with SessionLocal() as db:
        db.execute(
            delete(ProjectCoverageCondition).where(
                ProjectCoverageCondition.project_id == project["id"]
            )
        )
        db.execute(
            delete(ProjectDataDisplayConfig).where(
                ProjectDataDisplayConfig.project_id == project["id"]
            )
        )
        db.commit()

    overview_resp = admin.get("/api/v1/annotation/overview", params={"project_id": project["id"]})

    assert overview_resp.status_code == 200
    overview_data = overview_resp.json()["data"]
    assert overview_data["metrics"] == {
        "total_tasks": 0,
        "annotated_tasks": 0,
        "annotation_completion_rate": 0,
        "recognition_accuracy": 0,
    }
    assert overview_data["display_config"] == {
        "display_modules": [
            "overview_pie",
            "batch_completion",
            "batch_recognition_accuracy",
            "batch_annotation_item_accuracy",
        ],
        "positive_result_codes": ["pass"],
        "coverage_condition_count": 0,
    }
    assert overview_data["annotated_distribution"] == {"annotated": 0, "unannotated": 0}
    assert overview_data["batch_completion_rankings"] == []
    assert overview_data["batch_recognition_accuracy"] == []
    assert overview_data["annotation_item_accuracy_by_batch"] == []
    assert overview_data["my_task_batches"] == []


def test_annotation_overview_ranks_multiple_batches_by_current_metrics() -> None:
    admin = logged_in_client("admin")
    project = create_project(admin)
    pass_id = project["result_options"][0]["id"]
    fail_id = project["result_options"][2]["id"]
    annotation_item_ids = [item["id"] for item in project["annotation_items"]]
    low_batch = create_batch(admin, project["id"], limit_count=2)
    high_batch = create_batch(admin, project["id"], limit_count=3)

    low_tasks = list_tasks(admin, low_batch["id"])
    high_tasks = list_tasks(admin, high_batch["id"])
    save_task(admin, low_tasks[0], fail_id, annotation_item_ids)
    for task in high_tasks:
        save_task(admin, task, pass_id, annotation_item_ids)

    overview_resp = admin.get("/api/v1/annotation/overview", params={"project_id": project["id"]})

    assert overview_resp.status_code == 200
    overview_data = overview_resp.json()["data"]
    completion_rows = overview_data["batch_completion_rankings"]
    assert [item["batch_id"] for item in completion_rows] == [high_batch["id"], low_batch["id"]]
    assert completion_rows[0]["completion_rate"] == 100
    assert completion_rows[0]["coverage_count"] == 3
    assert completion_rows[1]["completion_rate"] == 50
    assert completion_rows[1]["coverage_count"] == 2
    recognition_rows = overview_data["batch_recognition_accuracy"]
    assert [item["batch_id"] for item in recognition_rows] == [high_batch["id"], low_batch["id"]]
    assert recognition_rows[0]["accuracy"] == 100
    assert recognition_rows[0]["pass_count"] == 3
    assert recognition_rows[1]["accuracy"] == 0
    assert recognition_rows[1]["pass_count"] == 0
    item_accuracy_by_batch = {
        row["batch_id"]: {item["item_label"]: item["accuracy"] for item in row["items"]}
        for row in overview_data["annotation_item_accuracy_by_batch"]
    }
    assert set(item_accuracy_by_batch[high_batch["id"]].values()) == {100}
    assert set(item_accuracy_by_batch[low_batch["id"]].values()) == {0}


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

    preview_resp = admin.post(
        f"/api/v1/annotation/batches/{batch['id']}/assignment-preview", json=payload
    )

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
    admin_mine_resp = admin.get(
        f"/api/v1/annotation/batches/{batch['id']}/tasks",
        params={"page_size": 50, "scope": "mine"},
    )
    assert admin_mine_resp.status_code == 200
    assert {task["current_handler_id"] for task in admin_mine_resp.json()["data"]["items"]} == {
        "mock-user-admin"
    }
    assert admin_mine_resp.json()["data"]["total"] == 3
    operator_all_resp = logged_in_client("operator").get(
        f"/api/v1/annotation/batches/{batch['id']}/tasks",
        params={"page_size": 50, "scope": "all"},
    )
    assert operator_all_resp.status_code == 200
    assert {task["current_handler_id"] for task in operator_all_resp.json()["data"]["items"]} == {
        "mock-user-operator"
    }
    invalid_scope_resp = admin.get(
        f"/api/v1/annotation/batches/{batch['id']}/tasks",
        params={"scope": "others"},
    )
    assert invalid_scope_resp.status_code == 400
    assert invalid_scope_resp.json()["code"] == "INVALID_PARAM"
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

    personal_done = general.post(f"/api/v1/annotation/batches/{batch['id']}/complete-assignment")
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
    list_data = list_resp.json()["data"]
    item = list_data["items"][0]
    assert item["sample_condition_count"] == 1
    assert item["sample_conditions"][0]["source_field_name"] == "print_count"
    assert item["sample_conditions"][0]["field_label"] == "打印张数"
    assert item["annotator_count"] == 1
    assert list_data["status_options"] == [{"value": "unpublished", "label": "未发布"}]
    assert list_data["created_by_options"] == [{"value": "管理员用户", "label": "管理员用户"}]
    assert list_data["updated_by_options"] == [{"value": "管理员用户", "label": "管理员用户"}]

    updated_by_resp = admin.get(
        "/api/v1/annotation/batches",
        params={"project_id": project["id"], "updated_by": "管理"},
    )
    assert updated_by_resp.status_code == 200
    assert updated_by_resp.json()["data"]["total"] == 1

    operator_mine_resp = logged_in_client("operator").get(
        "/api/v1/annotation/batches",
        params={"project_id": project["id"], "scope": "mine"},
    )
    assert operator_mine_resp.status_code == 200
    assert operator_mine_resp.json()["data"]["total"] == 0

    admin_mine_resp = admin.get(
        "/api/v1/annotation/batches",
        params={"project_id": project["id"], "scope": "mine"},
    )
    assert admin_mine_resp.status_code == 200
    assert admin_mine_resp.json()["data"]["total"] == 1
