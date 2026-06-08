from __future__ import annotations

from datetime import timedelta
from io import BytesIO
import re
from time import sleep
from uuid import uuid4

from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook
from sqlalchemy import delete, select, update

from app.core.session_store import session_store
from app.db import SessionLocal
from app.main import app
from app.models.time import utc_now
from app.models.logs import AuditOperationLog
from app.models.projects import (
    AnnotationItem,
    AnnotationResultOption,
    DataSource,
    DataSourceFieldSnapshot,
    Project,
    ProjectDisplayField,
    SceneCategoryPrimary,
    SceneCategorySecondary,
    SceneCategoryTertiary,
)
from app.models.auth import AuthUserSnapshot
from app.services.import_job import clear_import_jobs

PROJECT_PREFIX = "场景自测项目-"
IMPORT_TEMPLATE_HEADERS = [
    "一级分类名称",
    "一级分类定义",
    "二级分类名称",
    "二级分类定义",
    "三级分类名称",
    "三级分类定义",
    "关键词",
    "作用区域",
    "备注",
]


def cleanup_scene_projects() -> None:
    with SessionLocal() as db:
        project_ids = list(
            db.scalars(select(Project.id).where(Project.project_name.like(f"{PROJECT_PREFIX}%"))).all()
        )
        if project_ids:
            primary_ids = list(
                db.scalars(select(SceneCategoryPrimary.id).where(SceneCategoryPrimary.project_id.in_(project_ids))).all()
            )
            secondary_ids: list[int] = []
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
                db.execute(delete(SceneCategoryPrimary).where(SceneCategoryPrimary.id.in_(primary_ids)))
            db.execute(delete(AuditOperationLog).where(AuditOperationLog.project_id.in_(project_ids)))
            db.execute(
                delete(AuditOperationLog).where(
                    AuditOperationLog.module_code == "information.scene",
                    AuditOperationLog.actor_id.like("mock-user-%"),
                )
            )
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
    clear_import_jobs()
    cleanup_scene_projects()


def teardown_function() -> None:
    session_store.clear()
    clear_import_jobs()
    cleanup_scene_projects()


def logged_in_client(role_code: str = "admin") -> TestClient:
    client = TestClient(app)
    resp = client.get(
        "/api/auth/login",
        params={"role_code": role_code, "next": "/information/scenes"},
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
        "description": "场景信息 API 自测项目",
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
            }
        ],
        "annotation_items": [
            {
                "source_field_name": "pred_industry",
                "field_type": "string",
                "item_alias": "行业预测结果",
                "sort_order": 1,
            }
        ],
        "result_options": [{"result_name": "通过", "result_code": "pass", "sort_order": 1}],
    }


def create_project(client: TestClient) -> dict:
    project_name = f"{PROJECT_PREFIX}{uuid4().hex[:8]}"
    resp = client.post("/api/v1/projects", json=make_project_payload(project_name))
    assert resp.status_code == 200
    return resp.json()["data"]


def create_scene_category(
    client: TestClient,
    project_id: int,
    *,
    level_1_name: str = "交易服务",
    level_2_name: str = "订单咨询",
    level_3_name: str = "物流进度查询",
) -> dict:
    resp = client.post(
        "/api/v1/scene-categories",
        json={
            "project_id": project_id,
            "level_1": {
                "mode": "new",
                "name": level_1_name,
                "definition": "围绕订单、支付、物流等交易链路的服务场景",
            },
            "level_2": {
                "mode": "new",
                "name": level_2_name,
                "definition": "用户对订单状态和履约进度的咨询",
            },
            "level_3_name": level_3_name,
            "level_3_definition": "识别用户查询物流节点、派送状态和预计送达时间的表达",
            "keywords": ["物流", "派送"],
            "area": "中国大陆",
            "remark": "API 自测样例",
        },
    )
    assert resp.status_code == 200
    return resp.json()["data"]


