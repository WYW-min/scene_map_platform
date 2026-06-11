from __future__ import annotations

import logging

from app.core import logging as app_logging
from app.core.logging import REDACTED, redact_log_value, redact_query_string


def test_redact_query_string_hides_sensitive_callback_values() -> None:
    query = "code=oauth-code&state=/information&access_token=secret-token&project_code=P001"

    redacted = redact_query_string(query)

    assert f"code={REDACTED}" in redacted
    assert f"access_token={REDACTED}" in redacted
    assert "state=%2Finformation" in redacted
    assert "project_code=P001" in redacted
    assert "oauth-code" not in redacted
    assert "secret-token" not in redacted


def test_redact_log_value_keeps_business_codes_but_hides_secrets() -> None:
    payload = {
        "project_code": "P001",
        "auth": {
            "client_secret": "secret",
            "refresh_token": "refresh",
        },
        "items": [{"password": "pwd", "field": "name"}],
    }

    redacted = redact_log_value(payload)

    assert redacted["project_code"] == "P001"
    assert redacted["auth"]["client_secret"] == REDACTED
    assert redacted["auth"]["refresh_token"] == REDACTED
    assert redacted["items"][0]["password"] == REDACTED
    assert redacted["items"][0]["field"] == "name"


def test_configure_logging_quiets_noisy_third_party_loggers(monkeypatch) -> None:
    monkeypatch.setattr(app_logging, "_configured", False)

    app_logging.configure_logging()

    assert logging.getLogger("urllib3").level == logging.ERROR
    assert logging.getLogger("clickhouse_connect").level == logging.ERROR
