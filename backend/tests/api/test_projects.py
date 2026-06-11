from __future__ import annotations

import re
from typing import Sequence
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.adapters.datasource import DataSourceProvider
from app.adapters.datasource.base import DataSourceSample
from app.core.exceptions import SceneMapError
from app.core.session_store import session_store
from app.db import SessionLocal
from app.domains.enums import AnnotationBatchStatus, AnnotationTaskStatus
from app.main import app
from app.models.annotation import (
    AnnotationBatch,
    AnnotationBatchCondition,
    AnnotationTask,
    AnnotationTaskAssignment,
    AnnotationTaskResult,
)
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
    SceneCategoryPrimary,
    SceneCategorySecondary,
    SceneCategoryTertiary,
)
from app.models.auth import AuthUserSnapshot
from app.models.system import BusinessCodeSequence
from app.services.project import ProjectService


class FailingDataSourceProvider(DataSourceProvider):
    provider_name = "failing"

    def list_data_sources(self) -> list[dict]:
        return []

    def list_fields(self, data_source: str) -> list[dict]:
        raise SceneMapError("DATASOURCE_NOT_FOUND", "数据源不存在或无权限访问", status_code=404)

    def matching_sample_count(self, data_source: str, conditions: Sequence, *, limit: int) -> int:
        del data_source, conditions
        return limit

    def matching_samples(
        self,
        data_source: str,
        conditions: Sequence,
        *,
        limit: int,
        fields: Sequence[str] | None = None,
    ) -> list[DataSourceSample]:
        del data_source, conditions, limit, fields
        return []


def cleanup_projects(prefix: str = "自测项目-") -> None:
    with SessionLocal() as db:
        project_ids = list(
            db.scalars(select(Project.id).where(Project.project_name.like(f"{prefix}%"))).all()
        )
        db.execute(
            delete(AuditOperationLog).where(AuditOperationLog.target_name.like(f"{prefix}%"))
        )
        if project_ids:
            batch_ids = list(
                db.scalars(
                    select(AnnotationBatch.id).where(AnnotationBatch.project_id.in_(project_ids))
                ).all()
            )
            if batch_ids:
                db.execute(
                    delete(AnnotationTaskResult).where(AnnotationTaskResult.batch_id.in_(batch_ids))
                )
                db.execute(
                    delete(AnnotationTaskAssignment).where(
                        AnnotationTaskAssignment.batch_id.in_(batch_ids)
                    )
                )
                db.execute(delete(AnnotationTask).where(AnnotationTask.batch_id.in_(batch_ids)))
                db.execute(
                    delete(AnnotationBatchCondition).where(
                        AnnotationBatchCondition.batch_id.in_(batch_ids)
                    )
                )
                db.execute(delete(AnnotationBatch).where(AnnotationBatch.id.in_(batch_ids)))
            primary_ids = list(
                db.scalars(
                    select(SceneCategoryPrimary.id).where(
                        SceneCategoryPrimary.project_id.in_(project_ids)
                    )
                ).all()
            )
            secondary_ids = []
            if primary_ids:
                secondary_ids = list(
                    db.scalars(
                        select(SceneCategorySecondary.id).where(
                            SceneCategorySecondary.primary_category_id.in_(primary_ids)
                        )
                    ).all()
                )
            if secondary_ids:
                db.execute(
                    delete(SceneCategoryTertiary).where(
                        SceneCategoryTertiary.secondary_category_id.in_(secondary_ids)
                    )
                )
            if primary_ids:
                db.execute(
                    delete(SceneCategorySecondary).where(
                        SceneCategorySecondary.primary_category_id.in_(primary_ids)
                    )
                )
                db.execute(
                    delete(SceneCategoryPrimary).where(SceneCategoryPrimary.id.in_(primary_ids))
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


def setup_function() -> None:
    session_store.clear()
    cleanup_projects()


def teardown_function() -> None:
    session_store.clear()
    cleanup_projects()


def logged_in_client(role_code: str = "admin") -> TestClient:
    client = TestClient(app)
    client.get(
        "/api/auth/login",
        params={"role_code": role_code, "next": "/information/projects"},
        follow_redirects=False,
    )
    return client


def make_payload(name: str) -> dict:
    return {
        "project_name": name,
        "owner_id": "mock-user-operator",
        "owner_name": "运营人员用户",
        "start_date": "2026-05-01",
        "end_date": "2026-12-31",
        "description": "API 自测项目",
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
                    "source_field_name": "device_id",
                    "field_type": "string",
                    "operator": "不为空",
                    "filter_value": "",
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
            "description": "字段由本地 mock 提供",
        },
        "display_fields": [
            {
                "source_field_name": "device_id",
                "field_type": "string",
                "display_alias": "设备 ID",
                "sort_order": 1,
            },
            {
                "source_field_name": "printer_sn",
                "field_type": "string",
                "display_alias": "打印机 SN",
                "sort_order": 2,
            },
        ],
        "annotation_items": [
            {
                "source_field_name": "pred_industry",
                "field_type": "string",
                "item_alias": "行业预测结果",
                "sort_order": 1,
            }
        ],
        "result_options": [
            {"result_name": "通过", "result_code": "pass", "sort_order": 1},
            {"result_name": "待定", "result_code": "pending", "sort_order": 2},
            {"result_name": "不通过", "result_code": "reject", "sort_order": 3},
        ],
    }


