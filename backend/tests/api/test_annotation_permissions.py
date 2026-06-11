from __future__ import annotations

import pytest

from tests.api.annotation_test_support import (
    clean_annotation_test_data,
    create_batch,
    create_project,
    logged_in_client,
)

pytestmark = pytest.mark.usefixtures(clean_annotation_test_data.__name__)


def test_annotation_api_permissions() -> None:
    admin = logged_in_client("admin")
    project = create_project(admin)
    batch = create_batch(admin, project["id"], limit_count=1)

    general = logged_in_client("general")
    assert (
        general.get("/api/v1/annotation/batches", params={"project_id": project["id"]}).status_code
        == 200
    )
    forbidden_complete = general.post(
        f"/api/v1/annotation/batches/{batch['id']}/complete-annotation"
    )
    assert forbidden_complete.status_code == 403
    assert forbidden_complete.json()["code"] == "FORBIDDEN"
    forbidden_assignment_complete = general.post(
        f"/api/v1/annotation/batches/{batch['id']}/complete-assignment"
    )
    assert forbidden_assignment_complete.status_code == 403
    assert forbidden_assignment_complete.json()["message"] == "当前用户没有分配的标注任务"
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
