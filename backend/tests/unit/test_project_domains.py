from __future__ import annotations

from app.domains.projects import make_result_code


def test_make_result_code_generates_stable_internal_uuid_code_shape() -> None:
    code = make_result_code()

    assert code.startswith("result_")
    assert len(code) == len("result_") + 32
    assert int(code.removeprefix("result_"), 16) >= 0


def test_make_result_code_generates_distinct_values() -> None:
    codes = {make_result_code() for _ in range(20)}

    assert len(codes) == 20
