import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Index, SmallInteger, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CreatedAtMixin
from app.models.deck import Deck


class QuizAttempt(CreatedAtMixin, Base):
    __tablename__ = "quiz_attempts"
    # история «мои квизы»: завершённые попытки пользователя
    __table_args__ = (Index("ix_quiz_attempts_user_finished", "user_id", "finished_at"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    deck_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("decks.id", ondelete="CASCADE"), index=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    score: Mapped[int] = mapped_column(default=0)
    total: Mapped[int]

    deck: Mapped[Deck] = relationship(lazy="joined", innerjoin=True)
    items: Mapped[list["QuizItem"]] = relationship(
        back_populates="attempt",
        order_by="QuizItem.position",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class QuizItem(Base):
    """Вопрос квиза. Текст копируется из карточки: если её потом изменят,
    результаты старых попыток не «поплывут». Правильный вариант клиенту
    до завершения попытки не отдаётся."""

    __tablename__ = "quiz_items"
    __table_args__ = (UniqueConstraint("attempt_id", "position"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    attempt_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("quiz_attempts.id", ondelete="CASCADE"))
    position: Mapped[int]
    card_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("cards.id", ondelete="SET NULL"), index=True)
    prompt: Mapped[str] = mapped_column(Text)
    options: Mapped[list[str]] = mapped_column(JSON().with_variant(JSONB(), "postgresql"))
    correct_index: Mapped[int] = mapped_column(SmallInteger)
    chosen_index: Mapped[int | None] = mapped_column(SmallInteger)
    is_correct: Mapped[bool | None]

    attempt: Mapped[QuizAttempt] = relationship(back_populates="items")
