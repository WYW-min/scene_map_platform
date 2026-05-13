from __future__ import annotations

from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.adapters.datasource import DataSourceHealthStatus
from app.core.exceptions import SceneMapError
from app.core.session_store import session_store
from app.db import SessionLocal
from app.main import app
from app.models.projects import (
    AnnotationItem,
    AnnotationResultOption,
    DataSource,
    DataSourceFieldSnapshot,
    Project,
    ProjectDisplayField,
)
from app.services.projects import ProjectService


class FailingDataSourceProvider:
    def list_data_sources(self) -> list[dict]:
        return []

    def list_fields(self, data_source: str) -> list[dict]:
        raise SceneMapError("DATASOURCE_NOT_FOUND", "数据源不存在或无权限访问", status_code=404)

    def health_check(self, timeout_seconds: float | None = None) -> DataSourceHealthStatus:
        return DataSourceHealthStatus(provider="failing", status="unhealthy", latency_ms=0.0)


def cleanup_projects(prefix: str = "自测项目-") -> None:
    with SessionLocal() as db:
        project_ids = list(
            db.scalars(select(Project.id).where(Project.project_name.like(f"{prefix}%"))).all()
        )
        if project_ids:
            db.execute(
                delete(DataSourceFieldSnapshot).where(
                    DataSourceFieldSnapshot.project_id.in_(project_ids)
                )
            )
            db.execute(
                delete(ProjectDisplayField).where(ProjectDisplayField.project_id.in_(project_ids))
            )
            db.execute(delete(AnnotationItem).where(AnnotationItem.project_id.in_(project_ids)))
            db.execute(
                delete(AnnotationResultOption).where(
                    AnnotationResultOption.project_id.in_(project_ids)
                )
            )
            db.execute(delete(DataSource).where(DataSource.project_id.in_(project_ids)))
            db.execute(delete(Project).where(Project.id.in_(project_ids)))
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
        "owner_id": "owner-001",
        "owner_name": "王运营",
        "start_date": "2026-05-01",
        "end_date": "2026-12-31",
        "description": "API 自测项目",
        "data_source": {
            "source_type": "clickhouse",
            "source_name": "ODS_print_records",
            "source_table": "ODS_print_records",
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

    create_resp = client.post("/api/v1/projects", json=make_payload(project_name))

    assert create_resp.status_code == 200
    created = create_resp.json()["data"]
    assert created["project_name"] == project_name
    assert created["status"] == "enabled"
    assert created["data_source"]["source_table"] == "ODS_print_records"
    assert len(created["display_fields"]) == 2
    assert created["annotation_items"][0]["item_alias"] == "行业预测结果"
    assert [item["result_code"] for item in created["result_options"]] == [
        "pass",
        "pending",
        "reject",
    ]

    duplicate_resp = client.post("/api/v1/projects", json=make_payload(project_name))
    assert duplicate_resp.status_code == 400
    assert duplicate_resp.json()["code"] == "DUPLICATE"

    detail_resp = client.get(f"/api/v1/projects/{created['id']}")
    assert detail_resp.status_code == 200
    assert detail_resp.json()["data"]["project_code"].startswith("PRJ-")
    assert detail_resp.json()["data"]["created_by"] == "system"

    list_resp = client.get(
        "/api/v1/projects",
        params={"project_name": project_name, "created_by": "system"},
    )
    assert list_resp.status_code == 200
    assert list_resp.json()["data"]["total"] == 1


def test_project_source_fields_fallback_to_snapshot() -> None:
    client = logged_in_client()
    project_name = f"自测项目-{uuid4().hex[:8]}"
    created = client.post("/api/v1/projects", json=make_payload(project_name)).json()["data"]

    with SessionLocal() as db:
        data_source = db.scalar(
            select(DataSource).where(DataSource.project_id == created["id"])
        )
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

    missing_resp = client.get(f"/api/v1/projects/{created['id']}")
    assert missing_resp.status_code == 404


def test_project_datasource_field_mock_and_validation() -> None:
    client = logged_in_client()

    sources_resp = client.get("/api/v1/projects/data-sources")
    assert sources_resp.status_code == 200
    assert any(item["source_table"] == "ODS_print_records" for item in sources_resp.json()["data"])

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
