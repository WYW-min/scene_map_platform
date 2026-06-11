from __future__ import annotations

from starlette.requests import Request

from app import main as app_main
from app.core.config import settings
from app.core.session_store import SessionSnapshot, session_store


class FakeLogEvent:
    def __init__(self, calls: list[tuple[str, str, dict]], extra: dict) -> None:
        self._calls = calls
        self._extra = extra

    def debug(self, message: str) -> None:
        self._calls.append(("debug", message, self._extra))

    def info(self, message: str) -> None:
        self._calls.append(("info", message, self._extra))

    def warning(self, message: str) -> None:
        self._calls.append(("warning", message, self._extra))

    def error(self, message: str) -> None:
        self._calls.append(("error", message, self._extra))


class FakeLogger:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict]] = []

    def bind(self, **extra):
        return FakeLogEvent(self.calls, extra)


def test_import_job_polling_success_access_log_is_debug(monkeypatch) -> None:
    fake_logger = FakeLogger()
    monkeypatch.setattr(app_main, "logger", fake_logger)

    request = build_request("GET", "/api/v1/import-jobs/IMP-test")

    app_main._write_access_log(request, status_code=200, duration_ms=20)

    assert fake_logger.calls[0][0] == "debug"
    assert fake_logger.calls[0][2]["path"] == "/api/v1/import-jobs/IMP-test"


def test_file_content_uses_relaxed_slow_request_threshold(monkeypatch) -> None:
    fake_logger = FakeLogger()
    monkeypatch.setattr(app_main, "logger", fake_logger)

    request = build_request("GET", "/api/v1/files/FILE-test/content")

    app_main._write_access_log(request, status_code=200, duration_ms=1500)

    assert fake_logger.calls[0][0] == "info"
    assert fake_logger.calls[0][2]["slow"] is False


def test_actor_log_extra_uses_request_start_snapshot_after_logout() -> None:
    session_store.clear()
    session_id = session_store.create(
        SessionSnapshot(
            authenticated=True,
            user={"uid": "user-1", "display_name": "测试用户"},
            roles=[{"code": "admin"}],
        )
    )
    request = build_request(
        "POST",
        "/api/auth/logout",
        headers=[(b"cookie", f"{settings.session_cookie_name}={session_id}".encode())],
    )
    request.state.actor_log_extra = app_main._actor_log_extra(request)

    session_store.delete(session_id)

    assert app_main._actor_log_extra(request) == {
        "actor_id": "user-1",
        "actor_name": "测试用户",
        "role_codes": ["admin"],
    }


def build_request(
    method: str,
    path: str,
    *,
    headers: list[tuple[bytes, bytes]] | None = None,
) -> Request:
    return Request(
        {
            "type": "http",
            "method": method,
            "path": path,
            "query_string": b"",
            "headers": headers or [],
            "client": ("127.0.0.1", 12345),
            "server": ("testserver", 80),
            "scheme": "http",
        }
    )
