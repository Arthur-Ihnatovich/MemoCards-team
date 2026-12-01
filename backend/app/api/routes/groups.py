import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import ChatServiceDep, GroupServiceDep, VerifiedUser
from app.api.routes import errors
from app.schemas.chat import MessageIn, MessageOut, MessagePage
from app.schemas.group import (
    GroupCreate,
    GroupDeckOut,
    GroupDetail,
    GroupPreview,
    GroupSummary,
    GroupUpdate,
    InviteCodeOut,
    JoinIn,
    ShareDeckIn,
)

router = APIRouter(prefix="/api/groups", tags=["Учебные группы и чат"])
messages_router = APIRouter(prefix="/api/messages", tags=["Учебные группы и чат"])


@router.get("", response_model=list[GroupSummary], summary="Мои группы", responses=errors(401))
def my_groups(user: VerifiedUser, groups: GroupServiceDep) -> list[GroupSummary]:
    return groups.list_mine(user)


@router.post(
    "", response_model=GroupDetail, status_code=status.HTTP_201_CREATED, summary="Создать группу", responses=errors(401, 422)
)
def create_group(data: GroupCreate, user: VerifiedUser, groups: GroupServiceDep) -> GroupDetail:
    return groups.create(user, data)


@router.get("/invite/{code}", response_model=GroupPreview, summary="Группа по коду приглашения", responses=errors(401, 404))
def preview_invite(code: str, user: VerifiedUser, groups: GroupServiceDep) -> GroupPreview:
    return groups.preview(user, code)


@router.post("/join", response_model=GroupDetail, summary="Вступить по коду", responses=errors(401, 404, 409))
def join_group(data: JoinIn, user: VerifiedUser, groups: GroupServiceDep) -> GroupDetail:
    return groups.join(user, data.code)


@router.get("/{group_id}", response_model=GroupDetail, summary="Группа: участники и колоды", responses=errors(401, 404))
def get_group(group_id: uuid.UUID, user: VerifiedUser, groups: GroupServiceDep) -> GroupDetail:
    return groups.detail(user, group_id)


@router.patch("/{group_id}", response_model=GroupDetail, summary="Изменить группу", responses=errors(401, 403, 404, 422))
def update_group(group_id: uuid.UUID, data: GroupUpdate, user: VerifiedUser, groups: GroupServiceDep) -> GroupDetail:
    return groups.update(user, group_id, data)


@router.delete(
    "/{group_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить группу", responses=errors(401, 403, 404)
)
def delete_group(group_id: uuid.UUID, user: VerifiedUser, groups: GroupServiceDep) -> None:
    groups.delete(user, group_id)


@router.post(
    "/{group_id}/leave", status_code=status.HTTP_204_NO_CONTENT, summary="Выйти из группы", responses=errors(401, 404, 409)
)
def leave_group(group_id: uuid.UUID, user: VerifiedUser, groups: GroupServiceDep) -> None:
    groups.leave(user, group_id)


@router.delete(
    "/{group_id}/members/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Исключить участника",
    responses=errors(401, 403, 404, 409),
)
def remove_member(group_id: uuid.UUID, user_id: uuid.UUID, user: VerifiedUser, groups: GroupServiceDep) -> None:
    groups.remove_member(user, group_id, user_id)


@router.post(
    "/{group_id}/invite-code", response_model=InviteCodeOut, summary="Перевыпустить код приглашения", responses=errors(401, 403, 404)
)
def regenerate_code(group_id: uuid.UUID, user: VerifiedUser, groups: GroupServiceDep) -> InviteCodeOut:
    return groups.regenerate_code(user, group_id)


@router.post(
    "/{group_id}/decks",
    response_model=GroupDeckOut,
    status_code=status.HTTP_201_CREATED,
    summary="Поделиться колодой с группой",
    responses=errors(401, 403, 404, 409),
)
def share_deck(group_id: uuid.UUID, data: ShareDeckIn, user: VerifiedUser, groups: GroupServiceDep) -> GroupDeckOut:
    return groups.share_deck(user, group_id, data.deck_id)


@router.delete(
    "/{group_id}/decks/{deck_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Убрать колоду из группы",
    responses=errors(401, 403, 404),
)
def unshare_deck(group_id: uuid.UUID, deck_id: uuid.UUID, user: VerifiedUser, groups: GroupServiceDep) -> None:
    groups.unshare_deck(user, group_id, deck_id)


@router.get("/{group_id}/messages", response_model=MessagePage, summary="История чата", responses=errors(401, 404, 422))
def history(
    group_id: uuid.UUID,
    user: VerifiedUser,
    chat: ChatServiceDep,
    before: Annotated[datetime | None, Query(description="Время первого уже загруженного сообщения")] = None,
    before_id: Annotated[uuid.UUID | None, Query(description="Его id — на случай одинакового времени")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> MessagePage:
    """Последние сообщения группы. Чтобы подгрузить более ранние, передайте `before` и `before_id`
    первого (самого старого) из уже загруженных сообщений."""
    return chat.history(user, group_id, before, limit, before_id)


@router.post(
    "/{group_id}/messages",
    response_model=MessageOut,
    status_code=status.HTTP_201_CREATED,
    summary="Отправить сообщение (без WebSocket)",
    responses=errors(401, 403, 404, 422, 429),
)
def post_message(group_id: uuid.UUID, data: MessageIn, user: VerifiedUser, chat: ChatServiceDep) -> MessageOut:
    """Обычно сообщения отправляются через WebSocket `/ws`; этот метод — запасной путь.
    Сообщение в любом случае рассылается всем участникам группы онлайн."""
    return chat.post(user, group_id, data)


@router.post(
    "/{group_id}/read", status_code=status.HTTP_204_NO_CONTENT, summary="Отметить чат прочитанным", responses=errors(401, 404)
)
def mark_read(group_id: uuid.UUID, user: VerifiedUser, groups: GroupServiceDep) -> None:
    groups.mark_read(user, group_id)


@messages_router.delete(
    "/{message_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить сообщение", responses=errors(401, 403, 404)
)
def delete_message(message_id: uuid.UUID, user: VerifiedUser, chat: ChatServiceDep) -> None:
    chat.delete(user, message_id)
