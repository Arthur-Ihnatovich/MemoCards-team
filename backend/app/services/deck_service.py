import logging
import uuid
from collections.abc import Callable
from datetime import datetime

from app.core.clock import utcnow
from app.core.errors import Conflict, Forbidden, NotFound, ValidationFailed
from app.core.study_math import end_of_local_day, safe_timezone
from app.core.i18n import translate
from app.core.text_import import SEPARATOR_LABELS, parse_import_text
from app.models import Card, Deck, DeckVisibility, User
from app.repositories.deck_repository import CardRepository, DeckRepository
from app.repositories.study_repository import StudyRepository
from app.schemas.common import Page
from app.schemas.deck import (
    CardIn,
    CardOut,
    CardUpdate,
    DeckCreate,
    DeckDetail,
    DeckOut,
    DeckSummary,
    DeckUpdate,
    ImportIn,
    ImportItemOut,
    ImportProblemOut,
    ImportResultOut,
    TagOut,
)
from app.services import UnitOfWork

logger = logging.getLogger(__name__)

MAX_CARDS_PER_DECK = 2000


class DeckService:
    def __init__(
        self,
        uow: UnitOfWork,
        decks: DeckRepository,
        cards: CardRepository,
        study: StudyRepository,
        clock: Callable[[], datetime] = utcnow,
    ) -> None:
        self.uow = uow
        self.decks = decks
        self.cards = cards
        self.study = study
        self.clock = clock

    # ---------- права доступа: все правила в одном месте ----------
    @staticmethod
    def can_view(user: User, deck: Deck, shared_with_user: bool = False) -> bool:
        """Смотреть и учить колоду можно, если ты автор, админ, колода публичная
        или ей поделились в твоей группе. Скрытую модератором — только автор и админ."""
        if user.is_admin or deck.owner_id == user.id:
            return True
        if deck.is_hidden:
            return False
        return deck.visibility == DeckVisibility.PUBLIC or shared_with_user

    @staticmethod
    def can_edit(user: User, deck: Deck) -> bool:
        """Менять колоду может только автор (админ — через модерацию)."""
        return deck.owner_id == user.id

    def get_viewable(self, user: User, deck_id: uuid.UUID) -> Deck:
        deck = self.decks.get(deck_id)
        if deck is None:
            raise NotFound("Колода не найдена")
        if self.can_view(user, deck):
            return deck
        if not deck.is_hidden and self.can_view(user, deck, self.decks.is_shared_with_user(deck.id, user.id)):
            return deck
        # не сообщаем, что чужая приватная колода существует
        logger.warning("Нет доступа к колоде id=%s для user=%s", deck_id, user.id)
        raise NotFound("Колода не найдена")

    def get_editable(self, user: User, deck_id: uuid.UUID) -> Deck:
        deck = self.get_viewable(user, deck_id)
        if not self.can_edit(user, deck):
            logger.warning("Попытка изменить чужую колоду id=%s user=%s", deck_id, user.id)
            raise Forbidden("Изменять колоду может только её автор")
        return deck

    def card_count(self, deck_id: uuid.UUID) -> int:
        return self.cards.count(Card.deck_id == deck_id)

    # ---------- колоды ----------
    def list_mine(self, user: User) -> list[DeckSummary]:
        rows = self.decks.list_owned(user.id)
        # «ждут сегодня» — до конца дня пользователя, как на главной и в обзоре колоды
        day_end = end_of_local_day(self.clock(), safe_timezone(user.timezone))
        due = self.study.due_by_deck(user.id, day_end)
        learning = self.study.learning_by_deck(user.id, day_end)
        new = self.study.new_by_deck(user.id, [deck.id for deck, _ in rows])
        return [
            DeckSummary.build(
                deck,
                count,
                due_count=due.get(deck.id, 0),
                learn_count=learning.get(deck.id, 0),
                new_count=new.get(deck.id, 0),
            )
            for deck, count in rows
        ]

    def detail(self, user: User, deck_id: uuid.UUID) -> DeckDetail:
        deck = self.get_viewable(user, deck_id)
        return DeckDetail.build(
            deck,
            self.card_count(deck.id),
            is_owner=deck.owner_id == user.id,
            can_edit=self.can_edit(user, deck),
        )

    def create(self, user: User, data: DeckCreate) -> DeckOut:
        deck = Deck(
            owner=user,
            title=data.title,
            description=data.description,
            visibility=data.visibility,
        )
        deck.tags = self.decks.get_or_create_tags(data.tags)
        self.decks.add(deck)
        self.uow.commit()
        logger.info("Создана колода id=%s пользователем id=%s", deck.id, user.id)
        return DeckOut.build(deck, 0)

    def update(self, user: User, deck_id: uuid.UUID, data: DeckUpdate) -> DeckOut:
        deck = self.get_editable(user, deck_id)
        changes = data.model_dump(exclude_unset=True, exclude_none=True)
        for field in ("title", "description", "visibility"):
            if field in changes:
                setattr(deck, field, changes[field])
        if data.tags is not None:
            deck.tags = self.decks.get_or_create_tags(data.tags)
        deck.updated_at = self.clock()
        self.uow.commit()
        logger.info("Изменена колода id=%s: %s", deck.id, ", ".join(changes))
        return DeckOut.build(deck, self.card_count(deck.id))

    def delete(self, user: User, deck_id: uuid.UUID) -> None:
        deck = self.get_editable(user, deck_id)
        self.decks.delete(deck)
        self.uow.commit()
        logger.info("Удалена колода id=%s пользователем id=%s", deck_id, user.id)

    def catalog(self, query: str | None, tag: str | None, page: int, size: int) -> Page[DeckOut]:
        rows, total = self.decks.catalog(query=query, tag=tag, offset=(page - 1) * size, limit=size)
        return Page[DeckOut](
            items=[DeckOut.build(deck, count) for deck, count in rows], total=total, page=page, size=size
        )

    def popular_tags(self, limit: int = 20) -> list[TagOut]:
        return [TagOut(name=name, count=count) for name, count in self.decks.popular_tags(limit)]

    def copy(self, user: User, deck_id: uuid.UUID) -> DeckOut:
        """Скопировать колоду себе (из каталога или группы), чтобы её можно было менять."""
        source = self.get_viewable(user, deck_id)
        cards = self.cards.list_by_deck(source.id)
        # своя колода копируется с пометкой «(копия)» на языке интерфейса — так их не перепутать
        title = source.title if source.owner_id != user.id else f"{source.title} ({translate('копия')})"
        copy = Deck(
            owner=user,
            title=title[:120],
            description=source.description,
            visibility=DeckVisibility.PRIVATE,
            source_deck_id=source.id,
        )
        copy.tags = list(source.tags)
        self.decks.add(copy)
        self.cards.add_all(
            [Card(deck_id=copy.id, front=c.front, back=c.back, position=i) for i, c in enumerate(cards)]
        )
        self.uow.commit()
        logger.info("Колода id=%s скопирована в id=%s (%s карточек)", source.id, copy.id, len(cards))
        return DeckOut.build(copy, len(cards))