def test_project_create_detail_list_and_duplicate_guard() -> None:
    client = logged_in_client()
    project_name = f"自测项目-{uuid4().hex[:8]}"

    create_request_id = f"test-project-create-{uuid4().hex[:8]}"
    create_resp = client.post(
        "/api/v1/projects",
        json=make_payload(project_name),
        headers={"x-request-id": create_request_id},
    )

    assert create_resp.status_code == 200
    assert create_resp.headers["x-request-id"] == create_request_id
    assert create_resp.json()["request_id"] == create_request_id
    created = create_resp.json()["data"]
    assert re.fullmatch(r"PRJ-\d{8}-\d{4,}", created["project_code"])
    assert created["project_name"] == project_name
    assert created["status"] == "enabled"
    assert created["data_display_config"]["positive_result_codes"] == ["pass"]
    assert (
        created["data_display_config"]["coverage_conditions"][0]["source_field_name"] == "device_id"
    )
    assert created["data_source"]["source_identifier"] == "ODS_print_records"
    assert len(created["display_fields"]) == 2
    assert created["annotation_items"][0]["item_alias"] == "行业预测结果"
    assert [item["result_code"] for item in created["result_options"]] == [
        "pass",
        "pending",
        "reject",
    ]

    duplicate_request_id = f"test-project-duplicate-{uuid4().hex[:8]}"
    duplicate_resp = client.post(
        "/api/v1/projects",
        json=make_payload(project_name),
        headers={"x-request-id": duplicate_request_id},
    )
    assert duplicate_resp.status_code == 400
    assert duplicate_resp.headers["x-request-id"] == duplicate_request_id
    assert duplicate_resp.json()["request_id"] == duplicate_request_id
    assert duplicate_resp.json()["code"] == "DUPLICATE"
    with SessionLocal() as db:
        audit_results = list(
            db.scalars(
                select(AuditOperationLog.result)
                .where(
                    AuditOperationLog.operation_code == "project.create",
                    AuditOperationLog.target_name == project_name,
                )
                .order_by(AuditOperationLog.id.asc())
            ).all()
        )
        failure_audit = db.scalar(
            select(AuditOperationLog).where(
                AuditOperationLog.operation_code == "project.create",
                AuditOperationLog.target_name == project_name,
                AuditOperationLog.result == "failure",
            )
        )
    assert audit_results == ["success", "failure"]
    assert failure_audit is not None
    assert failure_audit.request_id == duplicate_request_id
    assert failure_audit.error_code == "DUPLICATE"
    assert failure_audit.error_message == "项目名称已存在，请使用其他名称"

    detail_resp = client.get(f"/api/v1/projects/{created['id']}")
    assert detail_resp.status_code == 200
    assert detail_resp.json()["data"]["project_code"] == created["project_code"]
    assert detail_resp.json()["data"]["owner_id"] == "mock-user-operator"
    assert detail_resp.json()["data"]["owner_name"] == "运营人员用户"
    assert (
        detail_resp.json()["data"]["data_display_config"]["coverage_conditions"][0]["field_label"]
        == "设备 ID"
    )
    assert detail_resp.json()["data"]["created_by_id"] == "mock-user-admin"
    assert detail_resp.json()["data"]["created_by"] == "管理员用户"

    list_resp = client.get(
        "/api/v1/projects",
        params={"project_name": project_name, "created_by": "管理员用户"},
    )
    assert list_resp.status_code == 200
    assert list_resp.json()["data"]["total"] == 1


