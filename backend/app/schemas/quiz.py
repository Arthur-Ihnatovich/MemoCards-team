import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models import QuizAttempt


class QuizCreate(BaseModel):
    deck_id: uuid.UUID
    size: int = Field(default=10, ge=4, le=30)


class QuizDeckRef(BaseModel):
    id: uuid.UUID
    title: str


class QuizItemOut(BaseModel):
    id: uuid.UUID
    position: int
    prompt: str
    options: list[str]
    chosen_index: int | None
    # правильный ответ раскрывается только после завершения попытки
    correct_index: int | None
    is_correct: bool | None


class QuizOut(BaseModel):
    id: uuid.UUID
    deck: QuizDeckRef
    created_at: datetime
    finished_at: datetime | None
    score: int
    total: int
    items: list[QuizItemOut]

    @classmethod
    def build(cls, attempt: QuizAttempt) -> "QuizOut":
        finished = attempt.finished_at is not None
        return cls(
            id=attempt.id,
            deck=QuizDeckRef(id=attempt.deck.id, title=attempt.deck.title),
            created_at=attempt.created_at,
            finished_at=attempt.finished_at,
            score=attempt.score,
            total=attempt.total,
            items=[
                QuizItemOut(
                    id=item.id,
                    position=item.position,
                    prompt=item.prompt,
                    options=list(item.options),
                    chosen_index=item.chosen_index,
                    correct_index=item.correct_index if finished else None,
                    is_correct=item.is_correct if finished else None,
                )
                for item in attempt.items
            ],
        )


class QuizAnswerIn(BaseModel):
    item_id: uuid.UUID
    chosen_index: int = Field(ge=0, le=3)


class QuizSubmitIn(BaseModel):
    answers: list[QuizAnswerIn] = Field(max_length=30)


class QuizHistoryItem(BaseModel):
    id: uuid.UUID
    deck: QuizDeckRef
    score: int
    total: int
    finished_at: datetime
