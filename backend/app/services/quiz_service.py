import logging
import random
import uuid
from collections.abc import Callable
from datetime import datetime

from app.core.clock import utcnow
from app.core.errors import Conflict, NotFound
from app.core.quiz_builder import NotEnoughCards, QuizSourceCard, build_quiz
from app.models import QuizAttempt, QuizItem, User
from app.repositories.deck_repository import CardRepository
from app.repositories.quiz_repository import QuizRepository
from app.schemas.quiz import QuizAnswerIn, QuizDeckRef, QuizHistoryItem, QuizOut
from app.services import UnitOfWork
from app.services.deck_service import DeckService

logger = logging.getLogger(__name__)


class QuizService:
    def __init__(
        self,
        uow: UnitOfWork,
        decks: DeckService,
        cards: CardRepository,
        quizzes: QuizRepository,
        rng: random.Random | None = None,
        clock: Callable[[], datetime] = utcnow,
    ) -> None:
        self.uow = uow
        self.decks = decks
        self.cards = cards
        self.quizzes = quizzes
        self.rng = rng or random.Random()
        self.clock = clock

    def _own_attempt(self, user: User, attempt_id: uuid.UUID) -> QuizAttempt:
        attempt = self.quizzes.get(attempt_id)
        if attempt is None or attempt.user_id != user.id:
            raise NotFound("Квиз не найден")
        return attempt

    def create(self, user: User, deck_id: uuid.UUID, size: int) -> QuizOut:
        deck = self.decks.get_viewable(user, deck_id)
        sources = [QuizSourceCard(c.id, c.front, c.back) for c in self.cards.list_by_deck(deck.id)]
        try:
            questions = build_quiz(sources, size, self.rng)
        except NotEnoughCards as exc:
            logger.warning("Квиз по колоде id=%s невозможен: %s", deck.id, exc)
            raise Conflict(str(exc), code="not_enough_cards") from exc

        attempt = QuizAttempt(user_id=user.id, deck_id=deck.id, total=len(questions), created_at=self.clock())
        attempt.deck = deck
        attempt.items = [
            QuizItem(
                position=index,
                card_id=q.card_id,
                prompt=q.prompt,
                options=q.options,
                correct_index=q.correct_index,
            )
            for index, q in enumerate(questions)
        ]
        self.quizzes.add(attempt)
        self.uow.commit()
        logger.info("Создан квиз id=%s по колоде id=%s (%s вопросов)", attempt.id, deck.id, attempt.total)
        return QuizOut.build(attempt)

    def get(self, user: User, attempt_id: uuid.UUID) -> QuizOut:
        return QuizOut.build(self._own_attempt(user, attempt_id))

    def submit(self, user: User, attempt_id: uuid.UUID, answers: list[QuizAnswerIn]) -> QuizOut:
        attempt = self._own_attempt(user, attempt_id)
        if attempt.finished_at is not None:
            raise Conflict("Этот квиз уже завершён", code="quiz_finished")

        chosen = {answer.item_id: answer.chosen_index for answer in answers}
        score = 0
        for item in attempt.items:
            item.chosen_index = chosen.get(item.id)
            item.is_correct = item.chosen_index == item.correct_index
            score += int(item.is_correct)
        attempt.score = score
        attempt.finished_at = self.clock()
        self.uow.commit()
        logger.info("Квиз id=%s завершён: %s из %s", attempt.id, score, attempt.total)
        return QuizOut.build(attempt)

    def history(self, user: User, deck_id: uuid.UUID | None, limit: int = 20) -> list[QuizHistoryItem]:
        return [
            QuizHistoryItem(
                id=a.id,
                deck=QuizDeckRef(id=a.deck.id, title=a.deck.title),
                score=a.score,
                total=a.total,
                finished_at=a.finished_at,
            )
            for a in self.quizzes.list_finished(user.id, deck_id, limit)
        ]