def build_import_workbook(rows: list[list[str]], headers: list[str] | None = None) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "场景分类导入"
    sheet.append(headers or IMPORT_TEMPLATE_HEADERS)
    for row in rows:
        sheet.append(row)
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def wait_import_job(client: TestClient, import_batch_id: str) -> dict:
    start_resp = client.post(f"/api/v1/import-jobs/{import_batch_id}/start")
    assert start_resp.status_code == 200
    for _ in range(60):
        detail_resp = client.get(f"/api/v1/import-jobs/{import_batch_id}")
        assert detail_resp.status_code == 200
        detail = detail_resp.json()["data"]
        if detail["status"] not in {"running", "cancelling"}:
            return detail
        sleep(0.1)
    raise AssertionError("导入任务未在预期时间内完成")


def test_scene_category_list_candidates_and_filters() -> None:
    client = logged_in_client()
    project = create_project(client)
    first = create_scene_category(client, project["id"])

    level_1_resp = client.get("/api/v1/scene-categories/level-1", params={"project_id": project["id"]})
    assert level_1_resp.status_code == 200
    level_1_items = level_1_resp.json()["data"]
    assert level_1_items == [
        {
            "id": first["level_1_id"],
            "name": "交易服务",
            "definition": "围绕订单、支付、物流等交易链路的服务场景",
        }
    ]

    level_2_resp = client.get(f"/api/v1/scene-categories/level-1/{first['level_1_id']}/level-2")
    assert level_2_resp.status_code == 200
    assert level_2_resp.json()["data"][0]["name"] == "订单咨询"

    list_resp = client.get(
        "/api/v1/scene-categories",
        params={
            "project_id": project["id"],
            "level_1_name": "交易",
            "level_2_name": "订单",
            "level_3_name": "物流",
            "created_by": "管理员用户",
            "area": "中国大陆",
        },
    )

    assert list_resp.status_code == 200
    body = list_resp.json()["data"]
    assert body["total"] == 1
    assert body["items"][0]["project_name"] == project["project_name"]
    assert body["items"][0]["project_code"] == project["project_code"]
    assert re.fullmatch(
        rf"{re.escape(project['project_code'])}\.SCN1-\d{{8}}-\d{{4,}}",
        body["items"][0]["level_1_code"],
    )
    assert re.fullmatch(
        rf"{re.escape(project['project_code'])}\.SCN2-\d{{8}}-\d{{4,}}",
        body["items"][0]["level_2_code"],
    )
    assert re.fullmatch(
        rf"{re.escape(project['project_code'])}\.SCN3-\d{{8}}-\d{{4,}}",
        body["items"][0]["level_3_code"],
    )
    assert body["items"][0]["created_by_id"] == "mock-user-admin"
    assert body["items"][0]["created_by"] == "管理员用户"


def test_scene_category_list_uses_backend_pagination() -> None:
    client = logged_in_client()
    project = create_project(client)
    first = create_scene_category(client, project["id"], level_3_name="分页分类00")
    for index in range(1, 13):
        resp = client.post(
            "/api/v1/scene-categories",
            json={
                "project_id": project["id"],
                "level_1": {"mode": "existing", "id": first["level_1_id"]},
                "level_2": {"mode": "existing", "id": first["level_2_id"]},
                "level_3_name": f"分页分类{index:02d}",
                "level_3_definition": f"分页分类定义{index:02d}",
                "keywords": ["分页", str(index)],
                "area": "中国大陆",
                "remark": "",
            },
        )
        assert resp.status_code == 200

    page_resp = client.get(
        "/api/v1/scene-categories",
        params={"project_id": project["id"], "page": 2, "page_size": 5},
    )

    assert page_resp.status_code == 200
    body = page_resp.json()["data"]
    assert body["total"] == 13
    assert len(body["items"]) == 5


