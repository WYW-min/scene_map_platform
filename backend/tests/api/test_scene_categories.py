from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.session_store import SessionSnapshot, session_store
from app.main import app
from app.services.scene_categories import scene_category_service


def setup_function() -> None:
    session_store.clear()
    scene_category_service.reset_local_data()


def logged_in_client(role_code: str = "admin") -> TestClient:
    client = TestClient(app)
    session_id = session_store.create(
        SessionSnapshot(
            authenticated=True,
            user={
                "user_id": f"scene-test-{role_code}",
                "uid": f"scene-test-{role_code}",
                "name": f"scene_test_{role_code}",
                "display_name": "场景信息测试用户",
                "role_code": role_code,
            },
            roles=[{"code": role_code, "name": "管理员"}],
            menus=[
                {"code": "menu.information", "uid": "menu.information"},
                {"code": "menu.information.scenes", "uid": "menu.information.scenes"},
            ],
            buttons=[
                {
                    "code": "button.information.scene.create",
                    "uid": "button.information.scene.create",
                },
                {
                    "code": "button.information.scene.import",
                    "uid": "button.information.scene.import",
                },
                {
                    "code": "button.information.scene.edit",
                    "uid": "button.information.scene.edit",
                },
                {
                    "code": "button.information.scene.delete",
                    "uid": "button.information.scene.delete",
                },
            ],
            apis=[
                {"code": "api.scene.list", "uid": "api.scene.list"},
                {"code": "api.scene.level_1", "uid": "api.scene.level_1"},
                {"code": "api.scene.level_2", "uid": "api.scene.level_2"},
                {"code": "api.scene.create", "uid": "api.scene.create"},
                {"code": "api.scene.update", "uid": "api.scene.update"},
                {"code": "api.scene.delete", "uid": "api.scene.delete"},
                {
                    "code": "api.scene.import_validate",
                    "uid": "api.scene.import_validate",
                },
                {"code": "api.scene.import_commit", "uid": "api.scene.import_commit"},
            ],
            provider="test",
        )
    )
    client.cookies.set(settings.session_cookie_name, session_id)
    return client


def test_scene_category_list_and_candidates() -> None:
    client = logged_in_client()

    resp = client.get("/api/v1/scene-categories", params={"project_id": 1})

    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == "OK"
    assert body["data"]["total"] == 3
    assert body["data"]["items"][0]["level_1_name"] == "交易服务"

    level_1_resp = client.get("/api/v1/scene-categories/level-1", params={"project_id": 1})
    assert level_1_resp.status_code == 200
    level_1_items = level_1_resp.json()["data"]
    assert {item["name"] for item in level_1_items} == {"交易服务", "账号服务"}

    level_2_resp = client.get(
        f"/api/v1/scene-categories/level-1/{level_1_items[0]['id']}/level-2"
    )
    assert level_2_resp.status_code == 200
    assert level_2_resp.json()["data"]


def test_create_scene_category_with_new_path_and_duplicate_guard() -> None:
    client = logged_in_client()
    payload = {
        "project_id": 1,
        "level_1": {
            "mode": "new",
            "name": "营销服务",
            "definition": "优惠活动和权益发放相关场景",
        },
        "level_2": {
            "mode": "new",
            "name": "权益咨询",
            "definition": "会员权益、优惠券和活动资格咨询",
        },
        "level_3_name": "优惠券不可用",
        "level_3_definition": "识别用户反馈优惠券无法使用的问题",
        "keywords": ["优惠券", "不可用"],
        "area": "中国大陆",
        "remark": "自测新增",
    }

    create_resp = client.post("/api/v1/scene-categories", json=payload)

    assert create_resp.status_code == 200
    created = create_resp.json()["data"]
    assert created["level_1_name"] == "营销服务"
    assert created["level_2_name"] == "权益咨询"
    assert created["level_3_name"] == "优惠券不可用"

    duplicate_resp = client.post("/api/v1/scene-categories", json=payload)
    assert duplicate_resp.status_code == 400
    assert duplicate_resp.json()["code"] == "DUPLICATE"


def test_edit_and_delete_level_3() -> None:
    client = logged_in_client()
    first_item = client.get("/api/v1/scene-categories").json()["data"]["items"][0]
    level_3_id = first_item["level_3_id"]

    edit_resp = client.patch(
        f"/api/v1/scene-categories/level-3/{level_3_id}",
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
    assert edited["level_3_name"] == "物流进度主动查询"
    assert edited["keywords"] == ["物流", "进度", "主动查询"]

    delete_resp = client.post(f"/api/v1/scene-categories/level-3/{level_3_id}/delete")
    assert delete_resp.status_code == 200
    assert delete_resp.json()["data"]["deleted"] is True

    list_resp = client.get("/api/v1/scene-categories")
    names = {item["level_3_name"] for item in list_resp.json()["data"]["items"]}
    assert "物流进度主动查询" not in names


def test_import_validation_blocks_existing_level_3_without_writing() -> None:
    client = logged_in_client()

    resp = client.post(
        "/api/v1/scene-categories/import/validate",
        json={
            "rows": [
                {
                    "project_id": 1,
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
    assert body["data"]["summary"]["valid"] == 0

    list_resp = client.get("/api/v1/scene-categories", params={"level_3_name": "重复三级分类"})
    assert list_resp.json()["data"]["total"] == 0


def test_import_validate_and_commit_create_categories() -> None:
    client = logged_in_client()
    rows = [
        {
            "project_id": 1,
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
            "project_id": 2,
            "level_1_name": "风险识别",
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

    validate_resp = client.post("/api/v1/scene-categories/import/validate", json={"rows": rows})
    validate_body = validate_resp.json()

    assert validate_resp.status_code == 200
    assert validate_body["code"] == "OK"
    assert validate_body["data"]["valid"] is True
    assert validate_body["data"]["summary"]["valid"] == 2
    assert validate_body["data"]["warnings"]

    commit_resp = client.post(
        "/api/v1/scene-categories/import/commit",
        json={"import_batch_id": validate_body["data"]["import_batch_id"]},
    )
    assert commit_resp.status_code == 200
    assert commit_resp.json()["data"]["created"] == 2

    list_resp = client.get("/api/v1/scene-categories", params={"level_3_name": "发票"})
    assert list_resp.json()["data"]["total"] == 1
