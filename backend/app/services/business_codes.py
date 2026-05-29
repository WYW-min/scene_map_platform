from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.domains.business_codes import (
    PROJECT_CODE_SPEC,
    SCENE_PRIMARY_CODE_SPEC,
    SCENE_SECONDARY_CODE_SPEC,
    SCENE_TERTIARY_CODE_SPEC,
    STANDARD_RULE_CODE_SPEC,
    ANNOTATION_BATCH_CODE_SPEC,
    ANNOTATION_TASK_CODE_SPEC,
    BusinessCodeSpec,
    business_date_value,
    format_business_code,
)
from app.models.system import BusinessCodeSequence


class BusinessCodeService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def next_project_code(self, business_date: date | datetime | None = None) -> str:
        return self.next_code(PROJECT_CODE_SPEC, business_date=business_date)

    def next_scene_primary_code(
        self,
        project_code: str,
        business_date: date | datetime | None = None,
    ) -> str:
        return self.next_code(
            SCENE_PRIMARY_CODE_SPEC,
            parent_code=project_code,
            business_date=business_date,
        )

    def next_scene_secondary_code(
        self,
        project_code: str,
        business_date: date | datetime | None = None,
    ) -> str:
        return self.next_code(
            SCENE_SECONDARY_CODE_SPEC,
            parent_code=project_code,
            business_date=business_date,
        )

    def next_scene_tertiary_code(
        self,
        project_code: str,
        business_date: date | datetime | None = None,
    ) -> str:
        return self.next_code(
            SCENE_TERTIARY_CODE_SPEC,
            parent_code=project_code,
            business_date=business_date,
        )

    def next_standard_rule_code(
        self,
        project_code: str,
        business_date: date | datetime | None = None,
    ) -> str:
        return self.next_code(
            STANDARD_RULE_CODE_SPEC,
            parent_code=project_code,
            business_date=business_date,
        )

    def next_annotation_batch_code(
        self,
        project_code: str,
        business_date: date | datetime | None = None,
    ) -> str:
        return self.next_code(
            ANNOTATION_BATCH_CODE_SPEC,
            parent_code=project_code,
            business_date=business_date,
        )

    def next_annotation_task_code(
        self,
        batch_code: str,
        business_date: date | datetime | None = None,
    ) -> str:
        return self.next_code(
            ANNOTATION_TASK_CODE_SPEC,
            parent_code=batch_code,
            business_date=business_date,
        )

    def next_code(
        self,
        spec: BusinessCodeSpec,
        *,
        parent_code: str = "",
        business_date: date | datetime | None = None,
    ) -> str:
        scope_date = business_date_value(business_date)
        clean_parent = parent_code.strip()
        sequence_value = self._next_sequence_value(
            scope_type=spec.scope.value,
            scope_date=scope_date,
            parent_code=clean_parent,
        )
        return format_business_code(
            spec=spec,
            parent_code=clean_parent,
            business_date=scope_date,
            sequence_value=sequence_value,
        )

    def _next_sequence_value(
        self,
        *,
        scope_type: str,
        scope_date: str,
        parent_code: str,
    ) -> int:
        if self._dialect_name() == "mysql":
            result = self.db.execute(
                text(
                    """
                    INSERT INTO scm_sys_business_code_sequence (
                        scope_type,
                        scope_date,
                        parent_code,
                        current_value,
                        created_at,
                        updated_at
                    )
                    VALUES (
                        :scope_type,
                        :scope_date,
                        :parent_code,
                        LAST_INSERT_ID(1),
                        NOW(),
                        NOW()
                    )
                    ON DUPLICATE KEY UPDATE
                        current_value = LAST_INSERT_ID(current_value + 1),
                        updated_at = NOW()
                    """
                ),
                {
                    "scope_type": scope_type,
                    "scope_date": scope_date,
                    "parent_code": parent_code,
                },
            )
            if result.rowcount == 1:
                return 1
            return int(self.db.scalar(text("SELECT LAST_INSERT_ID()")) or 1)

        row = self.db.scalar(
            select(BusinessCodeSequence)
            .where(
                BusinessCodeSequence.scope_type == scope_type,
                BusinessCodeSequence.scope_date == scope_date,
                BusinessCodeSequence.parent_code == parent_code,
            )
            .with_for_update()
        )
        if row is None:
            row = BusinessCodeSequence(
                scope_type=scope_type,
                scope_date=scope_date,
                parent_code=parent_code,
                current_value=1,
            )
            self.db.add(row)
        else:
            row.current_value += 1
        self.db.flush()
        return row.current_value

    def ensure_sequence_at_least(
        self,
        *,
        scope_type: str,
        scope_date: str,
        parent_code: str,
        minimum_value: int,
    ) -> None:
        if minimum_value < 1:
            return
        clean_parent = parent_code.strip()
        if self._dialect_name() == "mysql":
            self.db.execute(
                text(
                    """
                    INSERT INTO scm_sys_business_code_sequence (
                        scope_type,
                        scope_date,
                        parent_code,
                        current_value,
                        created_at,
                        updated_at
                    )
                    VALUES (
                        :scope_type,
                        :scope_date,
                        :parent_code,
                        :minimum_value,
                        NOW(),
                        NOW()
                    )
                    ON DUPLICATE KEY UPDATE
                        current_value = GREATEST(current_value, VALUES(current_value)),
                        updated_at = NOW()
                    """
                ),
                {
                    "scope_type": scope_type,
                    "scope_date": scope_date,
                    "parent_code": clean_parent,
                    "minimum_value": minimum_value,
                },
            )
            return

        row = self.db.scalar(
            select(BusinessCodeSequence)
            .where(
                BusinessCodeSequence.scope_type == scope_type,
                BusinessCodeSequence.scope_date == scope_date,
                BusinessCodeSequence.parent_code == clean_parent,
            )
            .with_for_update()
        )
        if row is None:
            self.db.add(
                BusinessCodeSequence(
                    scope_type=scope_type,
                    scope_date=scope_date,
                    parent_code=clean_parent,
                    current_value=minimum_value,
                )
            )
        elif row.current_value < minimum_value:
            row.current_value = minimum_value
        self.db.flush()

    def _dialect_name(self) -> str:
        bind = self.db.get_bind()
        return bind.dialect.name if bind is not None else ""
