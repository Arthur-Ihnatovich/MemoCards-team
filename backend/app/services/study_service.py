"""Повторение карточек, статистика и активность.

Алгоритм (когда показать карточку снова) — в app/core/sm2.py; здесь только работа
с базой: прочитать состояние карточки, применить алгоритм, сохранить, записать в журнал.
"""
import logging
import random
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta

from app.core.clock import utcnow
from app.core.errors import Conflict, NotFound
from app.core.i18n import current_language
from app.core.sm2 import LEARN_AHEAD, CardState, Sm2State, interval_label, next_state, previews
from app.core.study_math import compute_streak, end_of_local_day, local_midnight, local_today, safe_timezone
from app.models import Card, CardProgress, ReviewLog, User
from app.repositories.deck_repository import CardRepository, DeckRepository
from app.repositories.study_repository import StudyRepository
from app.schemas.deck import CardOut, DeckOut, DeckStats, ForecastDay
from app.schemas.study import (
    ActivityDay,
    ActivityOut,
    AnswerPreviews,
    DeckDue,
    ReviewOut,
    StudyCardOut,
    StudyQueueOut,
    StudySummaryOut,
)
from app.services import UnitOfWork
from app.services.deck_service import DeckService

logger = logging.getLogger(__name__)

FORECAST_DAYS = 7
LEARNING_STATES = (CardState.LEARNING, CardState.RELEARNING)


def longest_streak(days: list[ActivityDay]) -> int:
    best = current = 0
    for day in days:
        current = current + 1 if day.count > 0 else 0
        best = max(best, current)
    return best


def state_of(progress: CardProgress | None) -> Sm2State:
    """Строка card_progress → состояние для алгоритма (нет строки — карточка новая)."""
    if progress is None:
        return Sm2State()
    return Sm2State(
        state=CardState(progress.state),
        step=progress.step,
        ease=progress.ease,
        interval_days=progress.interval_days,
        repetitions=progress.repetitions,
        lapses=progress.lapses,
        is_leech=progress.is_leech,
        due_at=progress.due_at,
    )


def apply_state(progress: CardProgress, state: Sm2State) -> None:
    """Состояние от алгоритма → строка card_progress."""
    progress.state = state.state
    progress.step = state.step
    progress.ease = state.ease
    progress.interval_days = state.interval_days
    progress.repetitions = state.repetitions
    progress.lapses = state.lapses
    progress.is_leech = state.is_leech
    progress.due_at = state.due_at


