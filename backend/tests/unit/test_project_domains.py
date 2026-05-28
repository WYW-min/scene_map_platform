from __future__ import annotations

from app.domains.projects import clean_field_display_name, make_result_code


def test_make_result_code_generates_stable_internal_uuid_code_shape() -> None:
    code = make_result_code()

    assert code.startswith("result_")
    assert len(code) == len("result_") + 32
    assert int(code.removeprefix("result_"), 16) >= 0


def test_make_result_code_generates_distinct_values() -> None:
    codes = {make_result_code() for _ in range(20)}

    assert len(codes) == 20


def test_clean_field_display_name_removes_only_data_type_suffix() -> None:
    assert clean_field_display_name("主键id(int)", "id") == "主键id"
    assert clean_field_display_name("申请时间（datetime）", "created_at") == "申请时间"
    assert clean_field_display_name("订单金额(decimal(10,2))", "amount") == "订单金额"
    assert clean_field_display_name("时长(ms)", "duration_ms") == "时长(ms)"
    assert clean_field_display_name("", "source_field") == "source_field"
