from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from app.domains.enums import ImportJobType
from app.schemas.scene_categories import SceneCategoryImportRow
from app.schemas.standard_rules import StandardRuleImportRow


IMPORT_TYPE_BUTTONS = {
    ImportJobType.SCENE_CATEGORY.value: "button.information.scene.import",
    ImportJobType.STANDARD_RULE.value: "button.standard_library.import",
}


class ImportJobCancelled(Exception):
    pass


class ImportJobPaused(Exception):
    pass


class ImportJobResetRequested(Exception):
    pass


class ImportJobValidationCancelled(Exception):
    pass


@dataclass(frozen=True)
class PreparedImportRows:
    result: dict
    rows: list[SceneCategoryImportRow] | list[StandardRuleImportRow]
    source_row_numbers: list[int]


ValidationProgressCallback = Callable[[int, int], None]
