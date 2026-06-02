from __future__ import annotations

from app.models.projects import Project as ProjectModel
from app.services.platform.audit_failures import AuditTarget


def project_audit_target(
    *,
    project: ProjectModel | None = None,
    fallback_id: str = "",
    fallback_name: str = "",
) -> AuditTarget:
    if project is None:
        clean_name = fallback_name.strip()
        return AuditTarget(
            target_id=fallback_id,
            target_name=clean_name,
            project_id=int(fallback_id) if fallback_id.isdigit() else None,
            project_name=clean_name,
        )
    project_id = project.id
    project_code = project.project_code or ""
    project_name = project.project_name or fallback_name.strip()
    return AuditTarget(
        target_id=str(project_id or fallback_id),
        target_code=project_code,
        target_name=project_name,
        project_id=project_id,
        project_code=project_code,
        project_name=project_name,
    )
