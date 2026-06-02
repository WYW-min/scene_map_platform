from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.session_store import session_store
from app.main import app


def setup_function() -> None:
    session_store.clear()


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
    assert any(item["code"] == "menu.information.scenes" for item in session["menus"])
    assert any(item["code"] == "menu.annotation" for item in session["menus"])
    assert any(item["code"] == "menu.annotation.overview" for item in session["menus"])
    assert any(item["code"] == "menu.annotation.management" for item in session["menus"])
    assert any(item["code"] == "button.information.scene.create" for item in session["buttons"])
    assert any(item["code"] == "button.annotation.overview.view" for item in session["buttons"])
    assert any(item["code"] == "button.annotation.create" for item in session["buttons"])
    assert any(item["code"] == "api.scene.create" for item in session["apis"])
    assert any(item["code"] == "api.annotation.batch.create" for item in session["apis"])


def test_business_api_requires_login() -> None:
    client = TestClient(app)

    resp = client.get("/api/v1/projects")

    assert resp.status_code == 401
    assert resp.json()["code"] == "UNAUTHORIZED"


def test_general_role_is_rejected_by_write_api() -> None:
    client = login_client("general")

    resp = client.post("/api/v1/projects/999999/disable")

    assert resp.status_code == 403
    assert resp.json()["code"] == "FORBIDDEN"

    scene_resp = client.post("/api/v1/scene-categories", json={})
    assert scene_resp.status_code == 403
    assert scene_resp.json()["code"] == "FORBIDDEN"

    annotation_resp = client.post("/api/v1/annotation/batches", json={})
    assert annotation_resp.status_code == 403
    assert annotation_resp.json()["code"] == "FORBIDDEN"


def test_operator_role_can_change_status_but_cannot_delete() -> None:
    client = login_client("operator")

    status_resp = client.post("/api/v1/projects/999999/disable")
    assert status_resp.status_code == 404

    delete_resp = client.post("/api/v1/projects/999999/delete")
    assert delete_resp.status_code == 403
    assert delete_resp.json()["code"] == "FORBIDDEN"

    scene_delete_resp = client.post("/api/v1/scene-categories/level-3/999999/delete")
    assert scene_delete_resp.status_code == 403
    assert scene_delete_resp.json()["code"] == "FORBIDDEN"

    annotation_delete_resp = client.post("/api/v1/annotation/batches/999999/delete")
    assert annotation_delete_resp.status_code == 403
    assert annotation_delete_resp.json()["code"] == "FORBIDDEN"


def test_admin_role_can_delete() -> None:
    client = login_client("admin")

    resp = client.post("/api/v1/projects/999999/delete")

    assert resp.status_code == 404

    scene_resp = client.post("/api/v1/scene-categories/level-3/999999/delete")
    assert scene_resp.status_code == 404

    annotation_resp = client.post("/api/v1/annotation/batches/999999/delete")
    assert annotation_resp.status_code == 404