def test_project_create_advances_lagged_business_code_sequence() -> None:
    client = logged_in_client()
    first_name = f"自测项目-{uuid4().hex[:8]}"
    first_resp = client.post("/api/v1/projects", json=make_payload(first_name))
    assert first_resp.status_code == 200
    first_code = first_resp.json()["data"]["project_code"]
    _prefix, scope_date, sequence_text = first_code.split("-")
    lagged_value = max(int(sequence_text) - 1, 0)

    with SessionLocal() as db:
        sequence = db.scalar(
            select(BusinessCodeSequence).where(
                BusinessCodeSequence.scope_type == "project",
                BusinessCodeSequence.scope_date == scope_date,
                BusinessCodeSequence.parent_code == "",
            )
        )
        assert sequence is not None
        sequence.current_value = lagged_value
        db.commit()

    second_name = f"自测项目-{uuid4().hex[:8]}"
    second_resp = client.post("/api/v1/projects", json=make_payload(second_name))

    assert second_resp.status_code == 200
    second_code = second_resp.json()["data"]["project_code"]
    assert second_code.startswith(f"PRJ-{scope_date}-")
    assert int(second_code.rsplit("-", 1)[1]) > int(sequence_text)


def test_project_source_fields_fallback_to_snapshot() -> None:
    client = logged_in_client()
    project_name = f"自测项目-{uuid4().hex[:8]}"
    created = client.post("/api/v1/projects", json=make_payload(project_name)).json()["data"]

    with SessionLocal() as db:
        data_source = db.scalar(select(DataSource).where(DataSource.project_id == created["id"]))
        assert data_source is not None
        snapshots = list(
            db.scalars(
                select(DataSourceFieldSnapshot).where(
                    DataSourceFieldSnapshot.data_source_id == data_source.id
                )
            ).all()
        )
        assert snapshots

        fields = ProjectService(
            db,
            data_source_provider=FailingDataSourceProvider(),
        ).list_project_source_fields(created["id"])

    field_names = {item.source_field_name for item in fields}
    assert {"device_id", "printer_sn", "pred_industry"}.issubset(field_names)


def test_project_display_labels_strip_type_suffix_on_save() -> None:
    client = logged_in_client()
    payload = make_payload(f"自测项目-{uuid4().hex[:8]}")
    payload["display_fields"][0]["display_alias"] = "设备 ID(string)"
    payload["display_fields"][1]["display_alias"] = "打印机 SN（string）"
    payload["annotation_items"][0]["item_alias"] = "行业预测结果(string)"

    resp = client.post("/api/v1/projects", json=payload)

    assert resp.status_code == 200
    data = resp.json()["data"]
    assert [item["display_alias"] for item in data["display_fields"]] == ["设备 ID", "打印机 SN"]
    assert data["annotation_items"][0]["item_alias"] == "行业预测结果"


