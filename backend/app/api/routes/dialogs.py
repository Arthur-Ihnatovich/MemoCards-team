"""Личные сообщения (задание 6/4). Сами сообщения можно отправлять и через WebSocket — см. app/realtime."""
import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import DirectServiceDep, VerifiedUser
from app.api.routes import errors
from app.schemas.chat import DialogOut, DialogPeer, MessageIn, MessageOut, MessagePage

router = APIRouter(prefix="/api/dialogs", tags=["Личные сообщения"])


@router.get("", response_model=list[DialogOut], summary="Мои переписки", responses=errors(401, 403))
def my_dialogs(user: VerifiedUser, direct: DirectServiceDep) -> list[DialogOut]:
    """Свежие переписки сверху, у каждой — последнее сообщение и число непрочитанных.
    «Поддержка» есть в списке всегда, даже если вы ей ещё не писали."""
    return direct.dialogs(user)


@router.get("/contacts", response_model=list[DialogPeer], summary="Кому можно написать", responses=errors(401, 403))
def contacts(
    user: VerifiedUser,
    direct: DirectServiceDep,
    q: Annotated[str | None, Query(max_length=60, description="Часть имени")] = None,
) -> list[DialogPeer]:
    """«Поддержка» и люди из ваших учебных групп."""
    return direct.contacts(user, q)


@router.get("/{peer_id}", response_model=DialogPeer, summary="Собеседник", responses=errors(401, 403, 404))
def peer(peer_id: uuid.UUID, user: VerifiedUser, direct: DirectServiceDep) -> DialogPeer:
    """Имя, аватарка, онлайн ли он и можно ли ему писать."""
    return direct.peer(user, peer_id)


@router.get(
    "/{peer_id}/messages", response_model=MessagePage, summary="История переписки", responses=errors(401, 403, 404, 422)
)
def history(
    peer_id: uuid.UUID,
    user: VerifiedUser,
    direct: DirectServiceDep,
    before: Annotated[datetime | None, Query(description="Время первого уже загруженного сообщения")] = None,
    before_id: Annotated[uuid.UUID | None, Query(description="Его id — на случай одинакового времени")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> MessagePage:
    return direct.history(user, peer_id, before, limit, before_id)


@router.post(
    "/{peer_id}/messages",
    response_model=MessageOut,
    status_code=status.HTTP_201_CREATED,
    summary="Написать личное сообщение",
    responses=errors(401, 403, 404, 422, 429),
)
def send(peer_id: uuid.UUID, data: MessageIn, user: VerifiedUser, direct: DirectServiceDep) -> MessageOut:
    """Получатель онлайн — сообщение придёт ему сразу (событие `direct_message` по WebSocket).
    Офлайн — увидит его при следующем входе: в списке переписок будет счётчик непрочитанного.
    403 `cannot_write` — с этим человеком у вас нет общей группы."""
    return direct.post(user, peer_id, data)


@router.post(
    "/{peer_id}/read",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Отметить переписку прочитанной",
    responses=errors(401, 403, 404),
)
def mark_read(peer_id: uuid.UUID, user: VerifiedUser, direct: DirectServiceDep) -> None:
    """Собеседнику придёт `direct_read`: у его сообщений появится отметка «прочитано»."""
    direct.mark_read(user, peer_id)
