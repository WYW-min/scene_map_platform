from __future__ import annotations

from uuid import uuid4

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


def _publish_to_admin(client, batch_id: int, count: int = 1) -> None:
    resp = client.post(
        f"/api/v1/annotation/batches/{batch_id}/publish",
        json={
            "assignments": [
                {
                    "target_user_id": "mock-user-admin",
                    "target_user_name": "管理员用户",
                    "assign_count": count,
                    "conditions": [],
                }
            ]
        },
    )
    assert resp.status_code == 200, resp.json()


def _failure_audit(
    operation_code: str, target_id: int, request_id: str
) -> AuditOperationLog | None:
    with SessionLocal() as db:
        return db.scalar(
            select(AuditOperationLog).where(
                AuditOperationLog.operation_code == operation_code,
                AuditOperationLog.target_id == str(target_id),
                AuditOperationLog.request_id == request_id,
                AuditOperationLog.result == "failure",
            )
        )


def test_annotation_batch_state_machine_records_failure_audit_for_invalid_actions() -> None:
    admin = logged_in_client("admin")
    project = create_project(admin)
    batch = create_batch(admin, project["id"], limit_count=2)

    close_request_id = f"annotation-close-invalid-{uuid4().hex[:8]}"
    close_resp = admin.post(
        f"/api/v1/annotation/batches/{batch['id']}/close",
        headers={"x-request-id": close_request_id},
    )

    assert close_resp.status_code == 400
    assert close_resp.json()["code"] == "INVALID_STATE"
    close_audit = _failure_audit("annotation.batch.close", batch["id"], close_request_id)
    assert close_audit is not None
    assert close_audit.error_code == "INVALID_STATE"
    assert close_audit.module_code == "annotation.management"
    assert close_audit.target_type == "annotation_batch"

    _publish_to_admin(admin, batch["id"], count=1)
    delete_request_id = f"annotation-delete-invalid-{uuid4().hex[:8]}"
    delete_resp = admin.post(
        f"/api/v1/annotation/batches/{batch['id']}/delete",
        headers={"x-request-id": delete_request_id},
    )

    assert delete_resp.status_code == 400
    assert delete_resp.json()["code"] == "INVALID_STATE"
    delete_audit = _failure_audit("annotation.batch.delete", batch["id"], delete_request_id)
    assert delete_audit is not None
    assert delete_audit.error_code == "INVALID_STATE"


def test_annotation_sample_condition_contract_reports_precise_row_error() -> None:
    admin = logged_in_client("admin")
    project = create_project(admin)

    unknown_field_resp = admin.post(
        "/api/v1/annotation/batches/sample-count",
        json={
            "project_id": project["id"],
            "limit_count": 2,
            "conditions": [
                {
                    "source_field_name": "unknown_field",
                    "field_type": "string",
                    "operator": "等于",
                    "filter_value": "任意",
                    "filter_value_end": "",
                    "logic_relation": "and",
                    "sort_order": 1,
                }
            ],
        },
    )
    assert unknown_field_resp.status_code == 400
    assert unknown_field_resp.json()["code"] == "INVALID_PARAM"
    assert unknown_field_resp.json()["message"] == "第 1 条筛选条件：字段不属于当前项目展示字段"

    invalid_operator_resp = admin.post(
        "/api/v1/annotation/batches/sample-count",
        json={
            "project_id": project["id"],
            "limit_count": 2,
            "conditions": [
                {
                    "source_field_name": "print_count",
                    "field_type": "decimal",
                    "operator": "包含",
                    "filter_value": "1",
                    "filter_value_end": "",
                    "logic_relation": "and",
                    "sort_order": 1,
                }
            ],
        },
    )
    assert invalid_operator_resp.status_code == 400
    assert invalid_operator_resp.json()["code"] == "INVALID_PARAM"
    assert invalid_operator_resp.json()["message"].startswith("第 1 条筛选条件：")

    empty_equals_resp = admin.post(
        "/api/v1/annotation/batches/sample-count",
        json={
            "project_id": project["id"],
            "limit_count": 2,
            "conditions": [
                {
                    "source_field_name": "pred_usage",
                    "field_type": "string",
                    "operator": "等于",
                    "filter_value": "",
                    "filter_value_end": "",
                    "logic_relation": "and",
                    "sort_order": 1,
                }
            ],
        },
    )
    assert empty_equals_resp.status_code == 400
    assert empty_equals_resp.json()["code"] == "INVALID_PARAM"
    assert empty_equals_resp.json()["message"] == "第 1 条筛选条件：比较值不能为空"

    empty_operator_resp = admin.post(
        "/api/v1/annotation/batches/sample-count",
        json={
            "project_id": project["id"],
            "limit_count": 2,
            "conditions": [
                {
                    "source_field_name": "pred_usage",
                    "field_type": "string",
                    "operator": "为空",
                    "filter_value": "",
                    "filter_value_end": "",
                    "logic_relation": "and",
                    "sort_order": 1,
                }
            ],
        },
    )
    assert empty_operator_resp.status_code == 200
    assert empty_operator_resp.json()["code"] == "OK"


def test_annotation_batch_list_order_is_stable_after_status_mutations() -> None:
    admin = logged_in_client("admin")
    project = create_project(admin)
    first = create_batch(admin, project["id"], limit_count=2)
    second = create_batch(admin, project["id"], limit_count=2)

    initial_resp = admin.get(
        "/api/v1/annotation/batches", params={"project_id": project["id"], "page_size": 20}
    )
    assert initial_resp.status_code == 200
    initial_ids = [item["id"] for item in initial_resp.json()["data"]["items"]]
    assert initial_ids[:2] == [second["id"], first["id"]]

    _publish_to_admin(admin, first["id"], count=2)
    pass_id = project["result_options"][0]["id"]
    annotation_item_ids = [item["id"] for item in project["annotation_items"]]
    for task in list_tasks(admin, first["id"]):
        save_task(admin, task, pass_id, annotation_item_ids)
    complete_resp = admin.post(f"/api/v1/annotation/batches/{first['id']}/complete-annotation")
    assert complete_resp.status_code == 200

    after_resp = admin.get(
        "/api/v1/annotation/batches", params={"project_id": project["id"], "page_size": 20}
    )
    assert after_resp.status_code == 200
    after_ids = [item["id"] for item in after_resp.json()["data"]["items"]]

    assert after_ids[:2] == initial_ids[:2]
