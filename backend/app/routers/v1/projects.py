from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.permission_guard import require_api_permission
from app.core.responses import api_response
from app.db import get_db
from app.domains.enums import ProjectStatus
from app.schemas.projects import ProjectCreate, ProjectUpdate
from app.services.projects import ProjectService

router = APIRouter(prefix="/projects", tags=["projects"])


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


@router.post("", dependencies=[Depends(require_api_permission("api.project.create"))])
def create_project(payload: ProjectCreate, db: Session = Depends(get_db)) -> dict:
    data = ProjectService(db).create_project(payload)
    return api_response(data.model_dump())


@router.patch("/{project_id}", dependencies=[Depends(require_api_permission("api.project.update"))])
def update_project(project_id: int, payload: ProjectUpdate, db: Session = Depends(get_db)) -> dict:
    data = ProjectService(db).update_project(project_id, payload)
    return api_response(data.model_dump())


@router.post("/{project_id}/enable", dependencies=[Depends(require_api_permission("api.project.enable"))])
def enable_project(project_id: int, db: Session = Depends(get_db)) -> dict:
    return api_response(ProjectService(db).set_project_status(project_id, ProjectStatus.ENABLED))


@router.post(
    "/{project_id}/disable",
    dependencies=[Depends(require_api_permission("api.project.disable"))],
)
def disable_project(project_id: int, db: Session = Depends(get_db)) -> dict:
    return api_response(ProjectService(db).set_project_status(project_id, ProjectStatus.DISABLED))


@router.post("/{project_id}/delete", dependencies=[Depends(require_api_permission("api.project.delete"))])
def delete_project(project_id: int, db: Session = Depends(get_db)) -> dict:
    return api_response(ProjectService(db).delete_project(project_id))


@router.get(
    "/{project_id}/data-source/fields",
    dependencies=[Depends(require_api_permission("api.project.source_fields"))],
)
def project_data_source_fields(project_id: int, db: Session = Depends(get_db)) -> dict:
    items = [item.model_dump() for item in ProjectService(db).list_project_source_fields(project_id)]
    return api_response(items)