def test_project_noop_update_does_not_touch_audit_or_timestamp() -> None:
    client = logged_in_client()
    project_name = f"自测项目-{uuid4().hex[:8]}"
    payload = make_payload(project_name)
    created = client.post("/api/v1/projects", json=payload).json()["data"]

    with SessionLocal() as db:
        before = db.scalar(select(Project).where(Project.id == created["id"]))
        assert before is not None
        before_updated_at = before.updated_at
        audit_count_before = len(
            list(
                db.scalars(
                    select(AuditOperationLog.id).where(
                        AuditOperationLog.project_id == created["id"],
                        AuditOperationLog.operation_code == "project.update",
                    )
                ).all()
            )
        )

    resp = client.patch(f"/api/v1/projects/{created['id']}", json=payload)

    assert resp.status_code == 200
    updated = resp.json()["data"]
    assert updated["updated_at"] == created["updated_at"]
    with SessionLocal() as db:
        after = db.scalar(select(Project).where(Project.id == created["id"]))
        assert after is not None
        audit_count_after = len(
            list(
                db.scalars(
                    select(AuditOperationLog.id).where(
                        AuditOperationLog.project_id == created["id"],
                        AuditOperationLog.operation_code == "project.update",
                    )
                ).all()
            )
        )
    assert after.updated_at == before_updated_at
    assert audit_count_after == audit_count_before


def test_project_update_status_delete_and_options() -> None:
    client = logged_in_client()
    project_name = f"自测项目-{uuid4().hex[:8]}"
    created = client.post("/api/v1/projects", json=make_payload(project_name)).json()["data"]

    payload = make_payload(project_name)
    payload["description"] = "更新后的描述"
    payload["display_fields"] = payload["display_fields"][:1]
    payload["result_options"] = payload["result_options"][:2]
    update_resp = client.patch(f"/api/v1/projects/{created['id']}", json=payload)

    assert update_resp.status_code == 200
    updated = update_resp.json()["data"]
    assert updated["description"] == "更新后的描述"
    assert updated["data_display_config"]["positive_result_codes"] == ["pass"]
    assert updated["updated_by_id"] == "mock-user-admin"
    assert updated["updated_by"] == "管理员用户"
    assert len(updated["display_fields"]) == 1
    assert len(updated["result_options"]) == 2

    options_resp = client.get("/api/v1/projects/options")
    assert any(item["id"] == created["id"] for item in options_resp.json()["data"])

    disable_resp = client.post(f"/api/v1/projects/{created['id']}/disable")
    assert disable_resp.status_code == 200
    assert disable_resp.json()["data"]["status"] == "disabled"

    delete_resp = client.post(f"/api/v1/projects/{created['id']}/delete")
    assert delete_resp.status_code == 200
    assert delete_resp.json()["data"]["deleted"] is True
    with SessionLocal() as db:
        deleted_project = db.scalar(select(Project).where(Project.id == created["id"]))
        assert deleted_project is not None
        assert deleted_project.status == "disabled"
        assert deleted_project.is_deleted is True
        audit_codes = list(
            db.scalars(
                select(AuditOperationLog.operation_code)
                .where(AuditOperationLog.project_id == created["id"])
                .order_by(AuditOperationLog.id.asc())
            ).all()
        )
        assert audit_codes == [
            "project.create",
            "project.update",
            "project.disable",
            "project.delete",
        ]
        audit_actor_names = set(
            db.scalars(
                select(AuditOperationLog.actor_name).where(
                    AuditOperationLog.project_id == created["id"]
                )
            ).all()
        )
        assert audit_actor_names == {"管理员用户"}

    missing_resp = client.get(f"/api/v1/projects/{created['id']}")
    assert missing_resp.status_code == 404

    recreate_resp = client.post("/api/v1/projects", json=make_payload(project_name))
    assert recreate_resp.status_code == 200
    recreated = recreate_resp.json()["data"]
    assert recreated["id"] != created["id"]
    assert recreated["project_name"] == project_name