def test_scene_category_list_orders_by_updated_time_desc() -> None:
    client = logged_in_client()
    project = create_project(client)
    older = create_scene_category(
        client,
        project["id"],
        level_1_name="排序一级A",
        level_2_name="排序二级A",
        level_3_name="较早更新分类",
    )
    newer = create_scene_category(
        client,
        project["id"],
        level_1_name="排序一级B",
        level_2_name="排序二级B",
        level_3_name="最近更新分类",
    )
    newest = create_scene_category(
        client,
        project["id"],
        level_1_name="排序一级C",
        level_2_name="排序二级C",
        level_3_name="最新更新分类",
    )
    now = utc_now()
    with SessionLocal() as db:
        db.execute(
            update(SceneCategoryTertiary)
            .where(SceneCategoryTertiary.id == older["level_3_id"])
            .values(updated_at=now - timedelta(days=2))
        )
        db.execute(
            update(SceneCategoryTertiary)
            .where(SceneCategoryTertiary.id == newer["level_3_id"])
            .values(updated_at=now - timedelta(days=1))
        )
        db.execute(
            update(SceneCategoryTertiary)
            .where(SceneCategoryTertiary.id == newest["level_3_id"])
            .values(updated_at=now)
        )
        db.commit()

    list_resp = client.get(
        "/api/v1/scene-categories",
        params={"project_id": project["id"], "page": 1, "page_size": 3},
    )

    assert list_resp.status_code == 200
    items = list_resp.json()["data"]["items"]
    assert [item["level_3_name"] for item in items] == [
        "最新更新分类",
        "最近更新分类",
        "较早更新分类",
    ]


def test_create_scene_category_with_existing_path_and_duplicate_guard() -> None:
    client = logged_in_client()
    project = create_project(client)
    first = create_scene_category(client, project["id"])

    create_resp = client.post(
        "/api/v1/scene-categories",
        json={
            "project_id": project["id"],
            "level_1": {"mode": "existing", "id": first["level_1_id"]},
            "level_2": {"mode": "existing", "id": first["level_2_id"]},
            "level_3_name": "发票开具",
            "level_3_definition": "识别用户咨询发票抬头和开票状态的表达",
            "keywords": "发票;开票",
            "area": "中国大陆",
            "remark": "选择已有路径新增",
        },
    )

    assert create_resp.status_code == 200
    created = create_resp.json()["data"]
    assert created["level_1_id"] == first["level_1_id"]
    assert created["level_2_id"] == first["level_2_id"]
    assert created["level_3_name"] == "发票开具"

    duplicate_request_id = f"test-scene-duplicate-{uuid4().hex[:8]}"
    duplicate_resp = client.post(
        "/api/v1/scene-categories",
        json={
            "project_id": project["id"],
            "level_1": {"mode": "existing", "id": first["level_1_id"]},
            "level_2": {"mode": "existing", "id": first["level_2_id"]},
            "level_3_name": "发票开具",
            "level_3_definition": "重复三级分类",
            "keywords": ["发票"],
            "area": "中国大陆",
            "remark": "",
        },
        headers={"x-request-id": duplicate_request_id},
    )
    assert duplicate_resp.status_code == 400
    assert duplicate_resp.headers["x-request-id"] == duplicate_request_id
    assert duplicate_resp.json()["request_id"] == duplicate_request_id
    assert duplicate_resp.json()["code"] == "DUPLICATE"
    with SessionLocal() as db:
        failure_audit = db.scalar(
            select(AuditOperationLog).where(
                AuditOperationLog.project_id == project["id"],
                AuditOperationLog.operation_code == "scene.create",
                AuditOperationLog.result == "failure",
                AuditOperationLog.request_id == duplicate_request_id,
            )
        )
    assert failure_audit is not None
    assert failure_audit.error_code == "DUPLICATE"