class StudyService:
    def __init__(
        self,
        uow: UnitOfWork,
        decks: DeckService,
        deck_repo: DeckRepository,
        cards: CardRepository,
        study: StudyRepository,
        clock: Callable[[], datetime] = utcnow,
        rng: random.Random | None = None,
        fuzz: bool = True,
    ) -> None:
        self.uow = uow
        self.decks = decks
        self.deck_repo = deck_repo
        self.cards = cards
        self.study = study
        self.clock = clock
        # разброс интервалов ±5 %; в тестах fuzz=False — тогда сроки точные и предсказуемые
        self.rng = (rng or random.Random()) if fuzz else None

    # ---------- время пользователя ----------
    def _limits_left(self, user: User, now: datetime) -> tuple[int, int, int]:
        """(повторений осталось по лимиту, новых осталось по лимиту, всего ответов сегодня)."""
        tz = safe_timezone(user.timezone)
        day_start = local_midnight(local_today(now, tz), tz)
        # в дневной лимит повторений идут только ответы на выученные карточки,
        # шаги обучения (1–10 минут) не ограничиваются — иначе карточку не доучить
        reviewed = self.study.count_answers_since(user.id, day_start, CardState.REVIEW)
        introduced = self.study.count_introduced_since(user.id, day_start)
        answered_today = self.study.count_answers_since(user.id, day_start)
        return (
            max(0, user.daily_review_limit - reviewed),
            max(0, user.daily_new_limit - introduced),
            answered_today,
        )

    # ---------- карточка для экрана повторения ----------
    @staticmethod
    def _previews(state: Sm2State, now: datetime) -> AnswerPreviews:
        lang = current_language.get()  # подписи — на языке интерфейса того, кто учит
        return AnswerPreviews(**{name: interval_label(delta, lang) for name, delta in previews(state, now).items()})

    def _study_card(self, card: Card, progress: CardProgress | None, now: datetime) -> StudyCardOut:
        state = state_of(progress)
        return StudyCardOut(
            card=CardOut.build(card),
            state=state.state.value,
            step=state.step,
            interval_days=state.interval_days,
            ease=state.ease,
            lapses=state.lapses,
            is_leech=state.is_leech,
            due_at=progress.due_at if progress else None,
            # подсказки считаем на момент, когда карточку покажут (не раньше «сейчас»)
            previews=self._previews(state, max(now, state.due_at) if state.due_at else now),
        )

    # ---------- сессия повторения ----------
    def queue(self, user: User, deck_id: uuid.UUID, limit: int = 50) -> StudyQueueOut:
        """Очередь: сначала изучаемые (шаги обучения), затем к повторению, затем новые."""
        deck = self.decks.get_viewable(user, deck_id)
        now = self.clock()
        day_end = end_of_local_day(now, safe_timezone(user.timezone))
        reviews_left, new_left, _ = self._limits_left(user, now)

        # 1) изучаемые — со сроком в ближайшие 20 минут: клиент покажет их, когда подойдёт время
        learning = self.study.learning_cards(user.id, deck.id, now + LEARN_AHEAD)
        # 2) выученные, которым пора повториться сегодня, — не больше дневного лимита
        room = max(0, limit - len(learning))
        review_take = min(room, reviews_left)
        reviews = self.study.review_cards(user.id, deck.id, day_end, review_take) if review_take else []
        # 3) новые — если осталось место и не исчерпан дневной лимит новых
        new_take = min(room - len(reviews), new_left)
        new_cards = self.study.new_cards(user.id, deck.id, new_take) if new_take > 0 else []

        items = [self._study_card(card, progress, now) for card, progress in learning + reviews]
        items += [self._study_card(card, None, now) for card in new_cards]
        return StudyQueueOut(
            deck=DeckOut.build(deck, self.decks.card_count(deck.id)),
            cards=items,
            learning_count=len(learning),
            due_count=self.study.due_by_deck(user.id, day_end).get(deck.id, 0),
            new_count=self.study.new_by_deck(user.id, [deck.id]).get(deck.id, 0),
            new_left_today=new_left,
            reviews_left_today=reviews_left,
        )

    def review(self, user: User, card_id: uuid.UUID, quality: int, elapsed_ms: int | None = None) -> ReviewOut:
        card = self.cards.get(card_id)
        if card is None:
            raise NotFound("Карточка не найдена")
        self.decks.get_viewable(user, card.deck_id)

        self.study.lock_history(user.id)
        now = self.clock()
        progress = self.study.get_or_create_progress(user.id, card.id, now)
        before = state_of(progress)
        # снимок «как было» для отмены ответа; новой карточке достаточно пометки «была новой»
        if before.state == CardState.NEW:
            snapshot = {"state": CardState.NEW.value}
        else:
            snapshot = before.to_dict() | {
                "last_reviewed_at": progress.last_reviewed_at.isoformat() if progress.last_reviewed_at else None
            }

        after = next_state(before, quality, now, self.rng)
        apply_state(progress, after)
        progress.last_reviewed_at = now
        log = ReviewLog(
            user_id=user.id,
            card_id=card.id,
            deck_id=card.deck_id,
            quality=quality,
            state=before.state,
            interval_before_days=before.interval_days,
            interval_days=after.interval_days,
            ease=after.ease,
            elapsed_ms=elapsed_ms,
            before=snapshot,
            reviewed_at=now,
        )
        self.study.add_log(log)
        self.uow.commit()
        logger.info(
            "Ответ user=%s card=%s оценка=%s: %s → %s, следующий показ %s",
            user.id, card.id, quality, before.state.value, after.state.value, after.due_at.isoformat(),
        )

        # шаг обучения (1–10 мин) — карточка вернётся в этой же сессии
        comes_back = after.state in LEARNING_STATES
        return ReviewOut(
            review_id=log.id,
            card_id=card.id,
            quality=quality,
            state=after.state.value,
            interval_days=after.interval_days,
            ease=after.ease,
            lapses=after.lapses,
            is_leech=after.is_leech,
            due_at=after.due_at,
            due_in_seconds=int((after.due_at - now).total_seconds()) if comes_back else None,
            again=self._study_card(card, progress, now) if comes_back else None,
        )

    def undo_last(self, user: User, review_id: int | None = None) -> StudyCardOut:
        """Отменить последний ответ: вернуть карточке состояние «как было» и удалить запись журнала."""
        self.study.lock_history(user.id)
        log = self.study.last_log(user.id, review_id)
        if review_id is not None and (log is None or log.id != review_id):
            raise Conflict("Этот ответ уже отменён или у карточки есть более новый ответ.", code="review_changed")
        if log is None or log.before is None or log.card_id is None:
            raise Conflict("Отменять нечего: последний ответ уже отменён", code="nothing_to_undo")
        card = self.cards.get(log.card_id)
        progress = self.study.get_progress(user.id, log.card_id)
        if card is None or progress is None:
            raise Conflict("Отменять нечего: карточку удалили", code="nothing_to_undo")
        self.decks.get_viewable(user, card.deck_id)

        if log.before.get("state") == CardState.NEW.value:
            # карточка была новой — убираем запись, и она снова считается новой (и в лимите новых тоже)
            self.study.delete_progress(progress)
            progress = None
        else:
            apply_state(progress, Sm2State.from_dict(log.before))
            last = log.before.get("last_reviewed_at")
            progress.last_reviewed_at = datetime.fromisoformat(last) if last else None
        self.study.delete_log(log)
        self.uow.commit()
        logger.info("Отмена ответа user=%s card=%s", user.id, card.id)
        return self._study_card(card, progress, self.clock())

    # ---------- главная «Сегодня» ----------
    def summary(self, user: User) -> StudySummaryOut:
        now = self.clock()
        tz = safe_timezone(user.timezone)
        today = local_today(now, tz)
        day_end = end_of_local_day(now, tz)
        reviews_left, new_left, answered_today = self._limits_left(user, now)

        due_by_deck = self.study.due_by_deck(user.id, day_end)
        learning_by_deck = self.study.learning_by_deck(user.id, day_end)
        own = self.deck_repo.list_owned(user.id)
        rows = {deck.id: (deck, count) for deck, count in own}
        new_by_deck = self.study.new_by_deck(user.id, list(rows))

        # чужие колоды (публичные и групповые), которые пользователь уже учит
        foreign_ids = [deck_id for deck_id in due_by_deck if deck_id not in rows]
        for deck, count in self.deck_repo.list_by_ids(foreign_ids):
            if self.decks.can_view(user, deck) or (
                not deck.is_hidden and self.deck_repo.is_shared_with_user(deck.id, user.id)
            ):
                rows[deck.id] = (deck, count)

        decks = []
        for deck_id, (deck, count) in rows.items():
            learning = learning_by_deck.get(deck_id, 0)
            # как в Anki: числа в строке колоды не больше того, что разрешают дневные лимиты;
            # изучаемые (шаги по 1–10 минут) лимитом не ограничены
            review = min(due_by_deck.get(deck_id, 0) - learning, reviews_left)
            new = min(new_by_deck.get(deck_id, 0), new_left)
            # свои колоды видны всегда (с нулями), чужие — только пока в них есть что учить
            if learning or review or new or deck.owner_id == user.id:
                decks.append(
                    DeckDue(deck=DeckOut.build(deck, count), due_count=learning + review, learn_count=learning, new_count=new)
                )
        decks.sort(key=lambda d: (-d.due_count, -d.new_count, d.deck.title.lower()))

        learning_total = sum(d.learn_count for d in decks)
        review_total = sum(d.due_count - d.learn_count for d in decks)
        active_days = {day for day, n in self.study.activity(user.id, now - timedelta(days=400), tz) if n}
        total, correct = self.study.accuracy_since(user.id, now - timedelta(days=30))
        return StudySummaryOut(
            due_today=learning_total + min(review_total, reviews_left),
            new_today=min(sum(d.new_count for d in decks), new_left),
            reviewed_today=answered_today,
            streak=compute_streak(active_days, today),
            accuracy_30d=round(correct / total, 3) if total else None,
            decks=decks[:12],
        )

    def activity(self, user: User, days: int = 182) -> ActivityOut:
        days = max(7, min(days, 400))
        now = self.clock()
        tz = safe_timezone(user.timezone)
        today = local_today(now, tz)
        start_day = today - timedelta(days=days - 1)
        counts = dict(self.study.activity(user.id, local_midnight(start_day, tz), tz))

        series = [
            ActivityDay(date=start_day + timedelta(days=i), count=counts.get(start_day + timedelta(days=i), 0))
            for i in range(days)
        ]
        active = {day.date for day in series if day.count > 0}
        return ActivityOut(
            days=series,
            streak=compute_streak(active, today),
            best_streak=longest_streak(series),
            total=sum(day.count for day in series),
            active_days=len(active),
        )

    def deck_stats(self, user: User, deck_id: uuid.UUID) -> DeckStats:
        deck = self.decks.get_viewable(user, deck_id)
        now = self.clock()
        tz = safe_timezone(user.timezone)
        today = local_today(now, tz)
        day_end = end_of_local_day(now, tz)

        breakdown = self.study.deck_breakdown(user.id, deck.id)
        reviews_total, correct = self.study.deck_accuracy(user.id, deck.id)
        until = local_midnight(today + timedelta(days=FORECAST_DAYS), tz)

        forecast = {today + timedelta(days=i): 0 for i in range(FORECAST_DAYS)}
        for day, count in self.study.deck_due_dates(user.id, deck.id, until, tz):
            forecast[max(day, today)] = forecast.get(max(day, today), 0) + count  # просроченные — на сегодня

        return DeckStats(
            total=breakdown["total"],
            new=breakdown["new"],
            learning=breakdown["learning"],
            mastered=breakdown["mastered"],
            reviews_total=reviews_total,
            accuracy=round(correct / reviews_total, 3) if reviews_total else None,
            due_today=forecast[today],
            learn_today=self.study.learning_by_deck(user.id, day_end).get(deck.id, 0),
            forecast=[ForecastDay(date=day, count=count) for day, count in sorted(forecast.items())],
        )