class CardService:
    def __init__(
        self,
        uow: UnitOfWork,
        decks: DeckService,
        cards: CardRepository,
        clock: Callable[[], datetime] = utcnow,
    ) -> None:
        self.uow = uow
        self.decks = decks
        self.cards = cards
        self.clock = clock

    def _ensure_capacity(self, deck_id: uuid.UUID, adding: int) -> None:
        if self.decks.card_count(deck_id) + adding > MAX_CARDS_PER_DECK:
            raise Conflict(f"В колоде может быть не больше {MAX_CARDS_PER_DECK} карточек", code="deck_full")

    def _editable_card(self, user: User, card_id: uuid.UUID) -> Card:
        card = self.cards.get(card_id)
        if card is None:
            raise NotFound("Карточка не найдена")
        self.decks.get_editable(user, card.deck_id)
        return card

    def list_cards(self, user: User, deck_id: uuid.UUID) -> list[CardOut]:
        deck = self.decks.get_viewable(user, deck_id)
        return [CardOut.build(card) for card in self.cards.list_by_deck(deck.id)]

    def get(self, user: User, card_id: uuid.UUID) -> CardOut:
        """Одна карточка — для редактора, чтобы не грузить всю колоду ради одной карточки."""
        card = self.cards.get(card_id)
        if card is None:
            raise NotFound("Карточка не найдена")
        self.decks.get_viewable(user, card.deck_id)
        return CardOut.build(card)

    def create(self, user: User, deck_id: uuid.UUID, data: CardIn) -> CardOut:
        deck = self.decks.get_editable(user, deck_id)
        self._ensure_capacity(deck.id, 1)
        card = Card(deck_id=deck.id, front=data.front, back=data.back, position=self.cards.next_position(deck.id))
        self.cards.add_all([card])
        deck.updated_at = self.clock()
        self.uow.commit()
        logger.info("Добавлена карточка id=%s в колоду id=%s", card.id, deck.id)
        return CardOut.build(card)

    def update(self, user: User, card_id: uuid.UUID, data: CardUpdate) -> CardOut:
        card = self._editable_card(user, card_id)
        changes = data.model_dump(exclude_unset=True, exclude_none=True)
        for field, value in changes.items():
            setattr(card, field, value)
        now = self.clock()
        card.updated_at = now
        card.deck.updated_at = now
        self.uow.commit()
        logger.info("Изменена карточка id=%s", card.id)
        return CardOut.build(card)

    def delete(self, user: User, card_id: uuid.UUID) -> None:
        card = self._editable_card(user, card_id)
        deck = card.deck
        self.cards.delete(card)
        deck.updated_at = self.clock()
        self.uow.commit()
        logger.info("Удалена карточка id=%s из колоды id=%s", card_id, deck.id)

    def reorder(self, user: User, deck_id: uuid.UUID, card_ids: list[uuid.UUID]) -> None:
        deck = self.decks.get_editable(user, deck_id)
        cards = {card.id: card for card in self.cards.list_by_deck(deck.id)}
        if len(card_ids) != len(cards) or set(card_ids) != set(cards):
            raise ValidationFailed(
                "Список карточек не совпадает с колодой", fields={"card_ids": "Передайте все карточки колоды"}
            )
        for position, card_id in enumerate(card_ids):
            cards[card_id].position = position
        self.uow.commit()

    def import_text(self, user: User, deck_id: uuid.UUID, data: ImportIn) -> ImportResultOut:
        """Импорт из текста. С dry_run=True только показывает, что получится."""
        deck = self.decks.get_editable(user, deck_id)
        parsed = parse_import_text(data.text, data.separator)
        created = 0
        if not data.dry_run and parsed.items:
            self._ensure_capacity(deck.id, len(parsed.items))
            start = self.cards.next_position(deck.id)
            self.cards.add_all(
                [
                    Card(deck_id=deck.id, front=item.front, back=item.back, position=start + offset)
                    for offset, item in enumerate(parsed.items)
                ]
            )
            deck.updated_at = self.clock()
            self.uow.commit()
            created = len(parsed.items)
            logger.info("Импортировано %s карточек в колоду id=%s", created, deck.id)
        return ImportResultOut(
            separator=parsed.separator,
            separator_label=translate(SEPARATOR_LABELS.get(parsed.separator or "")),
            items=[ImportItemOut(line=i.line, front=i.front, back=i.back) for i in parsed.items],
            errors=[ImportProblemOut(line=e.line, text=e.text, message=translate(e.message)) for e in parsed.errors],
            created=created,
        )
