"""normalize child business code separator

Revision ID: 20260522_002
Revises: 20260522_001
Create Date: 2026-05-22 15:10:00
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "20260522_002"
down_revision: str | None = "20260522_001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE scene_map_project_scene_category_primary c
        JOIN scene_map_project p ON c.project_id = p.id
        SET c.category_code = CONCAT(
            p.project_code,
            '.SCN1-',
            SUBSTRING(c.category_code, CHAR_LENGTH(CONCAT(p.project_code, '-SCENE1-')) + 1)
        )
        WHERE c.category_code COLLATE utf8mb4_unicode_ci LIKE CONCAT(p.project_code, '-SCENE1-%')
        """
    )
    op.execute(
        """
        UPDATE scene_map_project_scene_category_secondary c
        JOIN scene_map_project_scene_category_primary primary_category
          ON c.primary_category_id = primary_category.id
        JOIN scene_map_project p ON primary_category.project_id = p.id
        SET c.category_code = CONCAT(
            p.project_code,
            '.SCN2-',
            SUBSTRING(c.category_code, CHAR_LENGTH(CONCAT(p.project_code, '-SCENE2-')) + 1)
        )
        WHERE c.category_code COLLATE utf8mb4_unicode_ci LIKE CONCAT(p.project_code, '-SCENE2-%')
        """
    )
    op.execute(
        """
        UPDATE scene_map_project_scene_category_tertiary c
        JOIN scene_map_project_scene_category_secondary secondary_category
          ON c.secondary_category_id = secondary_category.id
        JOIN scene_map_project_scene_category_primary primary_category
          ON secondary_category.primary_category_id = primary_category.id
        JOIN scene_map_project p ON primary_category.project_id = p.id
        SET c.category_code = CONCAT(
            p.project_code,
            '.SCN3-',
            SUBSTRING(c.category_code, CHAR_LENGTH(CONCAT(p.project_code, '-SCENE3-')) + 1)
        )
        WHERE c.category_code COLLATE utf8mb4_unicode_ci LIKE CONCAT(p.project_code, '-SCENE3-%')
        """
    )
    op.execute(
        """
        UPDATE scene_map_project_standard_rule r
        JOIN scene_map_project p ON r.project_id = p.id
        SET r.rule_code = CONCAT(
            p.project_code,
            '.RULE-',
            SUBSTRING(r.rule_code, CHAR_LENGTH(CONCAT(p.project_code, '-RULE-')) + 1)
        )
        WHERE r.rule_code COLLATE utf8mb4_unicode_ci LIKE CONCAT(p.project_code, '-RULE-%')
        """
    )
    op.execute(
        """
        INSERT IGNORE INTO alembic_migration_log (
            revision,
            down_revision,
            title,
            description,
            applied_at
        )
        VALUES (
            '20260522_002',
            '20260522_001',
            '规范项目子对象业务编号分隔符',
            CONCAT(
                '将项目子对象业务编号从连续连字符格式调整为父子边界使用点号、对象内部使用连字符；',
                '场景分类前缀由 SCENE1/SCENE2/SCENE3 缩短为 SCN1/SCN2/SCN3，标准规则使用 .RULE-。'
            ),
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM alembic_migration_log WHERE revision = '20260522_002'")
    op.execute(
        """
        UPDATE scene_map_project_standard_rule r
        JOIN scene_map_project p ON r.project_id = p.id
        SET r.rule_code = CONCAT(
            p.project_code,
            '-RULE-',
            SUBSTRING(r.rule_code, CHAR_LENGTH(CONCAT(p.project_code, '.RULE-')) + 1)
        )
        WHERE r.rule_code COLLATE utf8mb4_unicode_ci LIKE CONCAT(p.project_code, '.RULE-%')
        """
    )
    op.execute(
        """
        UPDATE scene_map_project_scene_category_tertiary c
        JOIN scene_map_project_scene_category_secondary secondary_category
          ON c.secondary_category_id = secondary_category.id
        JOIN scene_map_project_scene_category_primary primary_category
          ON secondary_category.primary_category_id = primary_category.id
        JOIN scene_map_project p ON primary_category.project_id = p.id
        SET c.category_code = CONCAT(
            p.project_code,
            '-SCENE3-',
            SUBSTRING(c.category_code, CHAR_LENGTH(CONCAT(p.project_code, '.SCN3-')) + 1)
        )
        WHERE c.category_code COLLATE utf8mb4_unicode_ci LIKE CONCAT(p.project_code, '.SCN3-%')
        """
    )
    op.execute(
        """
        UPDATE scene_map_project_scene_category_secondary c
        JOIN scene_map_project_scene_category_primary primary_category
          ON c.primary_category_id = primary_category.id
        JOIN scene_map_project p ON primary_category.project_id = p.id
        SET c.category_code = CONCAT(
            p.project_code,
            '-SCENE2-',
            SUBSTRING(c.category_code, CHAR_LENGTH(CONCAT(p.project_code, '.SCN2-')) + 1)
        )
        WHERE c.category_code COLLATE utf8mb4_unicode_ci LIKE CONCAT(p.project_code, '.SCN2-%')
        """
    )
    op.execute(
        """
        UPDATE scene_map_project_scene_category_primary c
        JOIN scene_map_project p ON c.project_id = p.id
        SET c.category_code = CONCAT(
            p.project_code,
            '-SCENE1-',
            SUBSTRING(c.category_code, CHAR_LENGTH(CONCAT(p.project_code, '.SCN1-')) + 1)
        )
        WHERE c.category_code COLLATE utf8mb4_unicode_ci LIKE CONCAT(p.project_code, '.SCN1-%')
        """
    )