def test_project_update_keeps_referenced_annotation_config_rows() -> None:
    client = logged_in_client()
    project_name = f"自测项目-{uuid4().hex[:8]}"
    created = client.post("/api/v1/projects", json=make_payload(project_name)).json()["data"]

    with SessionLocal() as db:
        annotation_item = db.scalar(
            select(AnnotationItem).where(AnnotationItem.project_id == created["id"])
        )
        result_option = db.scalar(
            select(AnnotationResultOption).where(
                AnnotationResultOption.project_id == created["id"],
                AnnotationResultOption.result_code == "pass",
            )
        )
        assert annotation_item is not None
        assert result_option is not None
        batch = AnnotationBatch(
            project_id=created["id"],
            batch_code=f"BATCH-20260527-{uuid4().hex[:4]}",
            batch_name="项目配置引用保护批次",
            description="",
            limit_count=1,
            status=AnnotationBatchStatus.UNPUBLISHED.value,
            task_total=1,
            created_by_id="mock-user-admin",
            created_by="管理员用户",
            updated_by_id="mock-user-admin",
            updated_by="管理员用户",
        )
        db.add(batch)
        db.flush()
        task = AnnotationTask(
            batch_id=batch.id,
            task_code=f"{batch.batch_code}-TASK-0001",
            source_type="static_local",
            source_name="ODS_print_records",
            source_table="ODS_print_records",
            source_sample_id="sample-1",
            sample_snapshot={"pred_industry": "售后服务"},
            status=AnnotationTaskStatus.ANNOTATED.value,
            current_handler_id="mock-user-admin",
            current_handler="管理员用户",
        )
        db.add(task)
        db.flush()
        db.add(
            AnnotationTaskResult(
                task_id=task.id,
                batch_id=batch.id,
                item_id=annotation_item.id,
                result_option_id=result_option.id,
                result_code=result_option.result_code,
                result_name=result_option.result_name,
                annotated_by_id="mock-user-admin",
                annotated_by="管理员用户",
            )
        )
        db.commit()
        referenced_item_id = annotation_item.id
        referenced_option_id = result_option.id

    payload = make_payload(project_name)
    payload["display_fields"].append(
        {
            "source_field_name": "user_id",
            "field_type": "string",
            "display_alias": "用户id",
            "sort_order": 3,
        }
    )
    update_resp = client.patch(f"/api/v1/projects/{created['id']}", json=payload)

    assert update_resp.status_code == 200
    updated = update_resp.json()["data"]
    assert [item["source_field_name"] for item in updated["display_fields"]] == [
        "device_id",
        "printer_sn",
        "user_id",
    ]
    with SessionLocal() as db:
        annotation_item = db.get(AnnotationItem, referenced_item_id)
        result_option = db.get(AnnotationResultOption, referenced_option_id)
        task_result = db.scalar(
            select(AnnotationTaskResult).where(
                AnnotationTaskResult.item_id == referenced_item_id,
                AnnotationTaskResult.result_option_id == referenced_option_id,
            )
        )
        assert annotation_item is not None
        assert annotation_item.is_deleted is False
        assert result_option is not None
        assert result_option.is_deleted is False
        assert task_result is not None


def test_project_datasource_field_mock_and_validation() -> None:
    client = logged_in_client()

    sources_resp = client.get("/api/v1/projects/data-sources")
    assert sources_resp.status_code == 200
    assert any(
        item["source_identifier"] == "ODS_print_records" for item in sources_resp.json()["data"]
    )

    fields_resp = client.get(
        "/api/v1/projects/data-source-fields",
        params={"source_identifier": "ODS_print_records"},
    )
    assert fields_resp.status_code == 200
    field_names = {item["source_field_name"] for item in fields_resp.json()["data"]}
    assert {"device_id", "pred_industry"}.issubset(field_names)

    payload = make_payload(f"自测项目-{uuid4().hex[:8]}")
    payload["display_fields"][0]["source_field_name"] = "not_in_current_source"
    invalid_resp = client.post("/api/v1/projects", json=payload)
    assert invalid_resp.status_code == 400
    assert invalid_resp.json()["code"] == "INVALID_PARAM"

    invalid_owner_payload = make_payload(f"自测项目-{uuid4().hex[:8]}")
    invalid_owner_payload["owner_id"] = "dangling-user"
    invalid_owner_payload["owner_name"] = "悬空用户"
    invalid_owner_resp = client.post("/api/v1/projects", json=invalid_owner_payload)
    assert invalid_owner_resp.status_code == 400
    assert invalid_owner_resp.json()["code"] == "INVALID_PARAM"

    invalid_display_payload = make_payload(f"自测项目-{uuid4().hex[:8]}")
    invalid_display_payload["data_display_config"]["coverage_conditions"][0][
        "source_field_name"
    ] = "pred_industry"
    invalid_display_resp = client.post("/api/v1/projects", json=invalid_display_payload)
    assert invalid_display_resp.status_code == 400
    assert invalid_display_resp.json()["code"] == "INVALID_PARAM"

    invalid_positive_payload = make_payload(f"自测项目-{uuid4().hex[:8]}")
    invalid_positive_payload["data_display_config"]["positive_result_codes"] = ["missing"]
    invalid_positive_resp = client.post("/api/v1/projects", json=invalid_positive_payload)
    assert invalid_positive_resp.status_code == 400
    assert invalid_positive_resp.json()["code"] == "INVALID_PARAM"


