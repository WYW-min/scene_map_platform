from __future__ import annotations

from app.domains.projects import clean_field_display_name, make_result_code
from app.models.projects import (
    AnnotationItem as AnnotationItemModel,
    AnnotationResultOption as AnnotationResultOptionModel,
    DataSource as DataSourceModel,
    Project as ProjectModel,
    ProjectDisplayField as ProjectDisplayFieldModel,
)
from app.repositories.projects import ProjectRepository
from app.schemas.auth_users import ApplicationUserOption
from app.schemas.projects import ProjectDataDisplayConfigPayload, ProjectUpdate
from app.services.project.display_config import ProjectDataDisplayConfigService


class ProjectUpdateSnapshotService:
    def __init__(
        self,
        repo: ProjectRepository,
        data_display_configs: ProjectDataDisplayConfigService,
    ) -> None:
        self.repo = repo
        self.data_display_configs = data_display_configs

    def is_update_noop(
        self,
        project: ProjectModel,
        data_source: DataSourceModel,
        payload: ProjectUpdate,
        owner: ApplicationUserOption,
    ) -> bool:
        return self.existing_snapshot(project, data_source) == self.payload_snapshot(
            project,
            payload,
            owner,
        )

    def payload_snapshot(
        self,
        project: ProjectModel,
        payload: ProjectUpdate,
        owner: ApplicationUserOption,
    ) -> dict:
        display_fields = [
            ProjectDisplayFieldModel(
                project_id=project.id,
                data_source_id=0,
                source_field_name=item.source_field_name.strip(),
                field_type=item.field_type.strip(),
                display_alias=clean_field_display_name(item.display_alias, item.source_field_name),
                sort_order=index,
                is_deleted=False,
            )
            for index, item in enumerate(payload.display_fields, start=1)
        ]
        annotation_items = [
            AnnotationItemModel(
                project_id=project.id,
                data_source_id=0,
                source_field_name=item.source_field_name.strip(),
                field_type=item.field_type.strip(),
                item_alias=clean_field_display_name(item.item_alias, item.source_field_name),
                sort_order=index,
                is_deleted=False,
            )
            for index, item in enumerate(payload.annotation_items, start=1)
        ]
        result_options = [
            AnnotationResultOptionModel(
                project_id=project.id,
                result_name=item.result_name.strip(),
                result_code=(item.result_code or make_result_code()).strip(),
                sort_order=index,
                is_deleted=False,
            )
            for index, item in enumerate(payload.result_options, start=1)
        ]
        normalized_config = self.data_display_configs.normalize_payload(
            payload.data_display_config,
            display_fields=display_fields,
            result_options=result_options,
        )
        return {
            "project_name": payload.project_name.strip(),
            "owner_id": owner.external_uid,
            "owner_name": owner.display_name,
            "start_date": payload.start_date.isoformat(),
            "end_date": payload.end_date.isoformat(),
            "description": payload.description.strip(),
            "data_source": {
                "connection_code": payload.data_source.connection_code.strip(),
                "source_name": payload.data_source.source_name.strip(),
                "source_identifier": payload.data_source.source_identifier.strip(),
                "description": payload.data_source.description.strip(),
            },
            "display_fields": display_field_snapshot(display_fields),
            "annotation_items": annotation_item_snapshot(annotation_items),
            "result_options": result_option_snapshot(result_options),
            "data_display_config": data_display_payload_snapshot(normalized_config),
        }

    def existing_snapshot(
        self,
        project: ProjectModel,
        data_source: DataSourceModel,
    ) -> dict:
        display_fields = self.repo.list_display_fields(project.id)
        annotation_items = self.repo.list_annotation_items(project.id)
        result_options = self.repo.list_result_options(project.id)
        config = self.data_display_configs.to_schema(
            config=self.repo.get_data_display_config(project.id),
            coverage_conditions=self.repo.list_coverage_conditions(project.id),
            display_fields=display_fields,
            result_options=result_options,
        )
        return {
            "project_name": project.project_name,
            "owner_id": project.owner_id,
            "owner_name": project.owner_name,
            "start_date": project.start_date.isoformat(),
            "end_date": project.end_date.isoformat(),
            "description": project.description,
            "data_source": {
                "connection_code": data_source.connection_code,
                "source_name": data_source.source_name,
                "source_identifier": data_source.source_identifier,
                "description": data_source.description,
            },
            "display_fields": display_field_snapshot(display_fields),
            "annotation_items": annotation_item_snapshot(annotation_items),
            "result_options": result_option_snapshot(result_options),
            "data_display_config": data_display_payload_snapshot(config),
        }


def display_field_snapshot(display_fields: list[ProjectDisplayFieldModel]) -> list[dict]:
    return [
        {
            "source_field_name": item.source_field_name,
            "field_type": item.field_type,
            "display_alias": clean_field_display_name(item.display_alias, item.source_field_name),
            "sort_order": index,
        }
        for index, item in enumerate(display_fields, start=1)
    ]


def annotation_item_snapshot(annotation_items: list[AnnotationItemModel]) -> list[dict]:
    return [
        {
            "source_field_name": item.source_field_name,
            "field_type": item.field_type,
            "item_alias": clean_field_display_name(item.item_alias, item.source_field_name),
            "sort_order": index,
        }
        for index, item in enumerate(annotation_items, start=1)
    ]


def result_option_snapshot(result_options: list[AnnotationResultOptionModel]) -> list[dict]:
    return [
        {
            "result_name": item.result_name,
            "result_code": item.result_code,
            "sort_order": index,
        }
        for index, item in enumerate(result_options, start=1)
    ]


def data_display_payload_snapshot(payload: ProjectDataDisplayConfigPayload) -> dict:
    return {
        "display_modules": list(payload.display_modules),
        "positive_result_codes": list(payload.positive_result_codes),
        "coverage_conditions": [
            {
                "source_field_name": item.source_field_name,
                "field_type": item.field_type,
                "operator": item.operator,
                "filter_value": item.filter_value,
                "filter_value_end": item.filter_value_end,
                "logic_relation": item.logic_relation,
                "sort_order": item.sort_order,
            }
            for item in payload.coverage_conditions
        ],
    }


__all__ = [
    "ProjectUpdateSnapshotService",
    "annotation_item_snapshot",
    "data_display_payload_snapshot",
    "display_field_snapshot",
    "result_option_snapshot",
]
