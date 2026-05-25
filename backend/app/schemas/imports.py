from __future__ import annotations

from pydantic import BaseModel


class ImportErrorItem(BaseModel):
    row_number: int
    field: str
    message: str


class ImportWarningItem(BaseModel):
    row_number: int
    field: str
    message: str
