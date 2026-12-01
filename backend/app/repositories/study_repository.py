import logging
import uuid
from datetime import date, datetime

from sqlalchemy import and_, case, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.sm2 import DEFAULT_EASE, CardState
from app.models import Card, CardProgress, ReviewLog, User

logger = logging.getLogger(__name__)

# карточки, которые учат короткими шагами (1–10 минут); в Anki это «Изучаемые» (красное число)
LEARNING_STATES = (CardState.LEARNING, CardState.RELEARNING)


def _progress_join(user_id: uuid.UUID):
    return and_(CardProgress.card_id == Card.id, CardProgress.user_id == user_id)


class StudyRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    # --- состояние карточек ---
    def lock_history(self, user_id: uuid.UUID) -> None:
        # Ответ и отмена из двух вкладок должны видеть результат предыдущей операции.
        # Блокируем одну строку пользователя до commit, в том числе для ещё новой карточки.
        self.session.execute(select(User.id).where(User.id == user_id).with_for_update())

    def get_progress(self, user_id: uuid.UUID, card_id: uuid.UUID) -> CardProgress | None:
        return self.session.get(CardProgress, (user_id, card_id))

    def get_or_create_progress(self, user_id: uuid.UUID, card_id: uuid.UUID, now: datetime) -> CardProgress:
        """Состояние карточки; при первом ответе создаётся запись «новая».

        INSERT … ON CONFLICT DO NOTHING: если два запроса пришли одновременно (двойной клик),
        запись создаст только один, а второй просто её прочитает — без ошибки уникальности.
        """
        stmt = (
            insert(CardProgress)
            .values(
                user_id=user_id,
                card_id=card_id,
                state=CardState.NEW,
                step=0,
                ease=DEFAULT_EASE,
                interval_days=0,
                repetitions=0,
                lapses=0,
                is_leech=False,
                due_at=now,
                created_at=now,
            )
            .on_conflict_do_nothing(index_elements=[CardProgress.user_id, CardProgress.card_id])
        )
        self.session.execute(stmt)
        return self.session.get(CardProgress, (user_id, card_id))

    def delete_progress(self, progress: CardProgress) -> None:
        self.session.delete(progress)
        self.session.flush()

    def add_log(self, log: ReviewLog) -> None:
        self.session.add(log)
        self.session.flush()

    def last_log(self, user_id: uuid.UUID, review_id: int | None = None) -> ReviewLog | None:
        stmt = select(ReviewLog).where(ReviewLog.user_id == user_id)
        if review_id is not None:
            card_id = self.session.scalar(
                select(ReviewLog.card_id).where(ReviewLog.id == review_id, ReviewLog.user_id == user_id)
            )
            if card_id is None:
                return None
            stmt = stmt.where(ReviewLog.card_id == card_id)
        return self.session.scalar(stmt.order_by(ReviewLog.id.desc()).limit(1))

    def delete_log(self, log: ReviewLog) -> None:
        self.session.delete(log)
        self.session.flush()

    # --- очередь повторения ---
    def learning_cards(self, user_id: uuid.UUID, deck_id: uuid.UUID, until: datetime) -> list[tuple[Card, CardProgress]]:
        """Карточки на шагах обучения со сроком до until (дневные лимиты на них не действуют)."""
        stmt = (
            select(Card, CardProgress)
            .join(CardProgress, _progress_join(user_id))
            .where(Card.deck_id == deck_id, CardProgress.state.in_(LEARNING_STATES), CardProgress.due_at <= until)
            .order_by(CardProgress.due_at)
        )
        return [(card, progress) for card, progress in self.session.execute(stmt).unique().all()]

    def review_cards(
        self, user_id: uuid.UUID, deck_id: uuid.UUID, until: datetime, limit: int
    ) -> list[tuple[Card, CardProgress]]:
        """Выученные карточки, которые пора повторить (срок раньше until), самые давние первыми."""
        stmt = (
            select(Card, CardProgress)
            .join(CardProgress, _progress_join(user_id))
            .where(Card.deck_id == deck_id, CardProgress.state == CardState.REVIEW, CardProgress.due_at < until)
            .order_by(CardProgress.due_at)
            .limit(limit)
        )
        return [(card, progress) for card, progress in self.session.execute(stmt).unique().all()]

    def new_cards(self, user_id: uuid.UUID, deck_id: uuid.UUID, limit: int) -> list[Card]:
        stmt = (
            select(Card)
            .outerjoin(CardProgress, _progress_join(user_id))
            .where(Card.deck_id == deck_id, CardProgress.card_id.is_(None))
            .order_by(Card.position, Card.created_at)
            .limit(limit)
        )
        return list(self.session.scalars(stmt).unique().all())

    def count_introduced_since(self, user_id: uuid.UUID, since: datetime) -> int:
        """Сколько новых карточек пользователь начал учить с момента since (для лимита новых)."""
        stmt = select(func.count()).where(CardProgress.user_id == user_id, CardProgress.created_at >= since)
        return self.session.scalar(stmt) or 0

    def count_answers_since(self, user_id: uuid.UUID, since: datetime, state: CardState | None = None) -> int:
        """Сколько ответов с момента since; state — только ответы на карточки в этом состоянии."""
        conditions = [ReviewLog.user_id == user_id, ReviewLog.reviewed_at >= since]
        if state is not None:
            conditions.append(ReviewLog.state == state)
        return self.session.scalar(select(func.count(ReviewLog.id)).where(*conditions)) or 0

    # --- сводка по колодам ---
    def due_by_deck(self, user_id: uuid.UUID, until: datetime) -> dict[uuid.UUID, int]:
        """Сколько карточек каждой колоды ждут сегодня (срок раньше until), включая изучаемые."""
        stmt = (
            select(Card.deck_id, func.count(Card.id))
            .join(CardProgress, _progress_join(user_id))
            .where(CardProgress.state != CardState.NEW, CardProgress.due_at < until)
            .group_by(Card.deck_id)
        )
        return {deck_id: int(n) for deck_id, n in self.session.execute(stmt).all()}

    def learning_by_deck(self, user_id: uuid.UUID, until: datetime) -> dict[uuid.UUID, int]:
        """Сколько из них — на шагах обучения или переучивания («Изучаемые», красное число)."""
        stmt = (
            select(Card.deck_id, func.count(Card.id))
            .join(CardProgress, _progress_join(user_id))
            .where(CardProgress.state.in_(LEARNING_STATES), CardProgress.due_at < until)
            .group_by(Card.deck_id)
        )
        return {deck_id: int(n) for deck_id, n in self.session.execute(stmt).all()}

    def new_by_deck(self, user_id: uuid.UUID, deck_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
        if not deck_ids:
            return {}
        stmt = (
            select(Card.deck_id, func.count(Card.id))
            .outerjoin(CardProgress, _progress_join(user_id))
            .where(Card.deck_id.in_(deck_ids), CardProgress.card_id.is_(None))
            .group_by(Card.deck_id)
        )
        return {deck_id: int(n) for deck_id, n in self.session.execute(stmt).all()}

    # --- активность и статистика ---
    def activity(self, user_id: uuid.UUID, since: datetime, tz: str) -> list[tuple[date, int]]:
        """Количество ответов по дням в часовом поясе пользователя."""
        local_day = func.date(func.timezone(tz, ReviewLog.reviewed_at))
        stmt = (
            select(local_day, func.count(ReviewLog.id))
            .where(ReviewLog.user_id == user_id, ReviewLog.reviewed_at >= since)
            .group_by(local_day)
            .order_by(local_day)
        )
        return [(day, int(n)) for day, n in self.session.execute(stmt).all()]

    def accuracy_since(self, user_id: uuid.UUID, since: datetime) -> tuple[int, int]:
        return self._accuracy(ReviewLog.user_id == user_id, ReviewLog.reviewed_at >= since)

    def deck_accuracy(self, user_id: uuid.UUID, deck_id: uuid.UUID) -> tuple[int, int]:
        return self._accuracy(ReviewLog.user_id == user_id, ReviewLog.deck_id == deck_id)

    def _accuracy(self, *conditions) -> tuple[int, int]:
        """(всего ответов, из них «вспомнил» — оценка 3 и выше)."""
        stmt = select(
            func.count(ReviewLog.id),
            func.coalesce(func.sum(case((ReviewLog.quality >= 3, 1), else_=0)), 0),
        ).where(*conditions)
        total, correct = self.session.execute(stmt).one()
        return int(total), int(correct)

    def deck_breakdown(self, user_id: uuid.UUID, deck_id: uuid.UUID) -> dict[str, int]:
        """Сколько карточек колоды новых, изучаемых (шаги обучения) и выученных (review)."""
        stmt = (
            select(
                func.count(Card.id),
                func.count(CardProgress.card_id),
                func.coalesce(func.sum(case((CardProgress.state == CardState.REVIEW, 1), else_=0)), 0),
            )
            .select_from(Card)
            .outerjoin(CardProgress, _progress_join(user_id))
            .where(Card.deck_id == deck_id)
        )
        total, studied, learned = self.session.execute(stmt).one()
        return {
            "total": int(total),
            "new": int(total) - int(studied),
            "learning": int(studied) - int(learned),
            "mastered": int(learned),
        }

    def deck_due_dates(
        self, user_id: uuid.UUID, deck_id: uuid.UUID, until: datetime, tz: str
    ) -> list[tuple[date, int]]:
        """Сколько повторений придётся на каждый день до until (просроченные — по их дате)."""
        local_day = func.date(func.timezone(tz, CardProgress.due_at))
        stmt = (
            select(local_day, func.count(CardProgress.card_id))
            .join(Card, Card.id == CardProgress.card_id)
            .where(CardProgress.user_id == user_id, Card.deck_id == deck_id, CardProgress.due_at < until)
            .group_by(local_day)
            .order_by(local_day)
        )
        return [(day, int(n)) for day, n in self.session.execute(stmt).all()]

    def count_reviews(self, *conditions) -> int:
        return self.session.scalar(select(func.count(ReviewLog.id)).where(*conditions)) or 0
