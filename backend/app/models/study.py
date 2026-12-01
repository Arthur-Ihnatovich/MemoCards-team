import uuid
from datetime import datetime

from sqlalchemy import JSON, BigInteger, CheckConstraint, DateTime, ForeignKey, Identity, Index, SmallInteger, false, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.clock import utcnow
from app.core.sm2 import DEFAULT_EASE, CardState
from app.db.base import Base, str_enum


class CardProgress(Base):
    """Состояние карточки для пары (пользователь, карточка): где она в обучении и когда показать снова.

    Удаляется вместе с карточкой: без карточки её состояние не нужно.
    """

    __tablename__ = "card_progress"
    __table_args__ = (
        Index("ix_card_progress_user_due", "user_id", "due_at"),
        CheckConstraint("ease >= 1.3", name="ease_min"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    card_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("cards.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    # new / learning / review / relearning — см. app/core/sm2.py
    state: Mapped[CardState] = mapped_column(
        str_enum(CardState, "card_state"), default=CardState.NEW, server_default=CardState.NEW.value
    )
    step: Mapped[int] = mapped_column(SmallInteger, default=0, server_default="0")  # шаг обучения
    ease: Mapped[float] = mapped_column(default=DEFAULT_EASE)
    interval_days: Mapped[int] = mapped_column(default=0)
    repetitions: Mapped[int] = mapped_column(default=0)
    lapses: Mapped[int] = mapped_column(default=0)
    # «пиявка»: карточку забыли 8 раз — интерфейс предложит её переформулировать
    is_leech: Mapped[bool] = mapped_column(default=False, server_default=false())
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # когда карточку впервые показали этому пользователю (для лимита новых в день)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )


class ReviewLog(Base):
    """Журнал ответов: из него строятся тепловая карта, серия дней, статистика и «Отменить ответ».

    История принадлежит пользователю, а не колоде: если автор удалит карточку или колоду,
    записи остаются (card_id / deck_id становятся NULL), и календарь активности не меняется.
    """

    __tablename__ = "review_log"
    __table_args__ = (
        Index("ix_review_log_user_time", "user_id", "reviewed_at"),
        Index("ix_review_log_deck_user", "deck_id", "user_id"),
        CheckConstraint("quality BETWEEN 0 AND 5", name="quality_range"),
        CheckConstraint("elapsed_ms >= 0", name="elapsed_ms_range"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    card_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("cards.id", ondelete="SET NULL"), index=True)
    deck_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("decks.id", ondelete="SET NULL"))
    quality: Mapped[int] = mapped_column(SmallInteger)
    # состояние карточки ДО ответа: по нему дневной лимит считает только повторения выученных карточек
    state: Mapped[CardState] = mapped_column(
        str_enum(CardState, "card_state"), default=CardState.REVIEW, server_default=CardState.REVIEW.value
    )
    interval_before_days: Mapped[int] = mapped_column(default=0, server_default="0")
    interval_days: Mapped[int]  # интервал после ответа
    ease: Mapped[float] = mapped_column(default=DEFAULT_EASE, server_default=str(DEFAULT_EASE))  # лёгкость после ответа
    elapsed_ms: Mapped[int | None]  # сколько думали над карточкой (от показа вопроса до ответа)
    # снимок состояния до ответа — для «Отменить ответ»; NULL у записей, сделанных до версии 0.5
    before: Mapped[dict | None] = mapped_column(JSON().with_variant(JSONB(), "postgresql"))
    reviewed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )
