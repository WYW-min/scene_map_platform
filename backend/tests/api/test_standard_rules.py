from __future__ import annotations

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
from app.models.auth import AuthUserSnapshot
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
from app.models.rules import StandardRule, StandardRuleItem, StandardRuleVersion
from app.services.import_job import clear_import_jobs
from app.services.project import ProjectService

PROJECT_PREFIX = "规则自测项目-"
IMPORT_TEMPLATE_HEADERS = [
    "所属标准规则名称",
    "所属规则类型",
    "所属规则一级分类",
    "所属规则二级分类",
    "所属规则三级分类",
    "规则项序号",
    "规则项字段",
    "操作符",
    "比较值",
    "权重",
    "规则项连接关系",
    "所属规则备注",
]


def cleanup_rule_projects() -> None:
    with SessionLocal() as db:
        project_ids = list(
            db.scalars(
                select(Project.id).where(Project.project_name.like(f"{PROJECT_PREFIX}%"))
            ).all()
        )
        if project_ids:
            rule_ids = list(
                db.scalars(
                    select(StandardRule.id).where(StandardRule.project_id.in_(project_ids))
                ).all()
            )
            if rule_ids:
                version_ids = list(
                    db.scalars(
                        select(StandardRuleVersion.id).where(
                            StandardRuleVersion.rule_id.in_(rule_ids)
                        )
                    ).all()
                )
                db.execute(
                    update(StandardRule)
                    .where(StandardRule.id.in_(rule_ids))
                    .values(current_version_id=None)
                )
                if version_ids:
                    db.execute(
                        delete(StandardRuleItem).where(
                            StandardRuleItem.rule_version_id.in_(version_ids)
                        )
                    )
                    db.execute(
                        delete(StandardRuleVersion).where(StandardRuleVersion.id.in_(version_ids))
                    )
                db.execute(delete(StandardRule).where(StandardRule.id.in_(rule_ids)))
            primary_ids = list(
                db.scalars(
                    select(SceneCategoryPrimary.id).where(
                        SceneCategoryPrimary.project_id.in_(project_ids)
                    )
                ).all()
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
                db.execute(
                    delete(SceneCategoryPrimary).where(SceneCategoryPrimary.id.in_(primary_ids))
                )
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
    clear_import_jobs()
    cleanup_rule_projects()


def teardown_function() -> None:
    session_store.clear()
    clear_import_jobs()
    cleanup_rule_projects()


def logged_in_client(role_code: str = "admin") -> TestClient:
    client = TestClient(app)
    resp = client.get(
        "/api/auth/login",
        params={"role_code": role_code, "next": "/standard-library"},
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
        "description": "标准规则 API 自测项目",
        "data_source": {
            "connection_code": "static_local",
            "source_name": "ODS_print_records",
            "source_identifier": "ODS_print_records",
            "description": "字段由本地 mock 提供",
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
    resp = client.post(
        "/api/v1/projects", json=make_project_payload(f"{PROJECT_PREFIX}{uuid4().hex[:8]}")
    )
    assert resp.status_code == 200
    return resp.json()["data"]


def create_scene_category(
    client: TestClient,
    project_id: int,
    level_3_name: str = "物流进度查询",
    level_1_name: str | None = None,
    online: bool = True,
) -> dict:
    level_1_name = level_1_name or f"交易服务-{uuid4().hex[:4]}"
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
                "name": f"订单咨询-{uuid4().hex[:4]}",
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
    scene = resp.json()["data"]
    if not online:
        return scene
    online_resp = client.post(f"/api/v1/scene-categories/level-3/{scene['level_3_id']}/online")
    assert online_resp.status_code == 200
    return online_resp.json()["data"]


def make_rule_payload(
    project_id: int, level_3_id: int, name: str, *, publish: bool = False
) -> dict:
    return {
        "project_id": project_id,
        "tertiary_category_id": level_3_id,
        "rule_name": name,
        "rule_type": "deterministic",
        "reference_text": "用于识别物流进度咨询",
        "publish": publish,
        "items": [
            {
                "source_field_name": "print_content",
                "field_type": "string",
                "field_label": "打印内容",
                "operator": "包含",
                "compare_value": "物流",
                "compare_value_end": "",
                "weight": 100,
                "logic_relation": "",
                "remark": "",
                "sort_order": 1,
            }
        ],
    }


def build_import_workbook(rows: list[list[object]], headers: list[str] | None = None) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "标准规则导入"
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


def test_rule_create_detail_edit_publish_offline_republish_and_delete() -> None:
    client = logged_in_client()
    project = create_project(client)
    scene = create_scene_category(client, project["id"])

    create_resp = client.post(
        "/api/v1/rules",
        json=make_rule_payload(
            project["id"], scene["level_3_id"], f"物流识别规则-{uuid4().hex[:6]}"
        ),
    )
    assert create_resp.status_code == 200
    created = create_resp.json()["data"]
    assert re.fullmatch(
        rf"{re.escape(project['project_code'])}\.RULE-\d{{8}}-\d{{4,}}",
        created["rule_code"],
    )
    assert created["status"] == "unpublished"
    assert created["current_version_label"] == "V1.0"
    assert created["version_count"] == 1
    assert created["item_count"] == 1
    assert created["weight_total"] == 100

    update_payload = make_rule_payload(project["id"], scene["level_3_id"], created["rule_name"])
    update_payload["items"] = [
        {
            "source_field_name": "print_count",
            "field_type": "int",
            "field_label": "打印张数",
            "operator": "大于",
            "compare_value": "0",
            "compare_value_end": "",
            "weight": 40,
            "logic_relation": "and",
            "remark": "",
            "sort_order": 1,
        },
        {
            "source_field_name": "print_content",
            "field_type": "string",
            "field_label": "打印内容",
            "operator": "包含",
            "compare_value": "物流",
            "compare_value_end": "",
            "weight": 40,
            "logic_relation": "",
            "remark": "",
            "sort_order": 2,
        },
    ]
    update_resp = client.patch(f"/api/v1/rules/{created['id']}", json=update_payload)
    assert update_resp.status_code == 200
    updated = update_resp.json()["data"]
    assert updated["current_version_label"] == "V1.1"
    assert updated["version_count"] == 2
    assert updated["status"] == "unpublished"
    assert len(updated["versions"]) == 2
    assert "且" in updated["logic_expression"]
    with SessionLocal() as db:
        update_audit_count_before = len(
            list(
                db.scalars(
                    select(AuditOperationLog.id).where(
                        AuditOperationLog.operation_code == "rule.update",
                        AuditOperationLog.target_id == str(created["id"]),
                    )
                ).all()
            )
        )

    noop_update_resp = client.patch(f"/api/v1/rules/{created['id']}", json=update_payload)
    assert noop_update_resp.status_code == 200
    noop_updated = noop_update_resp.json()["data"]
    assert noop_updated["current_version_label"] == "V1.1"
    assert noop_updated["version_count"] == 2
    assert len(noop_updated["versions"]) == 2
    with SessionLocal() as db:
        update_audit_count_after = len(
            list(
                db.scalars(
                    select(AuditOperationLog.id).where(
                        AuditOperationLog.operation_code == "rule.update",
                        AuditOperationLog.target_id == str(created["id"]),
                    )
                ).all()
            )
        )
    assert update_audit_count_after == update_audit_count_before

    publish_resp = client.post(f"/api/v1/rules/{created['id']}/publish")
    assert publish_resp.status_code == 200
    assert publish_resp.json()["data"]["status"] == "active"

    active_delete_request_id = f"test-rule-delete-{uuid4().hex[:8]}"
    active_delete_resp = client.post(
        f"/api/v1/rules/{created['id']}/delete",
        headers={"x-request-id": active_delete_request_id},
    )
    assert active_delete_resp.status_code == 400
    assert active_delete_resp.headers["x-request-id"] == active_delete_request_id
    assert active_delete_resp.json()["request_id"] == active_delete_request_id
    assert active_delete_resp.json()["code"] == "INVALID_STATE"
    with SessionLocal() as db:
        failure_audit = db.scalar(
            select(AuditOperationLog).where(
                AuditOperationLog.operation_code == "rule.delete",
                AuditOperationLog.target_id == str(created["id"]),
                AuditOperationLog.result == "failure",
                AuditOperationLog.request_id == active_delete_request_id,
            )
        )
    assert failure_audit is not None
    assert failure_audit.error_code == "INVALID_STATE"

    offline_resp = client.post(f"/api/v1/rules/{created['id']}/offline")
    assert offline_resp.status_code == 200
    assert offline_resp.json()["data"]["status"] == "offline"

    republish_resp = client.post(f"/api/v1/rules/{created['id']}/publish")
    assert republish_resp.status_code == 200
    assert republish_resp.json()["data"]["status"] == "active"

    client.post(f"/api/v1/rules/{created['id']}/offline")
    delete_resp = client.post(f"/api/v1/rules/{created['id']}/delete")
    assert delete_resp.status_code == 200
    assert delete_resp.json()["data"]["delete_mode"] == "soft"

    list_resp = client.get("/api/v1/rules", params={"project_id": project["id"]})
    assert list_resp.json()["data"]["total"] == 0


def test_rule_create_requires_online_scene_category() -> None:
    client = logged_in_client()
    project = create_project(client)
    scene = create_scene_category(client, project["id"], online=False)

    create_resp = client.post(
        "/api/v1/rules",
        json=make_rule_payload(
            project["id"], scene["level_3_id"], f"草稿场景规则-{uuid4().hex[:6]}"
        ),
    )
    assert create_resp.status_code == 400
    assert create_resp.json()["code"] == "INVALID_STATE"
    assert create_resp.json()["message"] == "场景信息未上线，不允许新引用"

    category_paths_resp = client.get(
        "/api/v1/rules/category-paths", params={"project_id": project["id"]}
    )
    assert category_paths_resp.status_code == 200
    assert category_paths_resp.json()["data"] == []

    online_resp = client.post(f"/api/v1/scene-categories/level-3/{scene['level_3_id']}/online")
    assert online_resp.status_code == 200
    create_after_online = client.post(
        "/api/v1/rules",
        json=make_rule_payload(
            project["id"], scene["level_3_id"], f"上线场景规则-{uuid4().hex[:6]}"
        ),
    )
    assert create_after_online.status_code == 200


def test_rule_save_and_publish_list_filters_and_hard_delete_unpublished() -> None:
    client = logged_in_client()
    project = create_project(client)
    scene = create_scene_category(client, project["id"])
    rule_name = f"保存并发布规则-{uuid4().hex[:6]}"

    active_resp = client.post(
        "/api/v1/rules",
        json=make_rule_payload(project["id"], scene["level_3_id"], rule_name, publish=True),
    )
    assert active_resp.status_code == 200
    active = active_resp.json()["data"]
    assert active["status"] == "active"

    list_resp = client.get(
        "/api/v1/rules",
        params={
            "project_id": project["id"],
            "level_1_id": scene["level_1_id"],
            "level_2_id": scene["level_2_id"],
            "level_3_id": scene["level_3_id"],
            "area": scene["area"],
            "status": "active",
            "created_by": "管理员用户",
            "keyword": "保存并发布",
        },
    )
    assert list_resp.status_code == 200
    assert list_resp.json()["data"]["total"] == 1
    listed = list_resp.json()["data"]["items"][0]
    assert listed["area"] == scene["area"]
    assert listed["version_count"] == 1
    assert listed["last_edited_by"] == "管理员用户"
    assert listed["last_edited_at"]

    draft_name = f"待删除未发布规则-{uuid4().hex[:6]}"
    draft = client.post(
        "/api/v1/rules",
        json=make_rule_payload(project["id"], scene["level_3_id"], draft_name),
    ).json()["data"]
    delete_resp = client.post(f"/api/v1/rules/{draft['id']}/delete")
    assert delete_resp.status_code == 200
    assert delete_resp.json()["data"]["delete_mode"] == "hard"
    assert client.get(f"/api/v1/rules/{draft['id']}").status_code == 404


def test_rule_filter_options_are_lightweight_and_rule_scoped() -> None:
    client = logged_in_client()
    project = create_project(client)
    scene_with_rule = create_scene_category(
        client,
        project["id"],
        level_3_name="筛选项已有规则三级",
        level_1_name="筛选项已有规则一级",
    )
    create_scene_category(
        client,
        project["id"],
        level_3_name="筛选项无规则三级",
        level_1_name="筛选项无规则一级",
    )
    rule_name = f"筛选项规则-{uuid4().hex[:6]}"
    create_resp = client.post(
        "/api/v1/rules",
        json=make_rule_payload(project["id"], scene_with_rule["level_3_id"], rule_name),
    )
    assert create_resp.status_code == 200

    options_resp = client.get(
        "/api/v1/rules/filter-options",
        params={"project_id": project["id"]},
    )

    assert options_resp.status_code == 200
    options = options_resp.json()["data"]
    assert options["rule_names"] == [rule_name]
    assert options["created_by"] == ["管理员用户"]
    assert options["statuses"] == [{"status": "unpublished", "status_label": "未发布"}]
    assert [item["level_3_name"] for item in options["category_paths"]] == ["筛选项已有规则三级"]


def test_rule_filter_options_keep_historical_category_after_scene_offline() -> None:
    client = logged_in_client()
    project = create_project(client)
    scene = create_scene_category(client, project["id"])
    rule_name = f"历史分类筛选规则-{uuid4().hex[:6]}"
    create_resp = client.post(
        "/api/v1/rules",
        json=make_rule_payload(project["id"], scene["level_3_id"], rule_name),
    )
    assert create_resp.status_code == 200

    offline_resp = client.post(f"/api/v1/scene-categories/level-3/{scene['level_3_id']}/offline")
    assert offline_resp.status_code == 200

    category_paths_resp = client.get(
        "/api/v1/rules/category-paths", params={"project_id": project["id"]}
    )
    assert category_paths_resp.status_code == 200
    assert category_paths_resp.json()["data"] == []

    options_resp = client.get("/api/v1/rules/filter-options", params={"project_id": project["id"]})
    assert options_resp.status_code == 200
    options = options_resp.json()["data"]
    assert [item["level_3_name"] for item in options["category_paths"]] == [scene["level_3_name"]]

    list_resp = client.get(
        "/api/v1/rules",
        params={"project_id": project["id"], "level_3_id": scene["level_3_id"]},
    )
    assert list_resp.status_code == 200
    assert list_resp.json()["data"]["total"] == 1


def test_rule_list_order_is_stable_after_status_changes() -> None:
    client = logged_in_client()
    project = create_project(client)
    scene = create_scene_category(client, project["id"])
    older = client.post(
        "/api/v1/rules",
        json=make_rule_payload(
            project["id"], scene["level_3_id"], f"稳定排序旧规则-{uuid4().hex[:6]}"
        ),
    ).json()["data"]
    newer = client.post(
        "/api/v1/rules",
        json=make_rule_payload(
            project["id"], scene["level_3_id"], f"稳定排序新规则-{uuid4().hex[:6]}"
        ),
    ).json()["data"]

    before = client.get("/api/v1/rules", params={"project_id": project["id"]}).json()["data"][
        "items"
    ]
    assert [item["id"] for item in before[:2]] == [newer["id"], older["id"]]

    assert client.post(f"/api/v1/rules/{older['id']}/publish").status_code == 200
    assert client.post(f"/api/v1/rules/{older['id']}/offline").status_code == 200

    after = client.get("/api/v1/rules", params={"project_id": project["id"]}).json()["data"][
        "items"
    ]
    assert [item["id"] for item in after[:2]] == [newer["id"], older["id"]]


def test_rule_item_validation_blocks_invalid_operator_and_weight() -> None:
    client = logged_in_client()
    project = create_project(client)
    scene = create_scene_category(client, project["id"])
    payload = make_rule_payload(project["id"], scene["level_3_id"], f"非法规则-{uuid4().hex[:6]}")
    payload["items"][0]["source_field_name"] = "print_count"
    payload["items"][0]["operator"] = "包含"
    payload["items"][0]["compare_value"] = "物流"

    invalid_operator = client.post("/api/v1/rules", json=payload)
    assert invalid_operator.status_code == 400
    assert invalid_operator.json()["code"] == "INVALID_PARAM"
    assert invalid_operator.json()["message"] == "第 1 条规则项：操作符与字段类型不匹配"

    payload = make_rule_payload(
        project["id"], scene["level_3_id"], f"数值区间非法规则-{uuid4().hex[:6]}"
    )
    payload["items"] = [
        {
            "source_field_name": "print_count",
            "field_type": "int",
            "field_label": "打印张数",
            "operator": "介于",
            "compare_value": "10",
            "compare_value_end": "1",
            "weight": 40,
            "logic_relation": "and",
            "remark": "",
            "sort_order": 1,
        },
        {
            "source_field_name": "print_content",
            "field_type": "string",
            "field_label": "打印内容",
            "operator": "包含",
            "compare_value": "物流",
            "compare_value_end": "",
            "weight": 40,
            "logic_relation": "",
            "remark": "",
            "sort_order": 2,
        },
    ]
    invalid_range = client.post("/api/v1/rules", json=payload)
    assert invalid_range.status_code == 400
    assert invalid_range.json()["message"] == "第 1 条规则项：数值区间下限不能大于上限"

    payload = make_rule_payload(
        project["id"], scene["level_3_id"], f"权重非法规则-{uuid4().hex[:6]}"
    )
    payload["items"][0]["weight"] = 70
    invalid_weight = client.post("/api/v1/rules", json=payload)
    assert invalid_weight.status_code == 400
    assert invalid_weight.json()["code"] == "INVALID_PARAM"


def test_rule_import_template_validate_commit_and_anchor_row_semantics() -> None:
    client = logged_in_client()
    project = create_project(client)
    scene = create_scene_category(client, project["id"])

    template_resp = client.get("/api/v1/import-jobs/standard_rule/template")
    assert template_resp.status_code == 200
    workbook = load_workbook(BytesIO(template_resp.content), read_only=True)
    sheet = workbook["标准规则导入"]
    headers = [
        sheet.cell(row=1, column=index).value
        for index in range(1, len(IMPORT_TEMPLATE_HEADERS) + 1)
    ]
    assert headers == IMPORT_TEMPLATE_HEADERS

    blank_weight_bytes = build_import_workbook(
        [
            [
                "空权重导入规则",
                "确定性",
                scene["level_1_name"],
                scene["level_2_name"],
                scene["level_3_name"],
                1,
                "print_content",
                "包含",
                "物流",
                "",
                "",
                "",
            ],
        ]
    )
    blank_weight_resp = client.post(
        "/api/v1/import-jobs/standard_rule/validate",
        params={"project_id": project["id"]},
        files={
            "file": (
                "standard_rules_blank_weight.xlsx",
                blank_weight_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    blank_weight_body = blank_weight_resp.json()
    assert blank_weight_resp.status_code == 200
    assert blank_weight_body["data"]["summary"] == {"total": 1, "valid": 0}
    assert blank_weight_body["data"]["errors"][0]["field"] == "权重"
    assert blank_weight_body["data"]["errors"][0]["message"] == "字段不能为空"

    workbook_bytes = build_import_workbook(
        [
            [
                "导入合并规则",
                "确定性",
                scene["level_1_name"],
                scene["level_2_name"],
                scene["level_3_name"],
                1,
                "print_count",
                "大于",
                "0",
                40,
                "且",
                "导入合并规则备注",
            ],
            [
                "导入合并规则",
                "",
                "",
                "",
                "",
                2,
                "print_content",
                "包含",
                "物流",
                40,
                "",
                "第二行备注会被忽略",
            ],
        ]
    )
    validate_resp = client.post(
        "/api/v1/import-jobs/standard_rule/validate",
        params={"project_id": project["id"]},
        files={
            "file": (
                "standard_rules.xlsx",
                workbook_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    validate_body = validate_resp.json()
    assert validate_resp.status_code == 200
    assert validate_body["code"] == "OK"
    assert validate_body["data"]["summary"] == {"total": 2, "valid": 2}

    commit_detail = wait_import_job(client, validate_body["data"]["import_batch_id"])
    assert commit_detail["status"] == "succeeded"
    assert commit_detail["result_summary"]["created_rules"] == 1
    assert commit_detail["result_summary"]["created_items"] == 2

    list_resp = client.get(
        "/api/v1/rules",
        params={"project_id": project["id"], "keyword": "导入合并规则"},
    )
    assert list_resp.status_code == 200
    imported = list_resp.json()["data"]["items"][0]
    assert imported["level_3_id"] == scene["level_3_id"]
    assert imported["reference_text"] == "导入合并规则备注"

    detail_resp = client.get(f"/api/v1/rules/{imported['id']}")
    assert detail_resp.status_code == 200
    assert [item["remark"] for item in detail_resp.json()["data"]["current_items"]] == ["", ""]

    other_scene = create_scene_category(
        client, project["id"], level_3_name=f"发票开具-{uuid4().hex[:4]}"
    )
    anchor_rule_name = f"按名称分组规则-{uuid4().hex[:6]}"
    anchor_resp = client.post(
        "/api/v1/import-jobs/standard_rule/validate",
        params={"project_id": project["id"]},
        json={
            "rows": [
                {
                    "project_id": project["id"],
                    "level_1_name": scene["level_1_name"],
                    "level_2_name": scene["level_2_name"],
                    "level_3_name": scene["level_3_name"],
                    "rule_name": anchor_rule_name,
                    "rule_type": "确定性",
                    "item_order": 1,
                    "source_field_name": "print_content",
                    "operator": "包含",
                    "compare_value": "物流",
                    "weight": 50,
                    "logic_relation": "且",
                    "reference_text": "只读取第一条规则项的备注",
                },
                {
                    "project_id": project["id"],
                    "level_1_name": other_scene["level_1_name"],
                    "level_2_name": other_scene["level_2_name"],
                    "level_3_name": other_scene["level_3_name"],
                    "rule_name": anchor_rule_name,
                    "rule_type": "非确定性",
                    "item_order": 2,
                    "source_field_name": "print_content",
                    "operator": "包含",
                    "compare_value": "发票",
                    "weight": 50,
                    "logic_relation": "",
                    "reference_text": "第二行备注会被忽略",
                },
            ]
        },
    )
    assert anchor_resp.status_code == 200
    anchor_body = anchor_resp.json()
    assert anchor_body["code"] == "OK"
    assert anchor_body["data"]["summary"] == {"total": 2, "valid": 2}

    anchor_commit = wait_import_job(client, anchor_body["data"]["import_batch_id"])
    assert anchor_commit["status"] == "succeeded"

    anchor_list = client.get(
        "/api/v1/rules",
        params={"project_id": project["id"], "keyword": anchor_rule_name},
    ).json()["data"]["items"]
    assert len(anchor_list) == 1
    assert anchor_list[0]["level_3_id"] == scene["level_3_id"]
    assert anchor_list[0]["rule_type"] == "deterministic"
    assert anchor_list[0]["reference_text"] == "只读取第一条规则项的备注"


def test_rule_import_rejects_draft_scene_category() -> None:
    client = logged_in_client()
    project = create_project(client)
    scene = create_scene_category(client, project["id"], online=False)
    validate_resp = client.post(
        "/api/v1/import-jobs/standard_rule/validate",
        params={"project_id": project["id"]},
        json={
            "rows": [
                {
                    "project_id": project["id"],
                    "level_1_name": scene["level_1_name"],
                    "level_2_name": scene["level_2_name"],
                    "level_3_name": scene["level_3_name"],
                    "rule_name": f"草稿场景导入规则-{uuid4().hex[:6]}",
                    "rule_type": "确定性",
                    "item_order": 1,
                    "source_field_name": "print_content",
                    "operator": "包含",
                    "compare_value": "物流",
                    "weight": 100,
                    "logic_relation": "",
                    "reference_text": "",
                }
            ]
        },
    )

    assert validate_resp.status_code == 200
    body = validate_resp.json()["data"]
    assert body["summary"] == {"total": 1, "valid": 0}
    assert body["errors"][0]["field"] == "所属规则三级分类"
    assert body["errors"][0]["message"] == "场景分类路径不存在或未上线"


def test_rule_import_reuses_project_field_metadata_during_commit(monkeypatch) -> None:
    client = logged_in_client()
    project = create_project(client)
    scene = create_scene_category(client, project["id"])
    original_list_fields = ProjectService.list_project_source_fields
    field_lookup_project_ids: list[int] = []

    def counted_list_fields(self: ProjectService, project_id: int):
        field_lookup_project_ids.append(project_id)
        return original_list_fields(self, project_id)

    monkeypatch.setattr(ProjectService, "list_project_source_fields", counted_list_fields)
    rule_prefix = f"字段缓存导入规则-{uuid4().hex[:6]}"
    rows = [
        {
            "project_id": project["id"],
            "level_1_name": scene["level_1_name"],
            "level_2_name": scene["level_2_name"],
            "level_3_name": scene["level_3_name"],
            "rule_name": f"{rule_prefix}-{index}",
            "rule_type": "确定性",
            "item_order": 1,
            "source_field_name": "print_content",
            "operator": "包含",
            "compare_value": f"物流-{index}",
            "weight": 100,
            "logic_relation": "",
            "reference_text": "字段缓存自测",
        }
        for index in range(1, 5)
    ]

    validate_resp = client.post(
        "/api/v1/import-jobs/standard_rule/validate",
        params={"project_id": project["id"]},
        json={"rows": rows},
    )
    assert validate_resp.status_code == 200
    validate_body = validate_resp.json()
    assert validate_body["code"] == "OK"
    assert validate_body["data"]["summary"] == {"total": 4, "valid": 4}

    commit_detail = wait_import_job(client, validate_body["data"]["import_batch_id"])
    assert commit_detail["status"] == "succeeded"
    assert commit_detail["result_summary"]["created_rules"] == 4
    assert commit_detail["result_summary"]["created_items"] == 4
    assert set(field_lookup_project_ids) == {project["id"]}
    assert len(field_lookup_project_ids) <= 2


def test_rule_import_errors_are_sorted_and_report_all_errors_per_row() -> None:
    client = logged_in_client()
    project = create_project(client)
    scene = create_scene_category(client, project["id"])
    resp = client.post(
        "/api/v1/import-jobs/standard_rule/validate",
        params={"project_id": project["id"]},
        json={
            "rows": [
                {
                    "project_id": project["id"],
                    "level_1_name": scene["level_1_name"],
                    "level_2_name": scene["level_2_name"],
                    "level_3_name": scene["level_3_name"],
                    "rule_name": "错误排序规则",
                    "rule_type": "确定性",
                    "item_order": 1,
                    "source_field_name": "print_content",
                    "operator": "包含",
                    "compare_value": "物流",
                    "weight": 30,
                    "logic_relation": "且",
                    "reference_text": "",
                    "source_row_number": 12,
                },
                {
                    "project_id": project["id"],
                    "level_1_name": scene["level_1_name"],
                    "level_2_name": scene["level_2_name"],
                    "level_3_name": scene["level_3_name"],
                    "rule_name": "错误排序规则",
                    "rule_type": "确定性",
                    "item_order": 2,
                    "source_field_name": "missing_field",
                    "operator": "包含",
                    "compare_value": "物流",
                    "weight": 30,
                    "logic_relation": "并且",
                    "reference_text": "",
                    "source_row_number": 10,
                },
                {
                    "project_id": project["id"],
                    "level_1_name": scene["level_1_name"],
                    "level_2_name": scene["level_2_name"],
                    "level_3_name": scene["level_3_name"],
                    "rule_name": "错误排序规则",
                    "rule_type": "确定性",
                    "item_order": 2,
                    "source_field_name": "print_content",
                    "operator": "包含",
                    "compare_value": "物流",
                    "weight": 30,
                    "logic_relation": "",
                    "reference_text": "",
                    "source_row_number": 11,
                },
            ]
        },
    )
    assert resp.status_code == 200
    errors = resp.json()["data"]["errors"]
    row_numbers = [item["row_number"] for item in errors]
    assert row_numbers == sorted(row_numbers)
    assert row_numbers == [10, 10, 10, 11, 11, 12, 12]
    assert errors[0]["field"] == "规则项序号"
    row_10_fields = [item["field"] for item in errors if item["row_number"] == 10]
    assert row_10_fields == ["规则项序号", "规则项字段", "规则项连接关系"]
    assert resp.json()["data"]["summary"] == {"total": 3, "valid": 0}


def test_rule_import_excel_reports_multiple_errors_for_same_row() -> None:
    client = logged_in_client()
    project = create_project(client)

    workbook_bytes = build_import_workbook(
        [
            [
                "Excel多错规则",
                "错误类型",
                "不存在一级",
                "不存在二级",
                "不存在三级",
                1,
                "print_count",
                "包含",
                "物流",
                "",
                "并且",
                "",
            ],
            [
                "Excel多错规则",
                "",
                "",
                "",
                "",
                3,
                "missing_field",
                "包含",
                "物流",
                30,
                "并且",
                "",
            ],
        ]
    )
    resp = client.post(
        "/api/v1/import-jobs/standard_rule/validate",
        params={"project_id": project["id"]},
        files={
            "file": (
                "standard_rules_multi_errors.xlsx",
                workbook_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )

    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == "IMPORT_VALIDATION_ERROR"
    errors = body["data"]["errors"]
    row_2_errors = [item for item in errors if item["row_number"] == 2]
    row_3_errors = [item for item in errors if item["row_number"] == 3]
    assert [item["field"] for item in row_2_errors] == [
        "所属规则类型",
        "所属规则三级分类",
        "规则项序号",
        "比较值",
        "权重",
        "规则项连接关系",
    ]
    assert [item["field"] for item in row_3_errors] == [
        "规则项序号",
        "规则项字段",
        "规则项连接关系",
    ]
    assert body["data"]["summary"] == {"total": 2, "valid": 0}


def test_rule_permissions_and_scene_reference_guard() -> None:
    admin = logged_in_client("admin")
    project = create_project(admin)
    scene = create_scene_category(admin, project["id"])
    rule = admin.post(
        "/api/v1/rules",
        json=make_rule_payload(
            project["id"], scene["level_3_id"], f"引用保护规则-{uuid4().hex[:6]}"
        ),
    ).json()["data"]

    general = logged_in_client("general")
    missing_project_resp = general.get("/api/v1/rules")
    assert missing_project_resp.status_code == 400
    assert missing_project_resp.json()["message"] == "标准规则列表必须指定项目"
    assert general.get("/api/v1/rules", params={"project_id": project["id"]}).status_code == 200
    create_resp = general.post(
        "/api/v1/rules",
        json=make_rule_payload(
            project["id"], scene["level_3_id"], f"通用角色越权-{uuid4().hex[:6]}"
        ),
    )
    assert create_resp.status_code == 403

    operator = logged_in_client("operator")
    delete_resp = operator.post(f"/api/v1/rules/{rule['id']}/delete")
    assert delete_resp.status_code == 403

    scene_delete_resp = admin.post(f"/api/v1/scene-categories/level-3/{scene['level_3_id']}/delete")
    assert scene_delete_resp.status_code == 400
    assert scene_delete_resp.json()["code"] == "INVALID_STATE"
