from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.exceptions import SceneMapError
from app.core.permission_guard import require_api_permission
from app.core.responses import api_response
from app.core.session_store import SessionSnapshot
from app.db import get_db
from app.domains.enums import ProjectStatus
from app.schemas.projects import ProjectCreate, ProjectUpdate
from app.services.audit_logs import AuditRequestContext
from app.services.auth_users import AuthUserService
from app.services.projects import ProjectActor, ProjectService

router = APIRouter(prefix="/projects", tags=["projects"])


def actor_from_session(snapshot: SessionSnapshot) -> ProjectActor:
    user = snapshot.user
    user_id = str(
        user.get("uid")
        or user.get("user_uid")
        or user.get("user_id")
        or user.get("id")
        or ""
    ).strip()
    display_name = str(
        user.get("display_name")
        or user.get("real_name")
        or user.get("name")
        or user_id
    ).strip()
    if not user_id or not display_name:
        raise SceneMapError("AUTH_USER_MISSING", "当前登录用户信息不完整", status_code=401)
    role_codes = tuple(
        str(item.get("code") or item.get("uid") or item.get("name") or "").strip()
        for item in snapshot.roles
        if str(item.get("code") or item.get("uid") or item.get("name") or "").strip()
    )
    return ProjectActor(user_id=user_id, display_name=display_name[:80], role_codes=role_codes)


def audit_context_from_request(request: Request) -> AuditRequestContext:
    forwarded_for = request.headers.get("x-forwarded-for", "").split(",", 1)[0].strip()
    client_ip = forwarded_for
    if not client_ip and request.client is not None:
        client_ip = request.client.host
    return AuditRequestContext(
        request_id=(
            request.headers.get("x-request-id")
            or request.headers.get("x-correlation-id")
            or ""
        ),
        client_ip=client_ip,
        user_agent=request.headers.get("user-agent", ""),
    )


@router.get("", dependencies=[Depends(require_api_permission("api.project.list"))])
def project_list(
    project_name: str | None = None,
    owner_name: str | None = None,
    created_by: str | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
) -> dict:
    data = ProjectService(db).list_projects(
        project_name=project_name,
        owner_name=owner_name,
        created_by=created_by,
        status=status,
        page=page,
        page_size=page_size,
    )
    return api_response(data.model_dump())


@router.get("/options", dependencies=[Depends(require_api_permission("api.project.options"))])
def project_options(db: Session = Depends(get_db)) -> dict:
    projects = [item.model_dump() for item in ProjectService(db).list_project_options()]
    return api_response(projects)


@router.get("/owners")
def project_owner_options(
    snapshot: SessionSnapshot = Depends(require_api_permission("api.project.options")),
    db: Session = Depends(get_db),
) -> dict:
    users = [item.model_dump() for item in AuthUserService(db).list_application_users(snapshot)]
    return api_response(users)


@router.get("/data-sources", dependencies=[Depends(require_api_permission("api.project.data_sources"))])
def data_source_options(db: Session = Depends(get_db)) -> dict:
    items = [item.model_dump() for item in ProjectService(db).list_data_sources()]
    return api_response(items)


@router.get(
    "/data-source-fields",
    dependencies=[Depends(require_api_permission("api.project.data_source_fields"))],
)
def data_source_fields(source_identifier: str, db: Session = Depends(get_db)) -> dict:
    items = [item.model_dump() for item in ProjectService(db).list_source_fields(source_identifier)]
    return api_response(items)


@router.get("/{project_id}", dependencies=[Depends(require_api_permission("api.project.detail"))])
def project_detail(project_id: int, db: Session = Depends(get_db)) -> dict:
    data = ProjectService(db).get_project_detail(project_id)
    return api_response(data.model_dump())


@router.post("")
def create_project(
    payload: ProjectCreate,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.project.create")),
    db: Session = Depends(get_db),
) -> dict:
    owners = AuthUserService(db).list_application_users(snapshot)
    data = ProjectService(db).create_project(
        payload,
        actor=actor_from_session(snapshot),
        owner_candidates=owners,
        request_context=audit_context_from_request(request),
    )
    return api_response(data.model_dump())


@router.patch("/{project_id}")
def update_project(
    project_id: int,
    payload: ProjectUpdate,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.project.update")),
    db: Session = Depends(get_db),
) -> dict:
    owners = AuthUserService(db).list_application_users(snapshot)
    data = ProjectService(db).update_project(
        project_id,
        payload,
        actor=actor_from_session(snapshot),
        owner_candidates=owners,
        request_context=audit_context_from_request(request),
    )
    return api_response(data.model_dump())


@router.post("/{project_id}/enable")
def enable_project(
    project_id: int,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.project.enable")),
    db: Session = Depends(get_db),
) -> dict:
    return api_response(
        ProjectService(db).set_project_status(
            project_id,
            ProjectStatus.ENABLED,
            actor=actor_from_session(snapshot),
            request_context=audit_context_from_request(request),
        )
    )


@router.post("/{project_id}/disable")
def disable_project(
    project_id: int,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.project.disable")),
    db: Session = Depends(get_db),
) -> dict:
    return api_response(
        ProjectService(db).set_project_status(
            project_id,
            ProjectStatus.DISABLED,
            actor=actor_from_session(snapshot),
            request_context=audit_context_from_request(request),
        )
    )


@router.post("/{project_id}/delete")
def delete_project(
    project_id: int,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.project.delete")),
    db: Session = Depends(get_db),
) -> dict:
    return api_response(
        ProjectService(db).delete_project(
            project_id,
            actor=actor_from_session(snapshot),
            request_context=audit_context_from_request(request),
        )
    )


@router.get(
    "/{project_id}/data-source/fields",
    dependencies=[Depends(require_api_permission("api.project.source_fields"))],
)
def project_data_source_fields(project_id: int, db: Session = Depends(get_db)) -> dict:
    items = [item.model_dump() for item in ProjectService(db).list_project_source_fields(project_id)]
    return api_response(items)
