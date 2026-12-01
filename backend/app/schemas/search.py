import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import UserBrief

SearchKind = Literal["deck", "card", "message"]
SearchSort = Literal["relevance", "newest", "oldest", "title"]


class SearchHit(BaseModel):
    """Одна найденная колода, карточка или сообщение."""

    kind: SearchKind
    id: uuid.UUID
    title: str = Field(description="Колода — её название; карточка — название колоды; сообщение — группа или собеседник")
    snippet: str = Field(description="Фрагмент текста; найденные слова между символами \\u0002 и \\u0003")
    author: UserBrief | None
    happened_at: datetime = Field(description="Когда колоду или карточку меняли, когда сообщение отправили")
    rank: float = Field(description="Насколько хорошо подходит (больше — лучше)")
    deck_id: uuid.UUID | None = None
    group_id: uuid.UUID | None = None
    peer_id: uuid.UUID | None = Field(default=None, description="Собеседник, если это личное сообщение")


class SearchPage(BaseModel):
    query: str
    items: list[SearchHit]
    total: int = Field(description="Сколько найдено с учётом фильтра по типу")
    counts: dict[str, int] = Field(description="Сколько найдено каждого типа: deck, card, message")
    page: int
    size: int


class SearchParams(BaseModel):
    q: str = Field(max_length=200)
    kind: SearchKind | None = None
    author: str | None = Field(default=None, max_length=60)
    tag: str | None = Field(default=None, max_length=40)
    date_from: date | None = None
    date_to: date | None = None
    sort: SearchSort = "relevance"
    page: int = Field(default=1, ge=1)
    size: int = Field(default=20, ge=1, le=50)
