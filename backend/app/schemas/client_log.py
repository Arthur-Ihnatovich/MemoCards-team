from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

MAX_ENTRIES = 50


class ClientLogEntry(BaseModel):
    """Одна запись журнала браузера."""

    level: Literal["debug", "info", "warn", "error"]
    message: str = Field(max_length=2000)
    ts: datetime | None = Field(default=None, description="Когда произошло (время браузера)")
    url: str = Field(default="", max_length=500, description="Страница, на которой это случилось")
    context: dict | None = Field(default=None, description="Подробности: стек ошибки, номер запроса и т.п.")


class ClientLogBatch(BaseModel):
    """Пачка записей. Клиент копит записи и отправляет их вместе, чтобы не делать запрос на каждую."""

    session: str = Field(default="", max_length=64, description="Случайный номер вкладки: записи одной вкладки легко найти вместе")
    entries: list[ClientLogEntry] = Field(min_length=1, max_length=MAX_ENTRIES)
