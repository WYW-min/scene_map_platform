from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from io import BytesIO
from typing import Any, Generic, Protocol, TypeVar
from uuid import uuid4

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from pydantic import BaseModel


@dataclass(frozen=True)
class ImportColumn:
    header: str
    field: str
    width: int
    example: str | int | float
    description: str
    scope: str = "row"
    required: str = "never"


class ImportIssue(Protocol):
    row_number: int
    field: str
    message: str

    def model_dump(self) -> dict[str, Any]: ...


IssueT = TypeVar("IssueT", bound=ImportIssue)
WarningT = TypeVar("WarningT", bound=ImportIssue)
RowT = TypeVar("RowT", bound=BaseModel)


@dataclass(frozen=True)
class ParsedImportFrame(Generic[IssueT]):
    frame: pd.DataFrame | None
    errors: list[IssueT]
    raw_row_count: int


class ImportBatchStore(Generic[RowT]):
    def __init__(self) -> None:
        self._batches: dict[str, list[RowT]] = {}

    def clear(self) -> None:
        self._batches.clear()

    def create(self, rows: list[RowT]) -> str:
        batch_id = str(uuid4())
        self._batches[batch_id] = rows
        return batch_id

    def get(self, batch_id: str) -> list[RowT] | None:
        return self._batches.get(batch_id)

    def discard(self, batch_id: str) -> None:
        self._batches.pop(batch_id, None)


def build_excel_import_template(
    *,
    sheet_title: str,
    columns: Sequence[ImportColumn],
    additional_notes: Iterable[tuple[str, str]] = (),
    note_first_col_width: int = 26,
    note_second_col_width: int = 92,
    header_fill_color: str = "FCE4D6",
) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = sheet_title
    sheet.append([column.header for column in columns])
    sheet.append([column.example for column in columns])
    header_fill = PatternFill("solid", fgColor=header_fill_color)
    for index, column in enumerate(columns, start=1):
        cell = sheet.cell(row=1, column=index)
        cell.font = Font(bold=True, color="1F2937")
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")
        sheet.column_dimensions[cell.column_letter].width = column.width
    for row in sheet.iter_rows(min_row=2, max_row=2):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    sheet.freeze_panes = "A2"

    note = workbook.create_sheet("填写说明")
    note.append(["字段", "说明"])
    for column in columns:
        note.append([column.header, column.description])
    for item in additional_notes:
        note.append(list(item))
    note.column_dimensions["A"].width = note_first_col_width
    note.column_dimensions["B"].width = note_second_col_width
    for cell in note[1]:
        cell.font = Font(bold=True)

    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def read_excel_import_frame(
    *,
    content: bytes,
    filename: str,
    template_headers: Sequence[str],
    template_label: str,
    error_factory: Callable[[int, str, str], IssueT],
) -> ParsedImportFrame[IssueT]:
    clean_filename = filename.strip().lower()
    if clean_filename and not clean_filename.endswith(".xlsx"):
        return ParsedImportFrame(
            frame=None,
            errors=[error_factory(0, "模板", f"请上传 .xlsx 格式的{template_label}导入模板")],
            raw_row_count=0,
        )
    try:
        frame = pd.read_excel(BytesIO(content), sheet_name=0, dtype=str, keep_default_na=False)
    except Exception as exc:
        return ParsedImportFrame(
            frame=None,
            errors=[error_factory(0, "模板", f"Excel 文件解析失败：{exc}")],
            raw_row_count=0,
        )
    frame.columns = [str(column).strip().replace("\ufeff", "") for column in frame.columns]
    raw_row_count = sum(
        1
        for _frame_index, record in frame.iterrows()
        if any(str(value).strip() for value in record.tolist())
    )
    missing_headers = [header for header in template_headers if header not in frame.columns]
    if missing_headers:
        return ParsedImportFrame(
            frame=None,
            errors=[
                error_factory(
                    1,
                    "模板",
                    f"模板列缺失：{'、'.join(missing_headers)}",
                )
            ],
            raw_row_count=raw_row_count,
        )
    return ParsedImportFrame(frame=frame, errors=[], raw_row_count=raw_row_count)


def build_import_result(
    *,
    valid: bool,
    rows: list[RowT],
    errors: list[IssueT],
    warnings: list[WarningT],
    template_headers: Sequence[str],
    total_rows: int | None = None,
    include_rows: bool = False,
) -> dict:
    normalized_errors = normalize_import_errors(errors, template_headers=template_headers)
    normalized_warnings = normalize_import_warnings(
        warnings,
        normalized_errors,
        template_headers=template_headers,
    )
    total = len(rows) if total_rows is None else total_rows
    invalid_row_numbers = {item.row_number for item in normalized_errors if item.row_number > 0}
    valid_count = 0 if normalized_errors and not rows else max(0, total - min(total, len(invalid_row_numbers)))
    result = {
        "valid": valid,
        "import_batch_id": None,
        "errors": [item.model_dump() for item in normalized_errors],
        "warnings": [item.model_dump() for item in normalized_warnings],
        "summary": {"total": total, "valid": valid_count},
    }
    if include_rows:
        result["rows"] = [item.model_dump() for item in rows]
    return result


def normalize_import_errors(
    errors: list[IssueT],
    *,
    template_headers: Sequence[str],
) -> list[IssueT]:
    first_error_by_row: dict[int, tuple[int, IssueT]] = {}
    template_errors: list[tuple[int, IssueT]] = []
    for index, item in enumerate(errors):
        if item.field == "模板" or item.row_number <= 0:
            template_errors.append((index, item))
            continue
        current = first_error_by_row.get(item.row_number)
        if current is None or _issue_sort_key(item, index, template_headers) < _issue_sort_key(
            current[1],
            current[0],
            template_headers,
        ):
            first_error_by_row[item.row_number] = (index, item)
    sorted_template_errors = [
        item
        for index, item in sorted(
            template_errors,
            key=lambda pair: _issue_sort_key(pair[1], pair[0], template_headers),
        )
    ]
    sorted_row_errors = [
        item
        for index, item in sorted(
            first_error_by_row.values(),
            key=lambda pair: _issue_sort_key(pair[1], pair[0], template_headers),
        )
    ]
    return sorted_template_errors + sorted_row_errors


def normalize_import_warnings(
    warnings: list[WarningT],
    errors: list[ImportIssue],
    *,
    template_headers: Sequence[str],
) -> list[WarningT]:
    error_row_numbers = {item.row_number for item in errors if item.row_number > 0}
    return [
        item
        for index, item in sorted(
            enumerate(warnings),
            key=lambda pair: _issue_sort_key(pair[1], pair[0], template_headers),
        )
        if item.row_number not in error_row_numbers
    ]


def _issue_sort_key(
    item: ImportIssue,
    original_index: int,
    template_headers: Sequence[str],
) -> tuple[int, int, int, int]:
    template_order = 0 if item.field == "模板" or item.row_number <= 0 else 1
    row_number = max(item.row_number, 0)
    return (template_order, row_number, _field_sort_order(item.field, template_headers), original_index)


def _field_sort_order(field: str, template_headers: Sequence[str]) -> int:
    if field == "模板":
        return -1
    try:
        return list(template_headers).index(field)
    except ValueError:
        return len(template_headers) + 1
