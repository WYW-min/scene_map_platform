from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.adapters.auth import AuthProvider, get_auth_provider
from app.core.exceptions import SceneMapError
from app.core.logging import logger
from app.core.session_store import SessionSnapshot
from app.models.auth import AuthUserSnapshot
from app.repositories.auth_users import AuthUserSnapshotRepository
from app.schemas.auth_users import ApplicationUserOption


class AuthUserService:
    def __init__(self, db: Session, auth_provider: AuthProvider | None = None) -> None:
        self.db = db
        self.auth_provider = auth_provider or get_auth_provider()
        self.repo = AuthUserSnapshotRepository(db)

    def list_application_users(self, snapshot: SessionSnapshot) -> list[ApplicationUserOption]:
        provider_name = self.auth_provider.provider_name
        try:
            users = self.auth_provider.list_application_users(snapshot)
            self.repo.replace_provider_snapshot(provider=provider_name, users=users)
            self.db.commit()
            return [self._option_from_mapping(item) for item in users]
        except SceneMapError as exc:
            self.db.rollback()
            fallback = self.repo.list_active_users(provider_name)
            if not fallback:
                raise
            logger.bind(
                component="auth",
                action="list_application_users",
                provider=provider_name,
                result="fallback",
                error_code=exc.code,
                fallback_user_count=len(fallback),
            ).warning("认证中心应用用户列表获取失败，已使用本地用户快照")
            return [self._option_from_snapshot(item) for item in fallback]

    def _option_from_mapping(self, item: dict[str, Any]) -> ApplicationUserOption:
        return ApplicationUserOption(
            provider=str(item.get("provider") or self.auth_provider.provider_name),
            external_uid=str(item.get("external_uid") or ""),
            username=str(item.get("username") or ""),
            display_name=str(item.get("display_name") or ""),
            title=str(item.get("title") or ""),
            department_name=self._department_list(item.get("department_name")),
            avatar=str(item.get("avatar") or ""),
            email=str(item.get("email") or ""),
            phone=str(item.get("phone") or ""),
            dingtalk_id=str(item.get("dingtalk_id") or ""),
            beisen_user_id=str(item.get("beisen_user_id") or ""),
            beisen_job_number=str(item.get("beisen_job_number") or ""),
        )

    def _option_from_snapshot(self, item: AuthUserSnapshot) -> ApplicationUserOption:
        return ApplicationUserOption(
            provider=item.provider,
            external_uid=item.external_uid,
            username=item.username,
            display_name=item.display_name,
            title=item.title,
            department_name=self._department_list(item.department_name),
            avatar=item.avatar,
            email=item.email,
            phone=item.phone,
            dingtalk_id=item.dingtalk_id,
            beisen_user_id=item.beisen_user_id,
            beisen_job_number=item.beisen_job_number,
        )

    def _department_list(self, value: object) -> list[str]:
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        return [item.strip() for item in str(value or "").splitlines() if item.strip()]
