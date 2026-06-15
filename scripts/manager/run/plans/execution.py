from __future__ import annotations

from manager.run.executors import ExecutionAdapter
from manager.run.plans.base import RunPlan
from manager.run.targets import RunTargetSpec


def grouped_plan_specs(plan: RunPlan) -> list[tuple[ExecutionAdapter, list[RunTargetSpec]]]:
    groups: list[tuple[ExecutionAdapter, list[RunTargetSpec]]] = []
    for binding in plan.bindings:
        spec = binding.target.build_spec()
        for executor, specs in groups:
            if executor is binding.executor:
                specs.append(spec)
                break
        else:
            groups.append((binding.executor, [spec]))
    return groups


def start_plan(plan: RunPlan) -> list[tuple[RunTargetSpec, object]]:
    results: list[tuple[RunTargetSpec, object]] = []
    for executor, specs in grouped_plan_specs(plan):
        results.extend(executor.start_many(specs))
    return results


def stop_plan(plan: RunPlan) -> list[tuple[RunTargetSpec, object]]:
    results: list[tuple[RunTargetSpec, object]] = []
    for executor, specs in reversed(grouped_plan_specs(plan)):
        results.extend(executor.stop_many(specs))
    return results
