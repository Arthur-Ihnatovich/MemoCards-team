import re
import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field

from app.models import Card, Deck, DeckVisibility
from app.schemas.common import ApiModel, Stripped, UserBrief

TAG_RE = re.compile(r"^[\w\- +#.]{1,40}$", re.UNICODE)
MAX_TAGS = 8


def _normalize_tags(value: list[str] | None) -> list[str] | None:
    if value is None:
        return None
    result: list[str] = []
    for raw in value:
        tag = " ".join(str(raw).split()).lower()
        if not tag:
            continue
        if not TAG_RE.match(tag):
            raise ValueError(f"Недопустимый тег «{tag[:40]}»")
        if tag not in result:
            result.append(tag)
    if len(result) > MAX_TAGS:
        raise ValueError(f"Не больше {MAX_TAGS} тегов")
    return result


Tags = Annotated[list[str], AfterValidator(_normalize_tags)]


class DeckCreate(BaseModel):
    title: Stripped = Field(min_length=1, max_length=120)
    description: Stripped = Field(default="", max_length=2000)
    visibility: DeckVisibility = DeckVisibility.PRIVATE
    tags: Tags = Field(default_factory=list)


class DeckUpdate(BaseModel):
    title: Stripped | None = Field(default=None, min_length=1, max_length=120)
    description: Stripped | None = Field(default=None, max_length=2000)
    visibility: DeckVisibility | None = None
    tags: Tags | None = None


class DeckOut(ApiModel):
    id: uuid.UUID
    title: str
    description: str
    visibility: DeckVisibility
    is_hidden: bool
    tags: list[str]
    owner: UserBrief
    card_count: int
    source_deck_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def build(cls, deck: Deck, card_count: int, **extra):
        return cls(
            id=deck.id,
            title=deck.title,
            description=deck.description,
            visibility=deck.visibility,
            is_hidden=deck.is_hidden,
            tags=deck.tag_names,
            owner=UserBrief.model_validate(deck.owner),
            card_count=card_count,
            source_deck_id=deck.source_deck_id,
            created_at=deck.created_at,
            updated_at=deck.updated_at,
            **extra,
        )


class DeckSummary(DeckOut):
    """Колода в списке «Мои колоды»: плюс сколько карточек ждёт сегодня."""

    due_count: int = 0    # всего к повторению (включая изучаемые)
    learn_count: int = 0  # из них переучиваются после ошибки
    new_count: int = 0


class DeckDetail(DeckOut):
    is_owner: bool
    can_edit: bool


class TagOut(BaseModel):
    name: str
    count: int


class ForecastDay(BaseModel):
    date: date
    count: int


class DeckStats(BaseModel):
    total: int
    new: int
    learning: int
    mastered: int
    reviews_total: int
    accuracy: float | None  # доля ответов «вспомнил» (оценка ≥ 3), от 0 до 1
    due_today: int          # к повторению до конца дня (включая изучаемые)
    learn_today: int = 0    # из них переучиваются после ошибки
    forecast: list[ForecastDay]


# ---------- карточки ----------
class CardIn(BaseModel):
    front: Stripped = Field(min_length=1, max_length=5000)
    back: Stripped = Field(min_length=1, max_length=5000)


class CardUpdate(BaseModel):
    front: Stripped | None = Field(default=None, min_length=1, max_length=5000)
    back: Stripped | None = Field(default=None, min_length=1, max_length=5000)


class CardOut(ApiModel):
    id: uuid.UUID
    deck_id: uuid.UUID
    front: str
    back: str
    position: int
    created_at: datetime
    updated_at: datetime

    @classmethod
    def build(cls, card: Card) -> "CardOut":
        return cls.model_validate(card)


class CardsOrder(BaseModel):
    card_ids: list[uuid.UUID] = Field(max_length=5000)


class ImportIn(BaseModel):
    text: str = Field(min_length=1, max_length=500_000)
    separator: Literal["auto", "tab", "semicolon", "dash", "pipe"] = "auto"
    dry_run: bool = True


class ImportItemOut(BaseModel):
    line: int
    front: str
    back: str


class ImportProblemOut(BaseModel):
    line: int
    text: str
    message: str


class ImportResultOut(BaseModel):
    separator: str | None
    separator_label: str | None
    items: list[ImportItemOut]
    errors: list[ImportProblemOut]
    created: int
