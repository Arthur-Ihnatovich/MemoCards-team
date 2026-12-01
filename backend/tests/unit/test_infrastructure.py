"""Ограничение частоты и ротация журнала (Rolling file из задания 4/1)."""
import logging

from app.core.config import get_settings
from app.core.logging_config import setup_logging
from app.core.rate_limit import SlidingWindowLimiter


def test_rate_limiter_window():
    now = [0.0]
    limiter = SlidingWindowLimiter(limit=2, window=5, clock=lambda: now[0])

    assert limiter.allow("u1") and limiter.allow("u1")
    assert not limiter.allow("u1")      # третье сообщение за 5 секунд — нельзя
    assert limiter.allow("u2")          # у другого пользователя свой счётчик
    now[0] = 5.1
    assert limiter.allow("u1")          # окно прошло


def test_log_file_rotates(tmp_path, monkeypatch):
    monkeypatch.setenv("LOG_TO_FILE", "true")
    monkeypatch.setenv("LOG_LEVEL", "INFO")
    monkeypatch.setenv("LOG_DIR", str(tmp_path))
    monkeypatch.setenv("LOG_MAX_BYTES", "300")
    monkeypatch.setenv("LOG_BACKUP_COUNT", "2")
    get_settings.cache_clear()
    try:
        setup_logging()
        logger = logging.getLogger("app.services.test")
        for i in range(40):
            logger.info("Строка журнала номер %s", i)

        files = sorted(p.name for p in tmp_path.iterdir())
        # старых файлов не больше BACKUP_COUNT; client.txt — отдельный журнал браузера (задание 6/1)
        assert files == ["client.txt", "log.txt", "log.txt.1", "log.txt.2"]

        logging.getLogger("client").warning("ошибка в браузере")
        assert "ошибка в браузере" in (tmp_path / "client.txt").read_text(encoding="utf-8")
        assert "ошибка в браузере" not in (tmp_path / "log.txt").read_text(encoding="utf-8")
    finally:
        monkeypatch.setenv("LOG_TO_FILE", "false")
        monkeypatch.setenv("LOG_LEVEL", "WARNING")
        get_settings.cache_clear()
        setup_logging()


def test_integrity_error_becomes_409_conflict():
    import asyncio
    import json

    from sqlalchemy.exc import IntegrityError

    from app.api.error_handlers import integrity_error_handler

    class FakeRequest:
        method = "POST"

        class url:
            path = "/api/groups/join"

    error = IntegrityError("INSERT …", {}, Exception("duplicate key"))
    response = asyncio.run(integrity_error_handler(FakeRequest(), error))
    assert response.status_code == 409
    assert json.loads(response.body)["error"]["code"] == "conflict"


def test_limiter_does_not_keep_empty_keys():
    from app.core.rate_limit import SlidingWindowLimiter

    seconds = [0.0]
    limiter = SlidingWindowLimiter(2, 10, clock=lambda: seconds[0])
    limiter.allow("anna")
    seconds[0] = 11
    assert not limiter.blocked("anna")
    assert limiter._events == {}
