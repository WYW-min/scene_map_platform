from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.auth import AuthUserSnapshot


def _text(value: object, max_length: int | None = None) -> str:
    result = str(value or "").strip()
    if max_length is not None:
        return result[:max_length]
    return result


def _department_text(value: object) -> str:
    if isinstance(value, list):
        departments = [_text(item) for item in value if _text(item)]
    else:
        departments = [_text(value)] if _text(value) else []
    return "\n".join(departments)[:2000]


class AuthUserSnapshotRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_active_users(self, provider: str) -> list[AuthUserSnapshot]:
        return list(
            self.db.scalars(
                select(AuthUserSnapshot)
                .where(
                    AuthUserSnapshot.provider == provider,
                    AuthUserSnapshot.is_active.is_(True),
                )
                .order_by(AuthUserSnapshot.display_name.asc(), AuthUserSnapshot.id.asc())
            ).all()
        )

    def replace_provider_snapshot(self, *, provider: str, users: list[dict[str, Any]]) -> None:
        now = datetime.now(UTC).replace(tzinfo=None)
        existing = list(
            self.db.scalars(
                select(AuthUserSnapshot).where(AuthUserSnapshot.provider == provider)
            ).all()
        )
        existing_by_uid = {item.external_uid: item for item in existing}
        seen_uids: set[str] = set()

        for item in existing:
            item.is_active = False
            item.updated_at = now

        for user in users:
            external_uid = _text(user.get("external_uid"), 128)
            display_name = _text(user.get("display_name"), 120)
            if not external_uid or not display_name or external_uid in seen_uids:
                continue
            seen_uids.add(external_uid)
            snapshot = existing_by_uid.get(external_uid)
            if snapshot is None:
                snapshot = AuthUserSnapshot(
                    provider=provider,
                    external_uid=external_uid,
                    display_name=display_name,
                    last_synced_at=now,
                    created_at=now,
                    updated_at=now,
                )
                self.db.add(snapshot)
            snapshot.username = _text(user.get("username"), 128)
            snapshot.display_name = display_name
            snapshot.title = _text(user.get("title"), 120)
            snapshot.department_name = _department_text(user.get("department_name"))
            snapshot.avatar = _text(user.get("avatar"), 500)
            snapshot.email = _text(user.get("email"), 160)
            snapshot.phone = _text(user.get("phone"), 64)
            snapshot.dingtalk_id = _text(user.get("dingtalk_id"), 128)
            snapshot.beisen_user_id = _text(user.get("beisen_user_id"), 128)
            snapshot.beisen_job_number = _text(user.get("beisen_job_number"), 128)
            snapshot.is_active = True
            snapshot.last_synced_at = now
            snapshot.updated_at = now

        self.db.flush()
