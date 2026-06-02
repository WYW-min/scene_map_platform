from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.domains.enums import AuditOperationResult
from app.models.logs import AuditOperationLog
from app.models.projects import Project as ProjectModel
from app.models.time import utc_now


@dataclass(frozen=True)
class AuditRequestContext:
    request_id: str = ""
    client_ip: str = ""
    user_agent: str = ""


class AuditLogService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def record_operation(
        self,
        *,
        module_code: str,
        module_name: str,
        operation_code: str,
        operation_name: str,
        operation_type: str,
        target_type: str,
        target_id: str = "",
        target_code: str = "",
        target_name: str = "",
        project_id: int | None = None,
        project_code: str = "",
        project_name: str = "",
        actor_id: str,
        actor_name: str,
        actor_role_codes: tuple[str, ...] = (),
        request_context: AuditRequestContext | None = None,
        result: str = AuditOperationResult.SUCCESS.value,
        error_code: str = "",
        error_message: str = "",
    ) -> None:
        context = request_context or AuditRequestContext()
        self.db.add(
            AuditOperationLog(
                request_id=context.request_id[:64],
                module_code=module_code,
                module_name=module_name,
                operation_code=operation_code,
                operation_name=operation_name,
                operation_type=operation_type,
                target_type=target_type,
                target_id=target_id[:64],
                target_code=target_code[:128],
                target_name=target_name[:255],
                project_id=project_id,
                project_code=project_code[:64],
                project_name=project_name[:120],
                actor_id=actor_id,
                actor_uid=actor_id,
                actor_name=actor_name,
                actor_role_codes=",".join(actor_role_codes),
                result=result[:32],
                error_code=error_code[:64],
                error_message=error_message[:2000],
                client_ip=context.client_ip[:64],
                user_agent=context.user_agent[:500],
                created_at=utc_now(),
            )
        )

    def record_project_operation(
        self,
        project: ProjectModel,
        *,
        operation_code: str,
        operation_name: str,
        operation_type: str,
        actor_id: str,
        actor_name: str,
        actor_role_codes: tuple[str, ...] = (),
        request_context: AuditRequestContext | None = None,
        result: str = AuditOperationResult.SUCCESS.value,
        error_code: str = "",
        error_message: str = "",
    ) -> None:
        self.record_operation(
            module_code="information.project",
            module_name="信息配置-项目信息",
            operation_code=operation_code,
            operation_name=operation_name,
            operation_type=operation_type,
            target_type="project",
            target_id=str(project.id or ""),
            target_code=project.project_code,
            target_name=project.project_name,
            project_id=project.id,
            project_code=project.project_code,
            project_name=project.project_name,
            actor_id=actor_id,
            actor_name=actor_name,
            actor_role_codes=actor_role_codes,
            request_context=request_context,
            result=result,
            error_code=error_code,
            error_message=error_message,
        )
