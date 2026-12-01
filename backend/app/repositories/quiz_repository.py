import logging
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import QuizAttempt

logger = logging.getLogger(__name__)


class QuizRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, attempt: QuizAttempt) -> QuizAttempt:
        self.session.add(attempt)
        self.session.flush()
        logger.debug("INSERT quiz_attempt id=%s (%s вопросов)", attempt.id, attempt.total)
        return attempt

    def get(self, attempt_id: uuid.UUID) -> QuizAttempt | None:
        return self.session.get(QuizAttempt, attempt_id)

    def list_finished(self, user_id: uuid.UUID, deck_id: uuid.UUID | None, limit: int) -> list[QuizAttempt]:
        stmt = select(QuizAttempt).where(QuizAttempt.user_id == user_id, QuizAttempt.finished_at.is_not(None))
        if deck_id is not None:
            stmt = stmt.where(QuizAttempt.deck_id == deck_id)
        stmt = stmt.order_by(QuizAttempt.finished_at.desc()).limit(limit)
        return list(self.session.scalars(stmt).unique().all())