def test_project_result_names_allow_signed_numeric_labels() -> None:
    client = logged_in_client()
    payload = make_payload(f"自测项目-{uuid4().hex[:8]}")
    payload["result_options"] = [
        {"result_name": "1", "sort_order": 1},
        {"result_name": "0", "sort_order": 2},
        {"result_name": "-1", "sort_order": 3},
    ]
    payload["data_display_config"]["positive_result_codes"] = []

    resp = client.post("/api/v1/projects", json=payload)

    assert resp.status_code == 200
    result_codes = [item["result_code"] for item in resp.json()["data"]["result_options"]]
    assert len(set(result_codes)) == 3
    assert all(item.startswith("result_") for item in result_codes)


def test_project_result_names_must_be_unique_within_project() -> None:
    client = logged_in_client()
    payload = make_payload(f"自测项目-{uuid4().hex[:8]}")
    payload["result_options"] = [
        {"result_name": "通过", "sort_order": 1},
        {"result_name": "通过", "sort_order": 2},
    ]

    resp = client.post("/api/v1/projects", json=payload)

    assert resp.status_code == 400
    assert resp.json()["code"] == "DUPLICATE"
    assert resp.json()["message"] == "标注结果不能重复"


def test_project_delete_is_blocked_when_scene_categories_exist() -> None:
    client = logged_in_client()
    project_name = f"自测项目-{uuid4().hex[:8]}"
    project = client.post("/api/v1/projects", json=make_payload(project_name)).json()["data"]

    scene_resp = client.post(
        "/api/v1/scene-categories",
        json={
            "project_id": project["id"],
            "level_1": {"mode": "new", "name": "删除保护一级", "definition": "引用保护"},
            "level_2": {"mode": "new", "name": "删除保护二级", "definition": "引用保护"},
            "level_3_name": "删除保护三级",
            "level_3_definition": "用于验证存在场景分类时项目不可删除",
            "keywords": ["删除保护"],
            "area": "中国大陆",
            "remark": "",
        },
    )
    assert scene_resp.status_code == 200

    client.post(f"/api/v1/projects/{project['id']}/disable")
    delete_resp = client.post(f"/api/v1/projects/{project['id']}/delete")

    assert delete_resp.status_code == 400
    assert delete_resp.json()["code"] == "INVALID_STATE"
    assert "场景分类引用" in delete_resp.json()["message"]


def test_project_owner_options_come_from_auth_application_users() -> None:
    client = logged_in_client()

    resp = client.get("/api/v1/projects/owners")

    assert resp.status_code == 200
    users = resp.json()["data"]
    assert [item["display_name"] for item in users] == [
        "通用角色用户",
        "运营人员用户",
        "管理员用户",
    ]
    assert {item["external_uid"] for item in users} == {
        "mock-user-general",
        "mock-user-operator",
        "mock-user-admin",
    }
    assert "张三" not in {item["display_name"] for item in users}
    assert "李四" not in {item["display_name"] for item in users}
    with SessionLocal() as db:
        snapshots = list(
            db.scalars(
                select(AuthUserSnapshot).where(
                    AuthUserSnapshot.provider == "mock",
                    AuthUserSnapshot.is_active.is_(True),
                )
            ).all()
        )
    assert len(snapshots) == 3
