from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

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
    ) -> None:
        context = request_context or AuditRequestContext()
        self.db.add(
            AuditOperationLog(
                request_id=context.request_id[:64],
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
                actor_uid=actor_id,
                actor_name=actor_name,
                actor_role_codes=",".join(actor_role_codes),
                result="success",
                error_code="",
                error_message="",
                client_ip=context.client_ip[:64],
                user_agent=context.user_agent[:500],
                created_at=utc_now(),
            )
        )
