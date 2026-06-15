from __future__ import annotations

from pathlib import Path

from manager.common.registry import ClassScanRegistry, RegistryKeyNotFoundError
from manager.common.constants import RUN_MODES
from manager.run.plans import impl
from manager.run.plans.base import RunPlan, RunPlanner, RunPlanRequest


class RunPlannerRegistry(ClassScanRegistry[RunPlanner]):
    @classmethod
    def build(cls) -> "RunPlannerRegistry":
        registry = cls(
            impl_package=impl,
            base_type=RunPlanner,
        )
        registry.discover()
        registry.validate_not_empty()
        return registry

    def get_key(self, impl: RunPlanner) -> str:
        return impl.kind.value

    def validate_impl(self, impl: RunPlanner) -> None:
        if not impl.kind.value.strip():
            raise RuntimeError(f"{impl.__class__.__name__}.kind must not be empty")

    def validate_not_empty(self) -> None:
        if not self.keys():
            raise RuntimeError("No run planners were discovered")


RUN_PLANNER_REGISTRY = RunPlannerRegistry.build()


def build_run_plan(
    *,
    kind: str,
    cfg: dict,
    root: Path,
    runtime_dir: Path,
    log_dir: Path,
    run_id: str,
    generate: bool,
    config_path: Path,
) -> RunPlan:
    try:
        planner = RUN_PLANNER_REGISTRY.resolve(kind)
    except RegistryKeyNotFoundError as exc:
        raise SystemExit(f"Unknown run mode: {kind}. Available: {', '.join(RUN_MODES)}") from exc
    return planner.build(
        RunPlanRequest(
            cfg=cfg,
            root=root,
            runtime_dir=runtime_dir,
            log_dir=log_dir,
            run_id=run_id,
            generate=generate,
            config_path=config_path,
        )
    )
