import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import CardServiceDep, DeckServiceDep, StudyServiceDep, VerifiedUser
from app.api.routes import errors
from app.schemas.common import Page
from app.schemas.deck import (
    CardIn,
    CardOut,
    CardsOrder,
    CardUpdate,
    DeckCreate,
    DeckDetail,
    DeckOut,
    DeckStats,
    DeckSummary,
    DeckUpdate,
    ImportIn,
    ImportResultOut,
    TagOut,
)

router = APIRouter(prefix="/api/decks", tags=["Колоды и карточки"])
cards_router = APIRouter(prefix="/api/cards", tags=["Колоды и карточки"])


# --- статические пути объявлены раньше /{deck_id} ---
@router.get("", response_model=list[DeckSummary], summary="Мои колоды", responses=errors(401))
def my_decks(user: VerifiedUser, decks: DeckServiceDep) -> list[DeckSummary]:
    return decks.list_mine(user)


@router.post(
    "", response_model=DeckOut, status_code=status.HTTP_201_CREATED, summary="Создать колоду", responses=errors(401, 422)
)
def create_deck(data: DeckCreate, user: VerifiedUser, decks: DeckServiceDep) -> DeckOut:
    return decks.create(user, data)


@router.get("/catalog", response_model=Page[DeckOut], summary="Каталог публичных колод", responses=errors(401))
def catalog(
    user: VerifiedUser,
    decks: DeckServiceDep,
    q: Annotated[str | None, Query(max_length=100, description="Поиск по названию и описанию")] = None,
    tag: Annotated[str | None, Query(max_length=40)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> Page[DeckOut]:
    return decks.catalog(q, tag, page, size)


@router.get("/tags", response_model=list[TagOut], summary="Популярные теги каталога", responses=errors(401))
def popular_tags(user: VerifiedUser, decks: DeckServiceDep) -> list[TagOut]:
    return decks.popular_tags()


@router.get("/{deck_id}", response_model=DeckDetail, summary="Колода", responses=errors(401, 404))
def get_deck(deck_id: uuid.UUID, user: VerifiedUser, decks: DeckServiceDep) -> DeckDetail:
    return decks.detail(user, deck_id)


@router.patch("/{deck_id}", response_model=DeckOut, summary="Изменить колоду", responses=errors(401, 403, 404, 422))
def update_deck(deck_id: uuid.UUID, data: DeckUpdate, user: VerifiedUser, decks: DeckServiceDep) -> DeckOut:
    return decks.update(user, deck_id, data)


@router.delete(
    "/{deck_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить колоду", responses=errors(401, 403, 404)
)
def delete_deck(deck_id: uuid.UUID, user: VerifiedUser, decks: DeckServiceDep) -> None:
    decks.delete(user, deck_id)


@router.post(
    "/{deck_id}/copy",
    response_model=DeckOut,
    status_code=status.HTTP_201_CREATED,
    summary="Скопировать колоду себе",
    responses=errors(401, 404),
)
def copy_deck(deck_id: uuid.UUID, user: VerifiedUser, decks: DeckServiceDep) -> DeckOut:
    return decks.copy(user, deck_id)


@router.get("/{deck_id}/stats", response_model=DeckStats, summary="Статистика колоды", responses=errors(401, 404))
def deck_stats(deck_id: uuid.UUID, user: VerifiedUser, study: StudyServiceDep) -> DeckStats:
    return study.deck_stats(user, deck_id)


@router.get("/{deck_id}/cards", response_model=list[CardOut], summary="Карточки колоды", responses=errors(401, 404))
def list_cards(deck_id: uuid.UUID, user: VerifiedUser, cards: CardServiceDep) -> list[CardOut]:
    return cards.list_cards(user, deck_id)


@router.post(
    "/{deck_id}/cards",
    response_model=CardOut,
    status_code=status.HTTP_201_CREATED,
    summary="Добавить карточку",
    responses=errors(401, 403, 404, 409, 422),
)
def create_card(deck_id: uuid.UUID, data: CardIn, user: VerifiedUser, cards: CardServiceDep) -> CardOut:
    return cards.create(user, deck_id, data)


@router.put(
    "/{deck_id}/cards/order",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Изменить порядок карточек",
    responses=errors(401, 403, 404, 422),
)
def reorder_cards(deck_id: uuid.UUID, data: CardsOrder, user: VerifiedUser, cards: CardServiceDep) -> None:
    cards.reorder(user, deck_id, data.card_ids)


@router.post(
    "/{deck_id}/import",
    response_model=ImportResultOut,
    summary="Импорт карточек из текста",
    responses=errors(401, 403, 404, 409, 422),
)
def import_cards(deck_id: uuid.UUID, data: ImportIn, user: VerifiedUser, cards: CardServiceDep) -> ImportResultOut:
    """Одна строка — одна карточка: «вопрос ; ответ». С `dry_run: true` только предпросмотр."""
    return cards.import_text(user, deck_id, data)


@cards_router.get("/{card_id}", response_model=CardOut, summary="Карточка", responses=errors(401, 404))
def get_card(card_id: uuid.UUID, user: VerifiedUser, cards: CardServiceDep) -> CardOut:
    return cards.get(user, card_id)


@cards_router.patch(
    "/{card_id}", response_model=CardOut, summary="Изменить карточку", responses=errors(401, 403, 404, 422)
)
def update_card(card_id: uuid.UUID, data: CardUpdate, user: VerifiedUser, cards: CardServiceDep) -> CardOut:
    return cards.update(user, card_id, data)


@cards_router.delete(
    "/{card_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить карточку", responses=errors(401, 403, 404)
)
def delete_card(card_id: uuid.UUID, user: VerifiedUser, cards: CardServiceDep) -> None:
    cards.delete(user, card_id)
