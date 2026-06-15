from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))

from manager.common.constants import RuntimeKind  # noqa: E402
from manager.run.runtime.process import ProcessStatus  # noqa: E402
from manager.run.executors import ExecutionAdapter  # noqa: E402
from manager.run.executors.impl import DockerComposeExecutionAdapter, ProcessExecutionAdapter  # noqa: E402
from manager.run.plans import (  # noqa: E402
    RUN_PLANNER_REGISTRY,
    RunBinding,
    RunPlan,
    build_run_plan,
    grouped_plan_specs,
    start_plan,
    stop_plan,
)
from manager.run import log_view as run_log_helpers  # noqa: E402
from manager.run import state as run_state  # noqa: E402
from manager.run import status_view as run_display  # noqa: E402
from manager.run.targets import RunTargetSpec  # noqa: E402


class RecordingExecutionAdapter(ExecutionAdapter):
    kind = RuntimeKind.PROCESS

    def __init__(self) -> None:
        self.started: list[str] = []
        self.stopped: list[str] = []

    def start(self, spec: RunTargetSpec) -> str:
        self.started.append(spec.service)
        return f"started:{spec.service}"

    def stop(self, spec: RunTargetSpec) -> str:
        self.stopped.append(spec.service)
        return f"stopped:{spec.service}"

    def status(self, spec: RunTargetSpec) -> str:
        return f"status:{spec.service}"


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


def _run_plan_cfg() -> dict:
    return {
        "manager": {
            "gateway": {"port": 18080, "container_name": "scene-map-platform-gateway-test"},
            "run": {
                "local": {"backend_port": 18000, "frontend_port": 15173},
                "docker": {
                    "backend_container": "scene-map-platform-backend-test",
                    "frontend_container": "scene-map-platform-frontend-test",
                },
            },
        },
        "runtime": {},
    }


def test_local_run_plan_binds_process_targets_and_gateway_compose(tmp_path: Path) -> None:
    plan = build_run_plan(
        kind="local",
        cfg=_run_plan_cfg(),
        root=ROOT,
        runtime_dir=tmp_path / "runtime",
        log_dir=tmp_path / "logs",
        run_id="run-1",
        generate=False,
        config_path=ROOT / "config" / "dev.toml",
    )

    assert [binding.target.service for binding in plan.bindings] == [
        "backend",
        "frontend",
        "nginx",
    ]
    assert isinstance(plan.bindings[0].executor, ProcessExecutionAdapter)
    assert isinstance(plan.bindings[1].executor, ProcessExecutionAdapter)
    assert isinstance(plan.bindings[2].executor, DockerComposeExecutionAdapter)


def test_docker_run_plan_binds_all_targets_to_compose(tmp_path: Path) -> None:
    plan = build_run_plan(
        kind="docker",
        cfg=_run_plan_cfg(),
        root=ROOT,
        runtime_dir=tmp_path / "runtime",
        log_dir=tmp_path / "logs",
        run_id="run-1",
        generate=False,
        config_path=ROOT / "config" / "dev.toml",
    )

    assert [binding.target.service for binding in plan.bindings] == [
        "backend",
        "frontend",
        "nginx",
    ]
    assert all(isinstance(binding.executor, DockerComposeExecutionAdapter) for binding in plan.bindings)


def test_execution_adapter_default_many_starts_in_order_and_stops_in_reverse() -> None:
    executor = RecordingExecutionAdapter()
    specs = [
        RunTargetSpec(service="backend", cwd=ROOT, env_target="", log_target=""),
        RunTargetSpec(service="frontend", cwd=ROOT, env_target="", log_target=""),
    ]

    assert [(spec.service, result) for spec, result in executor.start_many(specs)] == [
        ("backend", "started:backend"),
        ("frontend", "started:frontend"),
    ]
    assert executor.started == ["backend", "frontend"]
    assert [(spec.service, result) for spec, result in executor.stop_many(specs)] == [
        ("frontend", "stopped:frontend"),
        ("backend", "stopped:backend"),
    ]
    assert executor.stopped == ["frontend", "backend"]


def test_run_plan_groups_specs_by_shared_executor(tmp_path: Path) -> None:
    plan = build_run_plan(
        kind="local",
        cfg=_run_plan_cfg(),
        root=ROOT,
        runtime_dir=tmp_path / "runtime",
        log_dir=tmp_path / "logs",
        run_id="run-1",
        generate=False,
        config_path=ROOT / "config" / "dev.toml",
    )

    groups = grouped_plan_specs(plan)

    assert [executor.kind for executor, _specs in groups] == [
        RuntimeKind.PROCESS,
        RuntimeKind.DOCKER,
    ]
    assert [[spec.service for spec in specs] for _executor, specs in groups] == [
        ["backend", "frontend"],
        ["nginx"],
    ]


def test_run_planners_are_registered_by_kind() -> None:
    assert RUN_PLANNER_REGISTRY.keys() == ("docker", "local")


def test_start_and_stop_plan_use_executor_many_methods() -> None:
    executor = RecordingExecutionAdapter()
    specs = [
        RunTargetSpec(service="backend", cwd=ROOT, env_target="", log_target=""),
        RunTargetSpec(service="frontend", cwd=ROOT, env_target="", log_target=""),
    ]
    plan = RunPlan(
        kind="test",
        bindings=(
            RunBinding(target=_StaticTarget(specs[0]), executor=executor),
            RunBinding(target=_StaticTarget(specs[1]), executor=executor),
        ),
    )

    assert [(spec.service, result) for spec, result in start_plan(plan)] == [
        ("backend", "started:backend"),
        ("frontend", "started:frontend"),
    ]
    assert [(spec.service, result) for spec, result in stop_plan(plan)] == [
        ("frontend", "stopped:frontend"),
        ("backend", "stopped:backend"),
    ]


class _StaticTarget:
    service: str

    def __init__(self, spec: RunTargetSpec) -> None:
        self._spec = spec
        self.service = spec.service

    def build_spec(self) -> RunTargetSpec:
        return self._spec


def test_local_status_reports_unmanaged_logs_as_unavailable(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(run_state, "hot_reload_port", lambda _cfg, _target: 8000)
    monkeypatch.setattr(
        run_display,
        "process_status",
        lambda target, _runtime_dir, _log_dir, port: _unmanaged_status(target, port),
    )

    run_display.local_status_line({"local": {"hot_reload": {"backend_port": 8000}}}, "backend")

    output = capsys.readouterr().out
    assert "backend: unmanaged-listening" in output
    assert "log=unavailable" in output
    assert "无法接管日志" in output


def test_local_logs_reject_unmanaged_process(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(run_state, "current_run_kind", lambda: "local")
    monkeypatch.setattr(run_state, "load_existing_run_config", lambda: {})
    monkeypatch.setattr(run_state, "cfg_with_generated_local_overrides", lambda cfg: cfg)
    monkeypatch.setattr(run_state, "hot_reload_port", lambda _cfg, _target: 8000)
    monkeypatch.setattr(
        run_log_helpers,
        "process_status",
        lambda target, _runtime_dir, _log_dir, port: _unmanaged_status(target, port),
    )

    with pytest.raises(SystemExit, match="无法接管该进程日志"):
        run_log_helpers.run_logs("backend", lines=20, follow=False)
