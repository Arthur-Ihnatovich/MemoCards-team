import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import AdminServiceDep, AdminUser, require_admin
from app.api.routes import errors
from app.models import UserRole, UserStatus
from app.schemas.admin import AdminStats, DeckModerationIn, ModerationActionOut
from app.schemas.common import Page
from app.schemas.deck import DeckOut
from app.schemas.user import AdminUserOut, AdminUserUpdate

router = APIRouter(
    prefix="/api/admin",
    tags=["Администрирование"],
    dependencies=[Depends(require_admin)],
    responses=errors(401, 403),
)


@router.get("/stats", response_model=AdminStats, summary="Статистика системы")
def stats(admin: AdminServiceDep) -> AdminStats:
    return admin.stats()


@router.get("/users", response_model=Page[AdminUserOut], summary="Пользователи")
def users(
    admin: AdminServiceDep,
    q: Annotated[str | None, Query(max_length=100)] = None,
    user_status: Annotated[UserStatus | None, Query(alias="status")] = None,
    role: Annotated[UserRole | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Page[AdminUserOut]:
    return admin.list_users(q, user_status, role, page, size)


@router.patch("/users/{user_id}", response_model=AdminUserOut, summary="Заблокировать, разблокировать, сменить роль",
              responses=errors(404, 409, 422))
def update_user(user_id: uuid.UUID, data: AdminUserUpdate, current: AdminUser, admin: AdminServiceDep) -> AdminUserOut:
    return admin.update_user(current, user_id, data)


@router.get("/decks", response_model=Page[DeckOut], summary="Публичные и скрытые колоды")
def decks(
    admin: AdminServiceDep,
    q: Annotated[str | None, Query(max_length=100)] = None,
    hidden: Annotated[bool | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Page[DeckOut]:
    return admin.list_decks(q, hidden, page, size)


@router.patch("/decks/{deck_id}", response_model=DeckOut, summary="Скрыть или открыть колоду", responses=errors(404))
def moderate_deck(deck_id: uuid.UUID, data: DeckModerationIn, current: AdminUser, admin: AdminServiceDep) -> DeckOut:
    return admin.moderate_deck(current, deck_id, data)


@router.delete("/decks/{deck_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить колоду", responses=errors(404))
def delete_deck(
    deck_id: uuid.UUID, current: AdminUser, admin: AdminServiceDep, reason: Annotated[str, Query(max_length=500)] = ""
) -> None:
    admin.delete_deck(current, deck_id, reason)


@router.delete("/cards/{card_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить карточку", responses=errors(404))
def delete_card(
    card_id: uuid.UUID, current: AdminUser, admin: AdminServiceDep, reason: Annotated[str, Query(max_length=500)] = ""
) -> None:
    admin.delete_card(current, card_id, reason)


@router.get(
    "/actions", response_model=Page[ModerationActionOut], summary="Журнал действий администраторов", responses=errors(422)
)
def actions(
    admin: AdminServiceDep,
    page: Annotated[int, Query(ge=1)] = 1,
    size: Annotated[int, Query(ge=1, le=100)] = 50,
) -> Page[ModerationActionOut]:
    return admin.actions(page, size)
