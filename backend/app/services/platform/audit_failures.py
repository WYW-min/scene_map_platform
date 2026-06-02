from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Callable, TypeVar

from sqlalchemy.orm import Session

from app.core.exceptions import SceneMapError
from app.core.logging import logger
from app.domains.enums import AuditOperationResult
from app.services.platform.audit_logs import AuditLogService, AuditRequestContext

if TYPE_CHECKING:
    from app.services.project import ProjectActor

T = TypeVar("T")


@dataclass(frozen=True)
class AuditOperation:
    module_code: str
    module_name: str
    operation_code: str
    operation_name: str
    operation_type: str
    target_type: str


@dataclass(frozen=True)
class AuditTarget:
    target_id: str = ""
    target_code: str = ""
    target_name: str = ""
    project_id: int | None = None
    project_code: str = ""
    project_name: str = ""


def record_failure_operation(
    db: Session,
    *,
    operation: AuditOperation,
    target: AuditTarget,
    actor: ProjectActor,
    request_context: AuditRequestContext | None,
    error: SceneMapError,
) -> None:
    logger.bind(
        module_code=operation.module_code,
        operation_code=operation.operation_code,
        operation_type=operation.operation_type,
        target_type=operation.target_type,
        target_id=target.target_id,
        target_code=target.target_code,
        target_name=target.target_name,
        project_id=target.project_id,
        project_code=target.project_code,
        project_name=target.project_name,
        actor_id=actor.user_id,
        actor_name=actor.display_name,
        error_code=error.code,
        error_message=error.message,
        request_id=(request_context.request_id if request_context else ""),
    ).warning("business operation failed")
    db.rollback()
    try:
        AuditLogService(db).record_operation(
            module_code=operation.module_code,
            module_name=operation.module_name,
            operation_code=operation.operation_code,
            operation_name=operation.operation_name,
            operation_type=operation.operation_type,
            target_type=operation.target_type,
            target_id=target.target_id,
            target_code=target.target_code,
            target_name=target.target_name,
            project_id=target.project_id,
            project_code=target.project_code,
            project_name=target.project_name,
            actor_id=actor.user_id,
            actor_name=actor.display_name,
            actor_role_codes=actor.role_codes,
            request_context=request_context,
            result=AuditOperationResult.FAILURE.value,
            error_code=error.code,
            error_message=error.message,
        )
        db.commit()
    except Exception:
        db.rollback()
        logger.bind(
            module_code=operation.module_code,
            operation_code=operation.operation_code,
            error_code=error.code,
            target_id=target.target_id,
            target_name=target.target_name,
        ).exception("failed to record failure audit")


def run_with_failure_audit(
    action: Callable[[], T],
    *,
    db: Session,
    operation: AuditOperation,
    target: AuditTarget,
    actor: ProjectActor,
    request_context: AuditRequestContext | None,
) -> T:
    try:
        return action()
    except SceneMapError as exc:
        record_failure_operation(
            db,
            operation=operation,
            target=target,
            actor=actor,
            request_context=request_context,
            error=exc,
        )
        raise
    except Exception as exc:
        logger.bind(
            module_code=operation.module_code,
            operation_code=operation.operation_code,
            target_id=target.target_id,
            target_name=target.target_name,
            exception_type=type(exc).__name__,
        ).exception("business operation raised unexpected exception")
        record_failure_operation(
            db,
            operation=operation,
            target=target,
            actor=actor,
            request_context=request_context,
            error=SceneMapError("INTERNAL_ERROR", "系统异常，请联系管理员", status_code=500),
        )
        raise
