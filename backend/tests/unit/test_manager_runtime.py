from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))

from manager.processes import ProcessStatus  # noqa: E402
from manager.runtime import service_runtime  # noqa: E402


def _unmanaged_status(target: str, port: int) -> ProcessStatus:
    return ProcessStatus(
        name=target,
        state="unmanaged-listening",
        pid=None,
        port=port,
        port_open=True,
        log_path=ROOT / "logs" / "server" / f"{target}.log",
        run_id=None,
    )


def test_local_status_reports_unmanaged_logs_as_unavailable(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(service_runtime, "_hot_reload_port", lambda _cfg, _target: 8000)
    monkeypatch.setattr(
        service_runtime,
        "process_status",
        lambda target, _runtime_dir, _log_dir, port: _unmanaged_status(target, port),
    )

    service_runtime._local_status_line({"local": {"hot_reload": {"backend_port": 8000}}}, "backend")

    output = capsys.readouterr().out
    assert "backend: unmanaged-listening" in output
    assert "log=unavailable" in output
    assert "无法接管日志" in output


def test_local_logs_reject_unmanaged_process(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service_runtime, "_current_run_kind", lambda: "local")
    monkeypatch.setattr(service_runtime, "_load_existing_run_config", lambda: {})
    monkeypatch.setattr(service_runtime, "_cfg_with_generated_local_overrides", lambda cfg: cfg)
    monkeypatch.setattr(service_runtime, "_hot_reload_port", lambda _cfg, _target: 8000)
    monkeypatch.setattr(
        service_runtime,
        "process_status",
        lambda target, _runtime_dir, _log_dir, port: _unmanaged_status(target, port),
    )

    with pytest.raises(SystemExit, match="无法接管该进程日志"):
        service_runtime.logs("backend", lines=20, follow=False)
