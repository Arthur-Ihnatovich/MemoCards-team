"""Журнал браузера на сервере (задание 6/1).

Клиент (frontend/src/lib/logger.js) копит записи — ошибки JavaScript, неудачные запросы к API,
обрывы WebSocket — и пачками отправляет их сюда. Сервер пишет их отдельным журналом
logs/client.txt (с ротацией, как и основной log.txt), чтобы ошибки у пользователей можно было
разобрать, даже если сам пользователь ничего не сообщил.

Безопасность: текст из браузера — чужие данные. Переводы строк заменяются, иначе можно
было бы «дописать» в журнал поддельную строку, похожую на запись сервера (log injection).
"""
import json
import logging
import uuid

from app.core.config import get_settings
from app.core.errors import TooManyRequests
from app.core.rate_limit import SlidingWindowLimiter
from app.schemas.client_log import ClientLogBatch

client_logger = logging.getLogger("client")

LEVELS = {"debug": logging.DEBUG, "info": logging.INFO, "warn": logging.WARNING, "error": logging.ERROR}
CONTEXT_MAX = 2000

default_limiter = SlidingWindowLimiter(get_settings().client_log_rate_limit, 60.0)


def one_line(text: str) -> str:
    """Убрать переводы строк и управляющие символы: одна запись — одна строка журнала."""
    return "".join(ch if ch.isprintable() else " " for ch in text.replace("\r\n", " ⏎ ").replace("\n", " ⏎ "))


class ClientLogService:
    def __init__(self, limiter: SlidingWindowLimiter = default_limiter) -> None:
        self.limiter = limiter

    def ingest(
        self,
        batch: ClientLogBatch,
        *,
        user_id: uuid.UUID | None,
        client_ip: str,
        user_agent: str,
    ) -> int:
        """Записать пачку в журнал. Возвращает, сколько записей принято."""
        # лимит — на пользователя, а у гостей на адрес: сломанная страница не засыплет диск записями
        if not self.limiter.allow(user_id or client_ip):
            raise TooManyRequests("Слишком много записей журнала, подождите минуту", code="too_many_logs")
        who = f"user={user_id}" if user_id else "guest"
        session = one_line(batch.session)[:64] or "-"
        agent = one_line(user_agent)[:200]
        for entry in batch.entries:
            context = ""
            if entry.context:
                context = one_line(json.dumps(entry.context, ensure_ascii=False, default=str))[:CONTEXT_MAX]
            client_logger.log(
                LEVELS[entry.level],
                "%s session=%s ip=%s page=%s | %s%s | %s",
                who,
                session,
                client_ip,
                one_line(entry.url)[:500] or "-",
                one_line(entry.message),
                f" | {context}" if context else "",
                agent,
            )
        return len(batch.entries)
