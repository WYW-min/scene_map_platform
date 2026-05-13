from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.session_store import session_store
from app.main import app
from app.services.scene_categories import scene_category_service


def setup_function() -> None:
    session_store.clear()
    scene_category_service.reset_local_data()


def login_client(role_code: str) -> TestClient:
    client = TestClient(app)
    resp = client.get(
        "/api/auth/login",
        params={"role_code": role_code, "next": "/information/projects"},
        follow_redirects=False,
    )
    assert resp.status_code in {302, 307}
    return client


def test_login_options_and_session_snapshot() -> None:
    client = login_client("operator")

    options_resp = client.get("/api/auth/login-options")
    assert options_resp.status_code == 200
    assert [item["role_name"] for item in options_resp.json()["data"]["roles"]] == [
        "通用角色",
        "运营人员",
        "管理员",
    ]

    session_resp = client.get("/api/session")
    assert session_resp.status_code == 200
    session = session_resp.json()["data"]["session"]
    assert session["user"]["display_name"] == "运营人员用户"
    assert session["roles"][0]["name"] == "运营人员"
    assert any(item["code"] == "button.information.project.create" for item in session["buttons"])


def test_business_api_requires_login() -> None:
    client = TestClient(app)

    resp = client.get("/api/v1/scene-categories")

    assert resp.status_code == 401
    assert resp.json()["code"] == "UNAUTHORIZED"


def test_general_role_is_rejected_by_write_api() -> None:
    client = login_client("general")

    resp = client.post("/api/v1/scene-categories", json={})

    assert resp.status_code == 403
    assert resp.json()["code"] == "FORBIDDEN"


def test_operator_role_can_write_but_cannot_delete() -> None:
    client = login_client("operator")

    create_resp = client.post(
        "/api/v1/scene-categories",
        json={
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
            "remark": "权限自测新增",
        },
    )
    assert create_resp.status_code == 200

    delete_resp = client.post(
        f"/api/v1/scene-categories/level-3/{create_resp.json()['data']['level_3_id']}/delete"
    )
    assert delete_resp.status_code == 403
    assert delete_resp.json()["code"] == "FORBIDDEN"


def test_admin_role_can_delete() -> None:
    client = login_client("admin")
    item = client.get("/api/v1/scene-categories").json()["data"]["items"][0]

    resp = client.post(f"/api/v1/scene-categories/level-3/{item['level_3_id']}/delete")

    assert resp.status_code == 200
    assert resp.json()["data"]["deleted"] is True
