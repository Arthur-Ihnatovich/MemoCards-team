import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.deck import CardOut, DeckOut

CardStateName = Literal["new", "learning", "review", "relearning"]


class AnswerPreviews(BaseModel):
    """Через сколько карточка вернётся после каждой кнопки — готовые подписи: «1 мин», «10 мин», «4 д»."""

    again: str
    hard: str
    good: str
    easy: str


class StudyCardOut(BaseModel):
    card: CardOut
    state: CardStateName
    step: int
    interval_days: int
    ease: float
    lapses: int
    is_leech: bool              # карточку забыли 8 раз — стоит переформулировать
    due_at: datetime | None     # когда пора показать (у новых — None)
    previews: AnswerPreviews


class StudyQueueOut(BaseModel):
    deck: DeckOut
    cards: list[StudyCardOut]   # сначала изучаемые, затем к повторению, затем новые
    learning_count: int         # изучаемые в этой очереди (лимитом не ограничены)
    due_count: int              # сколько карточек колоды ждут сегодня (включая изучаемые)
    new_count: int              # сколько ещё не изучалось
    new_left_today: int         # сколько новых осталось по дневному лимиту
    reviews_left_today: int     # сколько повторений осталось по дневному лимиту


class ReviewIn(BaseModel):
    card_id: uuid.UUID
    quality: int = Field(ge=0, le=5)
    elapsed_ms: int | None = Field(default=None, ge=0, le=3_600_000)  # сколько думали над карточкой


class ReviewOut(BaseModel):
    review_id: int
    card_id: uuid.UUID
    quality: int
    state: CardStateName
    interval_days: int
    ease: float
    lapses: int
    is_leech: bool
    due_at: datetime
    # карточка вернётся в этой же сессии через столько секунд (шаг обучения), иначе None
    due_in_seconds: int | None
    # та же карточка для повторного показа в сессии (есть, только если due_in_seconds не None)
    again: StudyCardOut | None = None


class DeckDue(BaseModel):
    deck: DeckOut
    due_count: int        # всего ждут сегодня (включая изучаемые)
    learn_count: int = 0  # из них изучаемые
    new_count: int


class StudySummaryOut(BaseModel):
    due_today: int        # к повторению (с учётом дневного лимита)
    new_today: int        # новых можно взять сегодня
    reviewed_today: int
    streak: int
    accuracy_30d: float | None
    decks: list[DeckDue]


class ActivityDay(BaseModel):
    date: date
    count: int


class ActivityOut(BaseModel):
    days: list[ActivityDay]
    streak: int
    best_streak: int
    total: int
    active_days: int
