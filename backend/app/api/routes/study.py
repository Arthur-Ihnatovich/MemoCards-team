import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import StudyServiceDep, VerifiedUser
from app.api.routes import errors
from app.schemas.study import ActivityOut, ReviewIn, ReviewOut, StudyCardOut, StudyQueueOut, StudySummaryOut

router = APIRouter(prefix="/api/study", tags=["Обучение"])


@router.get("/summary", response_model=StudySummaryOut, summary="Сводка на сегодня", responses=errors(401))
def summary(user: VerifiedUser, study: StudyServiceDep) -> StudySummaryOut:
    return study.summary(user)


@router.get("/activity", response_model=ActivityOut, summary="Активность по дням (тепловая карта)", responses=errors(401))
def activity(
    user: VerifiedUser, study: StudyServiceDep, days: Annotated[int, Query(ge=7, le=400)] = 182
) -> ActivityOut:
    return study.activity(user, days)


@router.get(
    "/decks/{deck_id}/queue", response_model=StudyQueueOut, summary="Очередь карточек для повторения", responses=errors(401, 404)
)
def queue(
    deck_id: uuid.UUID, user: VerifiedUser, study: StudyServiceDep, limit: Annotated[int, Query(ge=1, le=200)] = 50
) -> StudyQueueOut:
    """Сначала изучаемые (шаги обучения, на 20 минут вперёд), затем выученные, которым пора
    повториться сегодня, затем новые — с учётом дневных лимитов. `limit` ограничивает
    изучаемые и повторения вместе; новые добавляются в оставшееся место."""
    return study.queue(user, deck_id, limit)


@router.post("/reviews", response_model=ReviewOut, summary="Ответ на карточку", responses=errors(401, 404, 422))
def review(data: ReviewIn, user: VerifiedUser, study: StudyServiceDep) -> ReviewOut:
    """Оценка от 0 до 5: «Не помню» / «Снова» = 1, «Трудно» = 3, «Хорошо» / «Помню» = 4, «Легко» = 5.

    Алгоритм — SM-2 с шагами обучения, как в Anki (app/core/sm2.py). Если карточка осталась
    на шаге обучения, `due_in_seconds` и `again` говорят, когда и как показать её снова в этой сессии."""
    return study.review(user, data.card_id, data.quality, data.elapsed_ms)


@router.post(
    "/reviews/undo", response_model=StudyCardOut, summary="Отменить ответ на карточку", responses=errors(401, 404, 409, 422)
)
def undo_review(
    user: VerifiedUser, study: StudyServiceDep, review_id: Annotated[int | None, Query(gt=0)] = None
) -> StudyCardOut:
    """Передайте `review_id` из POST /reviews, чтобы отменить этот ответ.
    Если его уже отменили или позже ответили на ту же карточку, вернётся 409 `review_changed`.
    Без параметра отменяется последний ответ пользователя во всех колодах (409 `nothing_to_undo`, если его нет)."""
    return study.undo_last(user, review_id)
