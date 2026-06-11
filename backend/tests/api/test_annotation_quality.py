from __future__ import annotations

from collections import Counter

import pytest
from sqlalchemy import select

from app.db import SessionLocal
from app.models.logs import AuditOperationLog
from tests.api.annotation_test_support import (
    clean_annotation_test_data,
    create_batch,
    create_project,
    list_tasks,
    logged_in_client,
    save_task,
)

pytestmark = pytest.mark.usefixtures(clean_annotation_test_data.__name__)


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
    assert (
        admin.post(
            f"/api/v1/annotation/batches/{rejected_batch['id']}/complete-annotation"
        ).status_code
        == 200
    )

    random_package = admin.post(
        f"/api/v1/annotation/batches/{rejected_batch['id']}/quality/package",
        json={"count": 2, "conditions": []},
    )
    assert random_package.status_code == 200
    random_package_data = random_package.json()["data"]
    assert random_package_data["batch_id"] == rejected_batch["id"]
    assert random_package_data["batch_code"] == rejected_batch["batch_code"]
    assert random_package_data["batch_status"] == "annotation_completed"
    assert random_package_data["total"] == 2
    assert [item["source_field_name"] for item in random_package_data["display_fields"]] == [
        "print_content",
        "print_count",
        "pred_usage",
    ]
    assert random_package_data["items"][0]["task_code"]
    assert random_package_data["items"][0]["annotation_results"]
    assert {
        item["annotation_item_label"]
        for item in random_package_data["items"][0]["annotation_results"]
    } == {"场景预测结果", "用途预测结果"}

    usage_counts = Counter(task["sample_snapshot"]["pred_usage"] for task in annotated_tasks)
    filter_value, expected_count = next(iter(usage_counts.items()))
    count_resp = admin.post(
        f"/api/v1/annotation/batches/{rejected_batch['id']}/quality/package-count",
        json={"count": 3, "conditions": []},
    )
    assert count_resp.status_code == 200
    assert count_resp.json()["data"]["matched_count"] == 3
    assert count_resp.json()["data"]["expected_count"] == 3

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
    rejected_detail = admin.get(f"/api/v1/annotation/batches/{rejected_batch['id']}")
    assert rejected_detail.status_code == 200
    rejected_detail_data = rejected_detail.json()["data"]
    assert rejected_detail_data["reject_count"] == 1
    assert rejected_detail_data["latest_reject_reason"] == "抽检不通过"
    assert rejected_detail_data["annotated_count"] == 0
    assert rejected_detail_data["progress"] == 0
    reject_quality_detail = admin.get(
        f"/api/v1/annotation/batches/{rejected_batch['id']}/quality/detail"
    )
    assert reject_quality_detail.status_code == 200
    assert reject_quality_detail.json()["data"]["quality_result"] == "rejected"
    assert reject_quality_detail.json()["data"]["remark"] == "抽检不通过"
    rejected_delete = admin.post(f"/api/v1/annotation/batches/{rejected_batch['id']}/delete")
    assert rejected_delete.status_code == 400
    assert rejected_delete.json()["code"] == "INVALID_STATE"
    rejected_tasks = list_tasks(admin, rejected_batch["id"])
    assert {task["status"] for task in rejected_tasks} == {"rejected"}
    assert {task["status_label"] for task in rejected_tasks} == {"已打回"}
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

    relabel_complete = admin.post(
        f"/api/v1/annotation/batches/{rejected_batch['id']}/complete-annotation"
    )
    assert relabel_complete.status_code == 400
    assert relabel_complete.json()["code"] == "INVALID_STATE"
    for task in list_tasks(admin, rejected_batch["id"]):
        save_task(admin, task, pass_id, annotation_item_ids)

    relabel_complete = admin.post(
        f"/api/v1/annotation/batches/{rejected_batch['id']}/complete-annotation"
    )
    assert relabel_complete.status_code == 200
    assert relabel_complete.json()["data"]["status"] == "annotation_completed"
    soft_delete = admin.post(f"/api/v1/annotation/batches/{rejected_batch['id']}/delete")
    assert soft_delete.status_code == 200
    assert soft_delete.json()["data"]["delete_mode"] == "soft"

    quality_batch = create_batch(admin, project["id"], limit_count=2)
    quality_tasks = list_tasks(admin, quality_batch["id"])
    for task in quality_tasks:
        save_task(admin, task, pass_id, annotation_item_ids)
    assert (
        admin.post(
            f"/api/v1/annotation/batches/{quality_batch['id']}/complete-annotation"
        ).status_code
        == 200
    )
    quality_package = admin.post(
        f"/api/v1/annotation/batches/{quality_batch['id']}/quality/package",
        json={"count": 2, "conditions": []},
    )
    assert quality_package.status_code == 200
    quality_reviews = [
        {"task_id": item["id"], "decision": "pass" if index == 0 else "fail"}
        for index, item in enumerate(quality_package.json()["data"]["items"])
    ]
    quality_save = admin.post(
        f"/api/v1/annotation/batches/{quality_batch['id']}/quality/save",
        json={"remark": "抽检通过", "reviews": quality_reviews},
    )
    assert quality_save.status_code == 200
    assert quality_save.json()["data"]["status"] == "quality_completed"
    quality_detail = admin.get(f"/api/v1/annotation/batches/{quality_batch['id']}/quality/detail")
    assert quality_detail.status_code == 200
    quality_detail_data = quality_detail.json()["data"]
    assert quality_detail_data["quality_result"] == "passed"
    assert quality_detail_data["quality_result_label"] == "质检通过"
    assert quality_detail_data["total"] == 2
    assert quality_detail_data["reviewed_count"] == 2
    assert quality_detail_data["pass_count"] == 1
    assert quality_detail_data["fail_count"] == 1
    assert quality_detail_data["quality_pass_rate"] == 50.0
    assert quality_detail_data["remark"] == "抽检通过"
    assert [item["quality_decision"] for item in quality_detail_data["items"]] == ["pass", "fail"]
    assert quality_detail_data["items"][0]["annotation_results"]
    general_quality_detail = logged_in_client("general").get(
        f"/api/v1/annotation/batches/{quality_batch['id']}/quality/detail"
    )
    assert general_quality_detail.status_code == 200
    assert general_quality_detail.json()["data"]["quality_result"] == "passed"
    with SessionLocal() as db:
        quality_audit = db.scalar(
            select(AuditOperationLog)
            .where(
                AuditOperationLog.operation_code == "annotation.quality.save",
                AuditOperationLog.target_id == str(quality_batch["id"]),
            )
            .order_by(AuditOperationLog.id.desc())
        )
        assert quality_audit is not None
        assert quality_audit.module_code == "annotation.management"
        assert quality_audit.target_type == "annotation_quality"
        assert quality_audit.target_name == "抽检通过"
    quality_delete = admin.post(f"/api/v1/annotation/batches/{quality_batch['id']}/delete")
    assert quality_delete.status_code == 200
    assert quality_delete.json()["data"]["delete_mode"] == "soft"