def test_scene_category_validates_required_definitions_and_text_lengths() -> None:
    client = logged_in_client()
    project = create_project(client)

    missing_level_1_definition = client.post(
        "/api/v1/scene-categories",
        json={
            "project_id": project["id"],
            "level_1": {"mode": "new", "name": "一级分类", "definition": ""},
            "level_2": {"mode": "new", "name": "二级分类", "definition": "二级定义"},
            "level_3_name": "三级分类",
            "level_3_definition": "三级定义",
            "keywords": ["关键词"],
            "area": "中国大陆",
            "remark": "",
        },
    )
    assert missing_level_1_definition.status_code == 400
    assert missing_level_1_definition.json()["message"] == "一级分类定义不能为空"

    missing_level_3_definition = client.post(
        "/api/v1/scene-categories",
        json={
            "project_id": project["id"],
            "level_1": {"mode": "new", "name": "一级分类", "definition": "一级定义"},
            "level_2": {"mode": "new", "name": "二级分类", "definition": "二级定义"},
            "level_3_name": "三级分类",
            "level_3_definition": "",
            "keywords": ["关键词"],
            "area": "中国大陆",
            "remark": "",
        },
    )
    assert missing_level_3_definition.status_code == 400
    assert missing_level_3_definition.json()["message"] == "三级分类定义不能为空"

    scene = create_scene_category(client, project["id"])
    long_remark = "长" * 501
    edit_resp = client.patch(
        f"/api/v1/scene-categories/level-3/{scene['level_3_id']}",
        json={
            "level_3_name": scene["level_3_name"],
            "level_3_definition": scene["level_3_definition"],
            "keywords": scene["keywords"],
            "area": scene["area"],
            "remark": long_remark,
        },
    )
    assert edit_resp.status_code == 400
    assert edit_resp.json()["message"] == "备注不能超过 500 字"


def test_edit_and_delete_level_3() -> None:
    client = logged_in_client()
    project = create_project(client)
    first = create_scene_category(client, project["id"])

    edit_resp = client.patch(
        f"/api/v1/scene-categories/level-3/{first['level_3_id']}",
        json={
            "level_3_name": "物流进度主动查询",
            "level_3_definition": "更新后的三级分类定义",
            "keywords": "物流;进度;主动查询",
            "area": "中国大陆",
            "remark": "编辑自测",
        },
    )

    assert edit_resp.status_code == 200
    edited = edit_resp.json()["data"]
    assert edited["level_1_name"] == "交易服务"
    assert edited["level_2_name"] == "订单咨询"
    assert edited["level_3_name"] == "物流进度主动查询"
    assert edited["keywords"] == ["物流", "进度", "主动查询"]
    assert edited["updated_by_id"] == "mock-user-admin"

    delete_resp = client.post(f"/api/v1/scene-categories/level-3/{first['level_3_id']}/delete")
    assert delete_resp.status_code == 200
    assert delete_resp.json()["data"]["deleted"] is True

    list_resp = client.get("/api/v1/scene-categories", params={"project_id": project["id"]})
    names = {item["level_3_name"] for item in list_resp.json()["data"]["items"]}
    assert "物流进度主动查询" not in names

    with SessionLocal() as db:
        audit_codes = list(
            db.scalars(
                select(AuditOperationLog.operation_code)
                .where(AuditOperationLog.project_id == project["id"])
                .order_by(AuditOperationLog.id.asc())
            ).all()
        )
    assert "scene.create" in audit_codes
    assert "scene.update" in audit_codes
    assert "scene.delete" in audit_codes


def test_import_validation_blocks_existing_level_3_without_writing() -> None:
    client = logged_in_client()
    project = create_project(client)
    create_scene_category(client, project["id"])

    resp = client.post(
        "/api/v1/import-jobs/scene_category/validate",
        params={"project_id": project["id"]},
        json={
            "rows": [
                {
                    "level_1_name": "交易服务",
                    "level_1_definition": "这段定义不会覆盖",
                    "level_2_name": "订单咨询",
                    "level_2_definition": "这段定义也不会覆盖",
                    "level_3_name": "物流进度查询",
                    "level_3_definition": "重复三级分类",
                    "keywords": "物流",
                    "area": "中国大陆",
                    "remark": "重复导入",
                }
            ]
        },
    )

    body = resp.json()
    assert resp.status_code == 200
    assert body["code"] == "IMPORT_VALIDATION_ERROR"
    assert body["data"]["errors"][0]["field"] == "level_3_name"
    assert body["data"]["warnings"] == []
    assert body["data"]["summary"]["valid"] == 0

    list_resp = client.get("/api/v1/scene-categories", params={"level_3_name": "重复三级分类"})
    assert list_resp.json()["data"]["total"] == 0


