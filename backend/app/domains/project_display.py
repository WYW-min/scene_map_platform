from __future__ import annotations

from typing import Protocol


class ResultOptionLike(Protocol):
    result_name: str
    result_code: str


DATA_DISPLAY_MODULES = (
    "overview_pie",
    "batch_completion",
    "batch_recognition_accuracy",
    "batch_annotation_item_accuracy",
)

DATA_DISPLAY_MODULE_LABELS = {
    "overview_pie": "总标注任务统计",
    "batch_completion": "各批次标注完成度",
    "batch_recognition_accuracy": "各批次识别准确率",
    "batch_annotation_item_accuracy": "各批次标注项准确率",
}

POSITIVE_RESULT_CODE_HINTS = {
    "pass",
    "passed",
    "success",
    "true",
    "1",
    "通过",
    "合格",
    "正确",
    "命中",
}
POSITIVE_RESULT_NAME_HINTS = {"通过", "合格", "正确", "命中", "是", "准确", "正样本"}


def default_display_modules() -> list[str]:
    return list(DATA_DISPLAY_MODULES)


def infer_positive_result_codes(result_options: list[ResultOptionLike]) -> list[str]:
    matched = [
        item.result_code
        for item in result_options
        if _is_positive_result(item.result_code, item.result_name)
    ]
    if matched:
        return matched
    return [result_options[0].result_code] if result_options else []


def _is_positive_result(result_code: str, result_name: str) -> bool:
    clean_code = result_code.strip().casefold()
    clean_name = result_name.strip()
    return clean_code in POSITIVE_RESULT_CODE_HINTS or clean_name in POSITIVE_RESULT_NAME_HINTS
