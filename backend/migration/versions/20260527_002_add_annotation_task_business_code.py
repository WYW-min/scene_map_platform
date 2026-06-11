"""add annotation task business code

Revision ID: 20260527_002
Revises: 20260527_001
Create Date: 2026-05-27 16:25:00
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

import sqlalchemy as sa
from alembic import context, op

revision: str = "20260527_002"
down_revision: str | None = "20260527_001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TASK_TABLE = "scm_annotation_batch_task"
BATCH_TABLE = "scm_annotation_batch"
SEQUENCE_TABLE = "scm_sys_business_code_sequence"


def upgrade() -> None:
    op.add_column(
        TASK_TABLE,
        sa.Column("task_code", sa.String(length=120), nullable=True, comment="标注任务业务编号"),
    )
    if context.is_offline_mode():
        _backfill_task_codes_offline()
    else:
        _backfill_task_codes()
    op.alter_column(
        TASK_TABLE,
        "task_code",
        existing_type=sa.String(length=120),
        nullable=False,
        comment="标注任务业务编号",
    )
    op.create_unique_constraint("uq_scm_annotation_batch_task_task_code", TASK_TABLE, ["task_code"])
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
            '20260527_002',
            '20260527_001',
            '补充标注任务业务编号',
            '为标注任务补充稳定业务编号 task_code，并按批次维度回填历史任务编号。',
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.drop_constraint("uq_scm_annotation_batch_task_task_code", TASK_TABLE, type_="unique")
    op.drop_column(TASK_TABLE, "task_code")
    op.execute("DELETE FROM alembic_migration_log WHERE revision = '20260527_002'")


def _backfill_task_codes() -> None:
    bind = op.get_bind()
    rows = bind.execute(
        sa.text(
            f"""
            SELECT
                task.id AS task_id,
                task.created_at AS task_created_at,
                batch.batch_code AS batch_code
            FROM {TASK_TABLE} task
            JOIN {BATCH_TABLE} batch ON task.batch_id = batch.id
            ORDER BY task.batch_id ASC, task.id ASC
            """
        )
    ).mappings()
    counters: dict[tuple[str, str], int] = {}
    for row in rows:
        batch_code = str(row["batch_code"])
        scope_date = _scope_date(row["task_created_at"])
        key = (batch_code, scope_date)
        counters[key] = counters.get(key, 0) + 1
        task_code = f"{batch_code}.TASK-{scope_date}-{str(counters[key]).zfill(4)}"
        bind.execute(
            sa.text(f"UPDATE {TASK_TABLE} SET task_code = :task_code WHERE id = :task_id"),
            {"task_code": task_code, "task_id": row["task_id"]},
        )
    for (batch_code, scope_date), current_value in counters.items():
        _upsert_sequence(bind, batch_code, scope_date, current_value)


def _backfill_task_codes_offline() -> None:
    op.execute(
        f"""
        UPDATE {TASK_TABLE} task
        JOIN (
            SELECT
                numbered.task_id,
                CONCAT(numbered.batch_code, '.TASK-', numbered.scope_date, '-', LPAD(numbered.sequence_value, 4, '0')) AS task_code
            FROM (
                SELECT
                    ordered.task_id,
                    ordered.batch_code,
                    ordered.scope_date,
                    @task_sequence_value := IF(
                        @task_sequence_scope = CONCAT(ordered.batch_code, '#', ordered.scope_date),
                        @task_sequence_value + 1,
                        1
                    ) AS sequence_value,
                    @task_sequence_scope := CONCAT(ordered.batch_code, '#', ordered.scope_date) AS sequence_scope
                FROM (
                    SELECT
                        task.id AS task_id,
                        task.batch_id AS batch_id,
                        batch.batch_code AS batch_code,
                        DATE_FORMAT(task.created_at, '%Y%m%d') AS scope_date
                    FROM {TASK_TABLE} task
                    JOIN {BATCH_TABLE} batch ON task.batch_id = batch.id
                    ORDER BY task.batch_id ASC, DATE_FORMAT(task.created_at, '%Y%m%d') ASC, task.id ASC
                ) ordered
                CROSS JOIN (
                    SELECT
                        @task_sequence_scope := '',
                        @task_sequence_value := 0
                ) variables
            ) numbered
        ) codes ON codes.task_id = task.id
        SET task.task_code = codes.task_code
        """
    )
    op.execute(
        f"""
        INSERT INTO {SEQUENCE_TABLE} (
            scope_type,
            scope_date,
            parent_code,
            current_value,
            created_at,
            updated_at
        )
        SELECT
            'annotation_task',
            DATE_FORMAT(task.created_at, '%Y%m%d'),
            batch.batch_code,
            COUNT(*),
            NOW(),
            NOW()
        FROM {TASK_TABLE} task
        JOIN {BATCH_TABLE} batch ON task.batch_id = batch.id
        GROUP BY batch.batch_code, DATE_FORMAT(task.created_at, '%Y%m%d')
        ON DUPLICATE KEY UPDATE
            current_value = GREATEST(current_value, VALUES(current_value)),
            updated_at = NOW()
        """
    )


def _scope_date(value: object) -> str:
    if isinstance(value, datetime):
        return value.strftime("%Y%m%d")
    text = str(value or "").strip()
    digits = "".join(ch for ch in text[:10] if ch.isdigit())
    return digits[:8] if len(digits) >= 8 else datetime.now().strftime("%Y%m%d")


def _upsert_sequence(bind, batch_code: str, scope_date: str, current_value: int) -> None:
    if bind.dialect.name == "mysql":
        bind.execute(
            sa.text(
                f"""
                INSERT INTO {SEQUENCE_TABLE} (
                    scope_type,
                    scope_date,
                    parent_code,
                    current_value,
                    created_at,
                    updated_at
                )
                VALUES (
                    'annotation_task',
                    :scope_date,
                    :parent_code,
                    :current_value,
                    NOW(),
                    NOW()
                )
                ON DUPLICATE KEY UPDATE
                    current_value = GREATEST(current_value, VALUES(current_value)),
                    updated_at = NOW()
                """
            ),
            {"scope_date": scope_date, "parent_code": batch_code, "current_value": current_value},
        )
        return
    existing = (
        bind.execute(
            sa.text(
                f"""
            SELECT id, current_value
            FROM {SEQUENCE_TABLE}
            WHERE scope_type = 'annotation_task'
              AND scope_date = :scope_date
              AND parent_code = :parent_code
            """
            ),
            {"scope_date": scope_date, "parent_code": batch_code},
        )
        .mappings()
        .first()
    )
    if existing is None:
        bind.execute(
            sa.text(
                f"""
                INSERT INTO {SEQUENCE_TABLE} (
                    scope_type,
                    scope_date,
                    parent_code,
                    current_value,
                    created_at,
                    updated_at
                )
                VALUES (
                    'annotation_task',
                    :scope_date,
                    :parent_code,
                    :current_value,
                    CURRENT_TIMESTAMP,
                    CURRENT_TIMESTAMP
                )
                """
            ),
            {"scope_date": scope_date, "parent_code": batch_code, "current_value": current_value},
        )
    elif int(existing["current_value"]) < current_value:
        bind.execute(
            sa.text(
                f"""
                UPDATE {SEQUENCE_TABLE}
                SET current_value = :current_value,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = :row_id
                """
            ),
            {"current_value": current_value, "row_id": existing["id"]},
        )
