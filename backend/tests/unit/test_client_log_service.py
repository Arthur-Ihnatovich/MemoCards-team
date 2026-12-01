"""Журнал браузера: записи попадают в журнал «client» одной строкой, частота ограничена."""
import logging
import uuid

import pytest

from app.core.errors import TooManyRequests
from app.core.rate_limit import SlidingWindowLimiter
from app.schemas.client_log import ClientLogBatch
from app.services.client_log_service import ClientLogService, one_line


def batch(*messages: str, level: str = "error") -> ClientLogBatch:
    return ClientLogBatch.model_validate(
        {
            "session": "tab-1",
            "entries": [{"level": level, "message": m, "url": "/decks", "context": {"status": 500}} for m in messages],
        }
    )


def test_entries_are_written_to_client_log(caplog):
    service = ClientLogService(limiter=SlidingWindowLimiter(10, 60))
    user_id = uuid.uuid4()
    with caplog.at_level(logging.INFO, logger="client"):
        accepted = service.ingest(batch("TypeError: x is undefined"), user_id=user_id, client_ip="10.0.0.5", user_agent="Firefox")
    assert accepted == 1
    record = caplog.records[-1]
    assert record.name == "client" and record.levelno == logging.ERROR
    text = record.getMessage()
    assert f"user={user_id}" in text and "TypeError: x is undefined" in text and '"status": 500' in text


def test_line_breaks_cannot_forge_log_lines():
    forged = "ok\n2026-11-17 12:00:00 INFO app: Вход администратора"
    assert "\n" not in one_line(forged)
    assert one_line("a\r\nb\tc") == "a ⏎ b c"


def test_flood_from_one_address_is_limited():
    service = ClientLogService(limiter=SlidingWindowLimiter(2, 60))
    service.ingest(batch("1"), user_id=None, client_ip="10.0.0.9", user_agent="")
    service.ingest(batch("2"), user_id=None, client_ip="10.0.0.9", user_agent="")
    with pytest.raises(TooManyRequests):
        service.ingest(batch("3"), user_id=None, client_ip="10.0.0.9", user_agent="")
    service.ingest(batch("4"), user_id=None, client_ip="10.0.0.10", user_agent="")  # другой адрес — свой лимит