def test_import_template_downloads_excel_with_business_headers() -> None:
    client = logged_in_client()

    resp = client.get("/api/v1/import-jobs/scene_category/template")

    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert "scene_category_import_template.xlsx" in resp.headers["content-disposition"]
    workbook = load_workbook(BytesIO(resp.content), read_only=True)
    sheet = workbook["场景分类导入"]
    headers = [sheet.cell(row=1, column=index).value for index in range(1, len(IMPORT_TEMPLATE_HEADERS) + 1)]
    assert headers == IMPORT_TEMPLATE_HEADERS
    assert "填写说明" in workbook.sheetnames


def test_import_validate_and_commit_excel_file_create_categories() -> None:
    client = logged_in_client()
    project = create_project(client)
    create_scene_category(client, project["id"])
    workbook_bytes = build_import_workbook(
        [
            [
                "交易服务",
                "已有定义不会覆盖",
                "订单咨询",
                "已有定义不会覆盖",
                "发票开具",
                "识别用户咨询发票抬头、开票进度和发票下载的问题",
                "发票;开票",
                "中国大陆",
                "导入新增",
            ],
            [
                "交易服务",
                "已有定义不会覆盖",
                "异常售后",
                "识别异常售后链路",
                "虚假退货识别",
                "识别疑似虚假退货行为",
                "退货;异常",
                "海外",
                "导入新增",
            ],
        ]
    )

    validate_resp = client.post(
        "/api/v1/import-jobs/scene_category/validate",
        params={"project_id": project["id"]},
        files={
            "file": (
                "scene_categories.xlsx",
                workbook_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    validate_body = validate_resp.json()

    assert validate_resp.status_code == 200
    assert validate_body["code"] == "OK"
    assert validate_body["data"]["valid"] is True
    assert validate_body["data"]["summary"] == {"total": 2, "valid": 2}
    assert validate_body["data"]["warnings"][0]["field"] == "一级分类定义"

    commit_detail = wait_import_job(client, validate_body["data"]["import_batch_id"])
    assert commit_detail["status"] == "succeeded"
    assert commit_detail["result_summary"]["created"] == 2

    list_resp = client.get(
        "/api/v1/scene-categories",
        params={"project_id": project["id"], "level_3_name": "发票"},
    )
    assert list_resp.json()["data"]["total"] == 1


def test_import_excel_validation_reports_template_and_row_errors() -> None:
    client = logged_in_client()
    project = create_project(client)
    create_scene_category(client, project["id"])

    missing_header_resp = client.post(
        "/api/v1/import-jobs/scene_category/validate",
        params={"project_id": project["id"]},
        files={
            "file": (
                "scene_categories.xlsx",
                build_import_workbook([], headers=IMPORT_TEMPLATE_HEADERS[:-1]),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert missing_header_resp.status_code == 200
    assert missing_header_resp.json()["code"] == "IMPORT_VALIDATION_ERROR"
    assert missing_header_resp.json()["data"]["errors"][0]["field"] == "模板"

    duplicate_path_resp = client.post(
        "/api/v1/import-jobs/scene_category/validate",
        params={"project_id": project["id"]},
        files={
            "file": (
                "scene_categories.xlsx",
                build_import_workbook(
                    [
                        [
                            "交易服务",
                            "不会覆盖",
                            "订单咨询",
                            "不会覆盖",
                            "物流进度查询",
                            "重复三级分类",
                            "物流",
                            "中国大陆",
                            "重复导入",
                        ]
                    ]
                ),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    duplicate_body = duplicate_path_resp.json()
    assert duplicate_path_resp.status_code == 200
    assert duplicate_body["code"] == "IMPORT_VALIDATION_ERROR"
    assert duplicate_body["data"]["errors"][0]["row_number"] == 2
    assert duplicate_body["data"]["errors"][0]["field"] == "三级分类名称"
    assert duplicate_body["data"]["summary"] == {"total": 1, "valid": 0}


def test_import_excel_validation_summary_counts_row_level_valid_items() -> None:
    client = logged_in_client()
    project = create_project(client)
    create_scene_category(client, project["id"], level_3_name="规格参数咨询")
    create_scene_category(
        client,
        project["id"],
        level_1_name="售后服务",
        level_2_name="物流售后",
        level_3_name="物流进度查询",
    )

    resp = client.post(
        "/api/v1/import-jobs/scene_category/validate",
        params={"project_id": project["id"]},
        files={
            "file": (
                "scene_categories.xlsx",
                build_import_workbook(
                    [
                        [
                            "交易服务",
                            "不会覆盖",
                            "订单咨询",
                            "不会覆盖",
                            "规格参数咨询",
                            "重复三级分类",
                            "规格",
                            "中国大陆",
                            "重复导入",
                        ],
                        [
                            "售后服务",
                            "不会覆盖",
                            "物流售后",
                            "不会覆盖",
                            "物流进度查询",
                            "重复三级分类",
                            "物流",
                            "中国大陆",
                            "重复导入",
                        ],
                        [
                            "售前咨询",
                            "售前场景",
                            "产品咨询",
                            "产品问题",
                            "安装方式咨询",
                            "安装步骤问题",
                            "安装",
                            "中国大陆",
                            "可导入",
                        ],
                        [
                            "售后服务",
                            "售后场景",
                            "退换售后",
                            "退换货问题",
                            "退货流程咨询",
                            "退货流程问题",
                            "退货",
                            "中国非大陆",
                            "可导入",
                        ],
                        [
                            "售后服务",
                            "售后场景",
                            "退换售后",
                            "退换货问题",
                            "退款进度查询",
                            "退款进度问题",
                            "退款",
                            "海外",
                            "可导入",
                        ],
                    ]
                ),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )

    body = resp.json()
    assert resp.status_code == 200
    assert body["code"] == "IMPORT_VALIDATION_ERROR"
    assert body["data"]["summary"] == {"total": 5, "valid": 3}
    assert len(body["data"]["errors"]) == 2


def test_import_excel_validation_reports_all_errors_sorted_by_row_and_field() -> None:
    client = logged_in_client()
    project = create_project(client)

    resp = client.post(
        "/api/v1/import-jobs/scene_category/validate",
        params={"project_id": project["id"]},
        files={
            "file": (
                "scene_categories.xlsx",
                build_import_workbook(
                    [
                        [
                            "",
                            "售前定义",
                            "",
                            "商品定义",
                            "",
                            "第三行错误定义",
                            "",
                            "非法区域",
                            "",
                        ],
                        [
                            "交易服务",
                            "交易定义",
                            "订单咨询",
                            "订单定义",
                            "非法区域分类",
                            "非法区域定义",
                            "非法区域关键词",
                            "火星",
                            "",
                        ],
                        [
                            "交易服务",
                            "交易定义",
                            "订单咨询",
                            "订单定义",
                            "重复三级",
                            "重复三级定义",
                            "重复关键词",
                            "中国大陆",
                            "",
                        ],
                        [
                            "交易服务",
                            "交易定义",
                            "订单咨询",
                            "订单定义",
                            "重复三级",
                            "重复三级定义",
                            "重复关键词",
                            "中国大陆",
                            "",
                        ],
                    ]
                ),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )

    body = resp.json()
    assert resp.status_code == 200
    assert body["code"] == "IMPORT_VALIDATION_ERROR"
    assert body["data"]["summary"] == {"total": 4, "valid": 0}
    assert body["data"]["errors"] == [
        {"row_number": 2, "field": "一级分类名称", "message": "字段不能为空"},
        {"row_number": 2, "field": "二级分类名称", "message": "字段不能为空"},
        {"row_number": 2, "field": "三级分类名称", "message": "字段不能为空"},
        {"row_number": 2, "field": "关键词", "message": "字段不能为空"},
        {"row_number": 2, "field": "作用区域", "message": "作用区域非法"},
        {"row_number": 3, "field": "作用区域", "message": "作用区域非法"},
        {"row_number": 4, "field": "三级分类名称", "message": "导入文件内路径重复"},
        {"row_number": 5, "field": "三级分类名称", "message": "导入文件内路径重复"},
    ]


def test_import_validation_requires_business_fields_and_limits_lengths() -> None:
    client = logged_in_client()
    project = create_project(client)

    required_resp = client.post(
        "/api/v1/import-jobs/scene_category/validate",
        params={"project_id": project["id"]},
        json={
            "rows": [
                {
                    "level_1_name": "交易服务",
                    "level_1_definition": "",
                    "level_2_name": "订单咨询",
                    "level_2_definition": "订单定义",
                    "level_3_name": "物流进度查询",
                    "level_3_definition": "物流定义",
                    "keywords": "物流",
                    "area": "中国大陆",
                    "remark": "",
                },
                {
                    "level_1_name": "交易服务",
                    "level_1_definition": "交易定义",
                    "level_2_name": "订单咨询",
                    "level_2_definition": "订单定义",
                    "level_3_name": "物流进度查询",
                    "level_3_definition": "物流定义",
                    "keywords": "",
                    "area": "中国大陆",
                    "remark": "",
                },
            ]
        },
    )
    assert required_resp.status_code == 200
    required_body = required_resp.json()
    assert required_body["code"] == "IMPORT_VALIDATION_ERROR"
    assert required_body["data"]["errors"] == [
        {"row_number": 1, "field": "level_1_definition", "message": "字段不能为空"},
        {"row_number": 1, "field": "level_3_name", "message": "导入文件内路径重复"},
        {"row_number": 2, "field": "keywords", "message": "字段不能为空"},
        {"row_number": 2, "field": "level_3_name", "message": "导入文件内路径重复"},
    ]

    long_resp = client.post(
        "/api/v1/import-jobs/scene_category/validate",
        params={"project_id": project["id"]},
        json={
            "rows": [
                {
                    "level_1_name": "交易服务",
                    "level_1_definition": "交易定义",
                    "level_2_name": "订单咨询",
                    "level_2_definition": "订单定义",
                    "level_3_name": "物流进度查询",
                    "level_3_definition": "物流定义",
                    "keywords": "物流",
                    "area": "中国大陆",
                    "remark": "长" * 501,
                }
            ]
        },
    )
    assert long_resp.status_code == 200
    assert long_resp.json()["data"]["errors"] == [
        {"row_number": 1, "field": "remark", "message": "字段不能超过 500 字"}
    ]


def test_import_validation_reports_all_duplicate_path_rows() -> None:
    client = logged_in_client()
    project = create_project(client)
    rows = [
        {
            "level_1_name": "交易服务",
            "level_1_definition": "交易定义",
            "level_2_name": "订单咨询",
            "level_2_definition": "订单定义",
            "level_3_name": "物流进度查询",
            "level_3_definition": "物流定义",
            "keywords": "物流",
            "area": "中国大陆",
            "remark": "",
        },
        {
            "level_1_name": "交易服务",
            "level_1_definition": "交易定义",
            "level_2_name": "订单咨询",
            "level_2_definition": "订单定义",
            "level_3_name": "物流进度查询",
            "level_3_definition": "物流定义",
            "keywords": "物流",
            "area": "中国大陆",
            "remark": "",
        },
    ]

    resp = client.post(
        "/api/v1/import-jobs/scene_category/validate",
        params={"project_id": project["id"]},
        json={"rows": rows},
    )

    assert resp.status_code == 200
    assert resp.json()["data"]["errors"] == [
        {"row_number": 1, "field": "level_3_name", "message": "导入文件内路径重复"},
        {"row_number": 2, "field": "level_3_name", "message": "导入文件内路径重复"},
    ]


def test_import_validation_rejects_too_many_rows() -> None:
    client = logged_in_client()
    project = create_project(client)
    row = {
        "level_1_name": "交易服务",
        "level_1_definition": "交易定义",
        "level_2_name": "订单咨询",
        "level_2_definition": "订单定义",
        "level_3_name": "物流进度查询",
        "level_3_definition": "物流定义",
        "keywords": "物流",
        "area": "中国大陆",
        "remark": "",
    }

    resp = client.post(
        "/api/v1/import-jobs/scene_category/validate",
        params={"project_id": project["id"]},
        json={"rows": [row] * 2001},
    )

    assert resp.status_code == 400
    assert resp.json()["message"] == "单次导入最多支持 2000 行"


def test_import_validate_and_commit_create_categories() -> None:
    client = logged_in_client()
    project = create_project(client)
    create_scene_category(client, project["id"])
    rows = [
        {
            "level_1_name": "交易服务",
            "level_1_definition": "已有定义不会覆盖",
            "level_2_name": "订单咨询",
            "level_2_definition": "已有定义不会覆盖",
            "level_3_name": "发票开具",
            "level_3_definition": "识别用户咨询发票抬头、开票进度和发票下载的问题",
            "keywords": "发票;开票",
            "area": "中国大陆",
            "remark": "导入新增",
        },
        {
            "level_1_name": "交易服务",
            "level_1_definition": "已有定义不会覆盖",
            "level_2_name": "异常售后",
            "level_2_definition": "识别异常售后链路",
            "level_3_name": "虚假退货识别",
            "level_3_definition": "识别疑似虚假退货行为",
            "keywords": ["退货", "异常"],
            "area": "海外",
            "remark": "导入新增",
        },
    ]

    validate_resp = client.post(
        "/api/v1/import-jobs/scene_category/validate",
        params={"project_id": project["id"]},
        json={"rows": rows},
    )
    validate_body = validate_resp.json()

    assert validate_resp.status_code == 200
    assert validate_body["code"] == "OK"
    assert validate_body["data"]["valid"] is True
    assert validate_body["data"]["summary"]["valid"] == 2
    assert validate_body["data"]["warnings"]

    commit_detail = wait_import_job(client, validate_body["data"]["import_batch_id"])
    assert commit_detail["status"] == "succeeded"
    assert commit_detail["result_summary"]["created"] == 2

    list_resp = client.get(
        "/api/v1/scene-categories",
        params={"project_id": project["id"], "level_3_name": "发票"},
    )
    assert list_resp.json()["data"]["total"] == 1

    with SessionLocal() as db:
        import_logs = list(
            db.scalars(
                select(AuditOperationLog).where(
                    AuditOperationLog.operation_code == "scene.import",
                    AuditOperationLog.actor_id == "mock-user-admin",
                )
            ).all()
        )
    assert import_logs


def test_scene_permissions_follow_role_matrix() -> None:
    admin = logged_in_client("admin")
    project = create_project(admin)
    scene = create_scene_category(admin, project["id"])

    general = logged_in_client("general")
    list_resp = general.get("/api/v1/scene-categories", params={"project_id": project["id"]})
    assert list_resp.status_code == 200
    create_resp = general.post(
        "/api/v1/scene-categories",
        json={
            "project_id": project["id"],
            "level_1": {"mode": "existing", "id": scene["level_1_id"]},
            "level_2": {"mode": "existing", "id": scene["level_2_id"]},
            "level_3_name": "通用角色越权新增",
            "level_3_definition": "越权新增定义",
            "keywords": ["越权"],
            "area": "中国大陆",
            "remark": "",
        },
    )
    assert create_resp.status_code == 403

    operator = logged_in_client("operator")
    delete_resp = operator.post(f"/api/v1/scene-categories/level-3/{scene['level_3_id']}/delete")
    assert delete_resp.status_code == 403

    admin_delete_resp = admin.post(f"/api/v1/scene-categories/level-3/{scene['level_3_id']}/delete")
    assert admin_delete_resp.status_code == 200
