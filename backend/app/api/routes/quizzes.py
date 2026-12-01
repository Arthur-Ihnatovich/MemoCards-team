import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import QuizServiceDep, VerifiedUser
from app.api.routes import errors
from app.schemas.quiz import QuizCreate, QuizHistoryItem, QuizOut, QuizSubmitIn

router = APIRouter(prefix="/api/quizzes", tags=["Квизы"])


@router.post(
    "",
    response_model=QuizOut,
    status_code=status.HTTP_201_CREATED,
    summary="Начать квиз по колоде",
    responses=errors(401, 404, 409, 422),
)
def create_quiz(data: QuizCreate, user: VerifiedUser, quizzes: QuizServiceDep) -> QuizOut:
    """409 `not_enough_cards` — в колоде меньше 4 карточек с разными ответами."""
    return quizzes.create(user, data.deck_id, data.size)


@router.get("", response_model=list[QuizHistoryItem], summary="История квизов", responses=errors(401, 422))
def history(
    user: VerifiedUser,
    quizzes: QuizServiceDep,
    deck_id: Annotated[uuid.UUID | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100, description="Сколько последних квизов вернуть")] = 20,
) -> list[QuizHistoryItem]:
    return quizzes.history(user, deck_id, limit)


@router.get("/{quiz_id}", response_model=QuizOut, summary="Квиз", responses=errors(401, 404))
def get_quiz(quiz_id: uuid.UUID, user: VerifiedUser, quizzes: QuizServiceDep) -> QuizOut:
    return quizzes.get(user, quiz_id)


@router.post("/{quiz_id}/submit", response_model=QuizOut, summary="Отправить ответы", responses=errors(401, 404, 409, 422))
def submit_quiz(quiz_id: uuid.UUID, data: QuizSubmitIn, user: VerifiedUser, quizzes: QuizServiceDep) -> QuizOut:
    """Возвращает результат с правильными ответами."""
    return quizzes.submit(user, quiz_id, data.answers)
