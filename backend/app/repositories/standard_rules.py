from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, aliased

from app.domains.enums import SceneCategoryStatus
from app.models.logs import AuditOperationLog
from app.models.projects import (
    Project,
    SceneCategoryPrimary,
    SceneCategorySecondary,
    SceneCategoryTertiary,
)
from app.models.rules import StandardRule, StandardRuleItem, StandardRuleVersion


@dataclass(frozen=True)
class RuleCategoryPathRecord:
    project: Project
    primary: SceneCategoryPrimary
    secondary: SceneCategorySecondary
    tertiary: SceneCategoryTertiary


@dataclass(frozen=True)
class RuleFilterValuesRecord:
    rule_names: list[str]
    created_by: list[str]
    statuses: list[str]


@dataclass(frozen=True)
class StandardRuleFlatRecord:
    rule: StandardRule
    project: Project
    primary: SceneCategoryPrimary
    secondary: SceneCategorySecondary
    tertiary: SceneCategoryTertiary
    current_version: StandardRuleVersion | None
    version_count: int


class StandardRuleRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_project(self, project_id: int) -> Project | None:
        return self.db.scalar(
            select(Project).where(Project.id == project_id, Project.is_deleted.is_(False))
        )

    def find_project_by_reference(self, reference: str) -> Project | None:
        clean = reference.strip()
        if not clean:
            return None
        if clean.isdigit():
            project = self.get_project(int(clean))
            if project is not None:
                return project
        return self.db.scalar(
            select(Project)
            .where(
                Project.is_deleted.is_(False),
                (Project.project_code == clean) | (Project.project_name == clean),
            )
            .order_by(Project.id.desc())
        )

    def list_category_paths(
        self,
        project_id: int,
        *,
        official_only: bool = False,
    ) -> list[RuleCategoryPathRecord]:
        conditions = [
            Project.id == project_id,
            Project.is_deleted.is_(False),
            SceneCategoryPrimary.is_deleted.is_(False),
            SceneCategorySecondary.is_deleted.is_(False),
            SceneCategoryTertiary.is_deleted.is_(False),
        ]
        if official_only:
            conditions.append(SceneCategoryTertiary.status == SceneCategoryStatus.OFFICIAL.value)
        stmt = (
            select(Project, SceneCategoryPrimary, SceneCategorySecondary, SceneCategoryTertiary)
            .join(SceneCategoryPrimary, SceneCategoryPrimary.project_id == Project.id)
            .join(
                SceneCategorySecondary,
                SceneCategorySecondary.primary_category_id == SceneCategoryPrimary.id,
            )
            .join(
                SceneCategoryTertiary,
                SceneCategoryTertiary.secondary_category_id == SceneCategorySecondary.id,
            )
            .where(*conditions)
            .order_by(
                SceneCategoryPrimary.sort_order.asc(),
                SceneCategorySecondary.sort_order.asc(),
                SceneCategoryTertiary.sort_order.asc(),
                SceneCategoryTertiary.id.asc(),
            )
        )
        return [RuleCategoryPathRecord(*row) for row in self.db.execute(stmt).all()]

    def list_rule_filter_category_paths(self, project_id: int) -> list[RuleCategoryPathRecord]:
        stmt = (
            select(Project, SceneCategoryPrimary, SceneCategorySecondary, SceneCategoryTertiary)
            .join(StandardRule, StandardRule.project_id == Project.id)
            .join(
                SceneCategoryTertiary, StandardRule.tertiary_category_id == SceneCategoryTertiary.id
            )
            .join(
                SceneCategorySecondary,
                SceneCategoryTertiary.secondary_category_id == SceneCategorySecondary.id,
            )
            .join(
                SceneCategoryPrimary,
                SceneCategorySecondary.primary_category_id == SceneCategoryPrimary.id,
            )
            .where(
                Project.id == project_id,
                Project.is_deleted.is_(False),
                StandardRule.is_deleted.is_(False),
                SceneCategoryPrimary.is_deleted.is_(False),
                SceneCategorySecondary.is_deleted.is_(False),
                SceneCategoryTertiary.is_deleted.is_(False),
            )
            .distinct()
            .order_by(
                SceneCategoryPrimary.sort_order.asc(),
                SceneCategorySecondary.sort_order.asc(),
                SceneCategoryTertiary.sort_order.asc(),
                SceneCategoryTertiary.id.asc(),
            )
        )
        return [RuleCategoryPathRecord(*row) for row in self.db.execute(stmt).all()]

    def list_rule_filter_values(self, project_id: int) -> RuleFilterValuesRecord:
        base_conditions = (
            StandardRule.project_id == project_id,
            StandardRule.is_deleted.is_(False),
        )
        rule_names = [
            value
            for value in self.db.scalars(
                select(StandardRule.rule_name)
                .where(*base_conditions, StandardRule.rule_name != "")
                .group_by(StandardRule.rule_name)
                .order_by(func.max(StandardRule.updated_at).desc(), StandardRule.rule_name.asc())
            ).all()
        ]
        created_by = [
            value
            for value in self.db.scalars(
                select(StandardRule.created_by)
                .where(*base_conditions, StandardRule.created_by != "")
                .group_by(StandardRule.created_by)
                .order_by(StandardRule.created_by.asc())
            ).all()
        ]
        statuses = [
            value
            for value in self.db.scalars(
                select(StandardRule.status)
                .where(*base_conditions, StandardRule.status != "")
                .group_by(StandardRule.status)
                .order_by(StandardRule.status.asc())
            ).all()
        ]
        return RuleFilterValuesRecord(
            rule_names=rule_names,
            created_by=created_by,
            statuses=statuses,
        )

    def get_category_path(self, tertiary_category_id: int) -> RuleCategoryPathRecord | None:
        stmt = (
            select(Project, SceneCategoryPrimary, SceneCategorySecondary, SceneCategoryTertiary)
            .join(SceneCategoryPrimary, SceneCategoryPrimary.project_id == Project.id)
            .join(
                SceneCategorySecondary,
                SceneCategorySecondary.primary_category_id == SceneCategoryPrimary.id,
            )
            .join(
                SceneCategoryTertiary,
                SceneCategoryTertiary.secondary_category_id == SceneCategorySecondary.id,
            )
            .where(
                SceneCategoryTertiary.id == tertiary_category_id,
                Project.is_deleted.is_(False),
                SceneCategoryPrimary.is_deleted.is_(False),
                SceneCategorySecondary.is_deleted.is_(False),
                SceneCategoryTertiary.is_deleted.is_(False),
            )
        )
        row = self.db.execute(stmt).first()
        return RuleCategoryPathRecord(*row) if row else None

    def find_category_path_by_names(
        self,
        *,
        project_id: int,
        level_1_name: str,
        level_2_name: str,
        level_3_name: str,
    ) -> RuleCategoryPathRecord | None:
        normalized = (
            level_1_name.strip().casefold(),
            level_2_name.strip().casefold(),
            level_3_name.strip().casefold(),
        )
        for record in self.list_category_paths(project_id):
            if (
                record.primary.category_name.strip().casefold(),
                record.secondary.category_name.strip().casefold(),
                record.tertiary.category_name.strip().casefold(),
            ) == normalized:
                return record
        return None

    def list_rules(
        self,
        *,
        project_id: int,
        level_1_id: int | None = None,
        level_2_id: int | None = None,
        level_3_id: int | None = None,
        area: str | None = None,
        status: str | None = None,
        created_by: str | None = None,
        keyword: str | None = None,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[StandardRuleFlatRecord], int]:
        stmt = self._flat_select()
        count_stmt = self._flat_count_select()
        conditions = [
            StandardRule.is_deleted.is_(False),
            Project.is_deleted.is_(False),
            SceneCategoryPrimary.is_deleted.is_(False),
            SceneCategorySecondary.is_deleted.is_(False),
            SceneCategoryTertiary.is_deleted.is_(False),
            Project.id == project_id,
        ]
        if level_1_id is not None:
            conditions.append(SceneCategoryPrimary.id == level_1_id)
        if level_2_id is not None:
            conditions.append(SceneCategorySecondary.id == level_2_id)
        if level_3_id is not None:
            conditions.append(SceneCategoryTertiary.id == level_3_id)
        if area:
            conditions.append(SceneCategoryTertiary.area == area)
        if status:
            conditions.append(StandardRule.status == status)
        if created_by:
            conditions.append(StandardRule.created_by.like(f"%{created_by.strip()}%"))
        if keyword:
            clean = keyword.strip()
            conditions.append(
                (StandardRule.rule_name.like(f"%{clean}%"))
                | (StandardRule.reference_text.like(f"%{clean}%"))
            )
        stmt = stmt.where(*conditions)
        count_stmt = count_stmt.where(*conditions)
        stmt = (
            stmt.order_by(StandardRule.created_at.desc(), StandardRule.id.desc())
            .offset(offset)
            .limit(limit)
        )
        rows = [StandardRuleFlatRecord(*row) for row in self.db.execute(stmt).all()]
        return rows, int(self.db.scalar(count_stmt) or 0)

    def get_rule_flat(self, rule_id: int) -> StandardRuleFlatRecord | None:
        stmt = self._flat_select().where(
            StandardRule.id == rule_id,
            StandardRule.is_deleted.is_(False),
            Project.is_deleted.is_(False),
            SceneCategoryPrimary.is_deleted.is_(False),
            SceneCategorySecondary.is_deleted.is_(False),
            SceneCategoryTertiary.is_deleted.is_(False),
        )
        row = self.db.execute(stmt).first()
        return StandardRuleFlatRecord(*row) if row else None

    def get_rule(self, rule_id: int, *, include_deleted: bool = False) -> StandardRule | None:
        stmt = select(StandardRule).where(StandardRule.id == rule_id)
        if not include_deleted:
            stmt = stmt.where(StandardRule.is_deleted.is_(False))
        return self.db.scalar(stmt)

    def find_rule_by_name(self, *, project_id: int, rule_name: str) -> StandardRule | None:
        return self.db.scalar(
            select(StandardRule).where(
                StandardRule.project_id == project_id,
                StandardRule.rule_name == rule_name.strip(),
                StandardRule.is_deleted.is_(False),
            )
        )

    def add_rule(self, rule: StandardRule) -> StandardRule:
        self.db.add(rule)
        self.db.flush()
        return rule

    def add_version(self, version: StandardRuleVersion) -> StandardRuleVersion:
        self.db.add(version)
        self.db.flush()
        return version

    def add_items(self, items: list[StandardRuleItem]) -> None:
        for item in items:
            self.db.add(item)
        self.db.flush()

    def list_items(self, rule_version_id: int) -> list[StandardRuleItem]:
        return list(
            self.db.scalars(
                select(StandardRuleItem)
                .where(StandardRuleItem.rule_version_id == rule_version_id)
                .order_by(StandardRuleItem.sort_order.asc(), StandardRuleItem.id.asc())
            ).all()
        )

    def list_versions(self, rule_id: int) -> list[StandardRuleVersion]:
        return list(
            self.db.scalars(
                select(StandardRuleVersion)
                .where(StandardRuleVersion.rule_id == rule_id)
                .order_by(StandardRuleVersion.version_no.desc(), StandardRuleVersion.id.desc())
            ).all()
        )

    def next_version_no(self, rule_id: int) -> int:
        value = self.db.scalar(
            select(func.max(StandardRuleVersion.version_no)).where(
                StandardRuleVersion.rule_id == rule_id
            )
        )
        return int(value or 0) + 1

    def has_rule_for_tertiary_category(self, tertiary_category_id: int) -> bool:
        count = self.db.scalar(
            select(func.count())
            .select_from(StandardRule)
            .where(
                StandardRule.tertiary_category_id == tertiary_category_id,
                StandardRule.is_deleted.is_(False),
            )
        )
        return bool(count)

    def delete_rule(self, rule: StandardRule) -> None:
        rule.current_version_id = None
        self.db.flush()
        self.db.delete(rule)
        self.db.flush()

    def list_operation_history(self, rule_id: int) -> list[AuditOperationLog]:
        return list(
            self.db.scalars(
                select(AuditOperationLog)
                .where(
                    AuditOperationLog.target_type == "standard_rule",
                    AuditOperationLog.target_id == str(rule_id),
                )
                .order_by(AuditOperationLog.created_at.desc(), AuditOperationLog.id.desc())
            ).all()
        )

    def _flat_select(
        self,
    ) -> Select[
        tuple[
            StandardRule,
            Project,
            SceneCategoryPrimary,
            SceneCategorySecondary,
            SceneCategoryTertiary,
            StandardRuleVersion | None,
            int,
        ]
    ]:
        version_count_table = aliased(StandardRuleVersion)
        version_count = (
            select(func.count(version_count_table.id))
            .where(version_count_table.rule_id == StandardRule.id)
            .correlate(StandardRule)
            .scalar_subquery()
        )
        return (
            select(
                StandardRule,
                Project,
                SceneCategoryPrimary,
                SceneCategorySecondary,
                SceneCategoryTertiary,
                StandardRuleVersion,
                version_count,
            )
            .join(Project, StandardRule.project_id == Project.id)
            .join(
                SceneCategoryTertiary, StandardRule.tertiary_category_id == SceneCategoryTertiary.id
            )
            .join(
                SceneCategorySecondary,
                SceneCategoryTertiary.secondary_category_id == SceneCategorySecondary.id,
            )
            .join(
                SceneCategoryPrimary,
                SceneCategorySecondary.primary_category_id == SceneCategoryPrimary.id,
            )
            .outerjoin(
                StandardRuleVersion, StandardRule.current_version_id == StandardRuleVersion.id
            )
        )

    def _flat_count_select(self) -> Select[tuple[int]]:
        return (
            select(func.count())
            .select_from(StandardRule)
            .join(Project, StandardRule.project_id == Project.id)
            .join(
                SceneCategoryTertiary, StandardRule.tertiary_category_id == SceneCategoryTertiary.id
            )
            .join(
                SceneCategorySecondary,
                SceneCategoryTertiary.secondary_category_id == SceneCategorySecondary.id,
            )
            .join(
                SceneCategoryPrimary,
                SceneCategorySecondary.primary_category_id == SceneCategoryPrimary.id,
            )
        )
