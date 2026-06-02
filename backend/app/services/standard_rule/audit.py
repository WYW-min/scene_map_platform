from __future__ import annotations

from app.models.projects import Project
from app.models.rules import StandardRule
from app.services.platform.audit_failures import AuditOperation
from app.services.platform.audit_logs import AuditLogService, AuditRequestContext
from app.services.project import ProjectActor


RULE_AUDIT_OPERATION = AuditOperation(
    module_code="standard.rule",
    module_name="标准规则库",
    operation_code="",
    operation_name="",
    operation_type="",
    target_type="standard_rule",
)


def rule_operation(
    *,
    operation_code: str,
    operation_name: str,
    operation_type: str,
) -> AuditOperation:
    return AuditOperation(
        module_code=RULE_AUDIT_OPERATION.module_code,
        module_name=RULE_AUDIT_OPERATION.module_name,
        operation_code=operation_code,
        operation_name=operation_name,
        operation_type=operation_type,
        target_type=RULE_AUDIT_OPERATION.target_type,
    )


def record_rule_audit(
    db,
    rule: StandardRule,
    project: Project,
    *,
    operation: AuditOperation,
    actor: ProjectActor,
    request_context: AuditRequestContext | None,
) -> None:
    AuditLogService(db).record_operation(
        module_code=operation.module_code,
        module_name=operation.module_name,
        operation_code=operation.operation_code,
        operation_name=operation.operation_name,
        operation_type=operation.operation_type,
        target_type=operation.target_type,
        target_id=str(rule.id),
        target_code=rule.rule_code,
        target_name=rule.rule_name,
        project_id=project.id,
        project_code=project.project_code,
        project_name=project.project_name,
        actor_id=actor.user_id,
        actor_name=actor.display_name,
        actor_role_codes=actor.role_codes,
        request_context=request_context,
    )
