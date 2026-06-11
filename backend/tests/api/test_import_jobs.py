from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.session_store import session_store
from app.main import app
from app.schemas.import_jobs import ImportJobDetail
from app.services.import_job import ImportJobService


def setup_function() -> None:
    session_store.clear()


def logged_in_client(role_code: str = "operator") -> TestClient:
    client = TestClient(app)
    resp = client.get(
        "/api/auth/login",
        params={"role_code": role_code, "next": "/standard-library"},
        follow_redirects=False,
    )
    assert resp.status_code in {302, 307}
    return client


def make_detail(
    status: str = "validated", *, import_type: str = "standard_rule"
) -> ImportJobDetail:
    labels = {
        "validating": "校验中",
        "validated": "校验通过",
        "validation_rejected": "校验未通过",
        "validation_error": "校验异常",
        "running": "写入中",
        "paused": "已中断",
        "resetting": "取消写入中",
        "succeeded": "写入成功",
        "failed_retryable": "可重试失败",
        "failed": "失败",
        "cancelling": "取消中",
        "cancelled": "已取消",
        "expired": "已过期",
    }
    return ImportJobDetail(
        import_batch_id="IMP-test-api",
        job_code="IMP-test-api",
        import_type=import_type,
        import_type_label="标准规则导入" if import_type == "standard_rule" else "场景分类导入",
        project_id=1,
        source_filename="standard_rules.xlsx",
        status=status,
        status_label=labels[status],
        total_rows=10,
        valid_rows=10,
        processed_rows=0,
        succeeded_rows=0,
        error_count=0,
        warning_count=0,
        progress_percent=0,
        message=labels[status],
        errors=[],
        warnings=[],
        summary={"total": 10, "valid": 10, "processed": 0, "succeeded": 0},
        result_summary={},
    )


@pytest.mark.parametrize(
    ("route_suffix", "service_method", "result_status"),
    [
        ("start", "start", "running"),
        ("resume", "resume", "running"),
        ("pause", "pause", "paused"),
        ("reset", "reset_write", "validated"),
        ("cancel", "cancel", "cancelled"),
    ],
)
def test_import_job_action_routes_delegate_to_service(
    monkeypatch: pytest.MonkeyPatch,
    route_suffix: str,
    service_method: str,
    result_status: str,
) -> None:
    calls: list[tuple[str, str, dict]] = []

    def fake_detail(self: ImportJobService, job_code: str) -> ImportJobDetail:
        return make_detail("validated")

    def fake_action(self: ImportJobService, job_code: str, **kwargs) -> ImportJobDetail:
        calls.append((service_method, job_code, kwargs))
        return make_detail(result_status)

    monkeypatch.setattr(ImportJobService, "detail", fake_detail)
    monkeypatch.setattr(ImportJobService, service_method, fake_action)
    client = logged_in_client()

    resp = client.post(f"/api/v1/import-jobs/IMP-test-api/{route_suffix}")

    assert resp.status_code == 200
    assert resp.json()["code"] == "OK"
    assert resp.json()["data"]["status"] == result_status
    assert calls
    assert calls[0][0] == service_method
    assert calls[0][1] == "IMP-test-api"
    assert "actor" in calls[0][2]


def test_import_job_detail_route_returns_service_detail(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_detail(self: ImportJobService, job_code: str) -> ImportJobDetail:
        assert job_code == "IMP-test-api"
        return make_detail("paused")

    monkeypatch.setattr(ImportJobService, "detail", fake_detail)
    client = logged_in_client()

    resp = client.get("/api/v1/import-jobs/IMP-test-api")

    assert resp.status_code == 200
    assert resp.json()["data"]["status"] == "paused"
    assert resp.json()["data"]["status_label"] == "已中断"


def test_import_job_validate_job_route_delegates_to_service(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, int, str]] = []

    def fake_start_validation_file(
        self: ImportJobService,
        import_type: str,
        *,
        project_id: int,
        content: bytes,
        filename: str,
        **kwargs,
    ) -> ImportJobDetail:
        calls.append((import_type, project_id, filename))
        return make_detail("validating", import_type=import_type)

    monkeypatch.setattr(ImportJobService, "start_validation_file", fake_start_validation_file)
    client = logged_in_client()

    resp = client.post(
        "/api/v1/import-jobs/standard_rule/validate-job",
        params={"project_id": 1},
        files={
            "file": (
                "standard_rules.xlsx",
                b"content",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )

    assert resp.status_code == 200
    assert resp.json()["data"]["status"] == "validating"
    assert calls == [("standard_rule", 1, "standard_rules.xlsx")]


def test_import_job_action_route_requires_import_button(monkeypatch: pytest.MonkeyPatch) -> None:
    action_called = False

    def fake_detail(self: ImportJobService, job_code: str) -> ImportJobDetail:
        return make_detail("validated")

    def fake_start(self: ImportJobService, job_code: str, **kwargs) -> ImportJobDetail:
        nonlocal action_called
        action_called = True
        return make_detail("running")

    monkeypatch.setattr(ImportJobService, "detail", fake_detail)
    monkeypatch.setattr(ImportJobService, "start", fake_start)
    client = logged_in_client("general")

    resp = client.post("/api/v1/import-jobs/IMP-test-api/start")

    assert resp.status_code == 403
    assert resp.json()["code"] == "FORBIDDEN"
    assert action_called is False
