from __future__ import annotations

from pydantic import BaseModel, Field


class ApplicationUserOption(BaseModel):
    provider: str
    external_uid: str
    username: str = ""
    display_name: str
    title: str = ""
    department_name: list[str] = Field(default_factory=list)
    avatar: str = ""
    email: str = ""
    phone: str = ""
    dingtalk_id: str = ""
    beisen_user_id: str = ""
    beisen_job_number: str = ""
