import logging
import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import Card, Deck, DeckVisibility, GroupDeck, GroupMember, Tag
from app.repositories import like_pattern

logger = logging.getLogger(__name__)


def _card_counts_subquery():
    return select(Card.deck_id, func.count(Card.id).label("n")).group_by(Card.deck_id).subquery()


class DeckRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, deck_id: uuid.UUID) -> Deck | None:
        logger.debug("SELECT deck id=%s", deck_id)
        return self.session.get(Deck, deck_id)

    def add(self, deck: Deck) -> Deck:
        self.session.add(deck)
        self.session.flush()
        logger.debug("INSERT deck id=%s", deck.id)
        return deck

    def delete(self, deck: Deck) -> None:
        self.session.delete(deck)
        self.session.flush()
        logger.debug("DELETE deck id=%s", deck.id)

    def _with_counts(self, *conditions, order_by=None, offset: int = 0, limit: int | None = None):
        counts = _card_counts_subquery()
        stmt = (
            select(Deck, func.coalesce(counts.c.n, 0))
            .outerjoin(counts, counts.c.deck_id == Deck.id)
            .where(*conditions)
            .order_by(*(order_by or [Deck.updated_at.desc()]))
            .offset(offset)
        )
        if limit is not None:
            stmt = stmt.limit(limit)
        return [(deck, int(n)) for deck, n in self.session.execute(stmt).unique().all()]

    def list_owned(self, owner_id: uuid.UUID) -> list[tuple[Deck, int]]:
        logger.debug("SELECT decks owner=%s", owner_id)
        return self._with_counts(Deck.owner_id == owner_id)

    def list_by_ids(self, deck_ids: list[uuid.UUID]) -> list[tuple[Deck, int]]:
        if not deck_ids:
            return []
        return self._with_counts(Deck.id.in_(deck_ids))

    def catalog(
        self, *, query: str | None, tag: str | None, offset: int, limit: int
    ) -> tuple[list[tuple[Deck, int]], int]:
        conditions = [Deck.visibility == DeckVisibility.PUBLIC, Deck.is_hidden.is_(False)]
        if query:
            pattern = like_pattern(query.strip())
            conditions.append(
                or_(Deck.title.ilike(pattern, escape="\\"), Deck.description.ilike(pattern, escape="\\"))
            )
        if tag:
            conditions.append(Deck.tags.any(Tag.name == tag.strip().lower()))
        total = self.session.scalar(select(func.count(Deck.id)).where(*conditions)) or 0
        logger.debug("SELECT catalog q=%r tag=%r: %s", query, tag, total)
        return self._with_counts(*conditions, offset=offset, limit=limit), total

    def admin_search(
        self, *, query: str | None, hidden: bool | None, offset: int, limit: int
    ) -> tuple[list[tuple[Deck, int]], int]:
        """Колоды для модерации: все публичные и все скрытые модератором."""
        conditions = [or_(Deck.visibility == DeckVisibility.PUBLIC, Deck.is_hidden.is_(True))]
        if query:
            pattern = like_pattern(query.strip())
            conditions.append(Deck.title.ilike(pattern, escape="\\"))
        if hidden is not None:
            conditions.append(Deck.is_hidden.is_(hidden))
        total = self.session.scalar(select(func.count(Deck.id)).where(*conditions)) or 0
        return self._with_counts(*conditions, offset=offset, limit=limit), total

    def is_shared_with_user(self, deck_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        """Есть ли колода в какой-нибудь группе, где состоит пользователь."""
        stmt = (
            select(GroupDeck.deck_id)
            .join(GroupMember, GroupMember.group_id == GroupDeck.group_id)
            .where(GroupDeck.deck_id == deck_id, GroupMember.user_id == user_id)
            .limit(1)
        )
        return self.session.scalar(stmt) is not None

    def get_or_create_tags(self, names: list[str]) -> list[Tag]:
        if not names:
            return []
        existing = {t.name: t for t in self.session.scalars(select(Tag).where(Tag.name.in_(names))).all()}
        tags = []
        for name in names:
            tag = existing.get(name)
            if tag is None:
                tag = Tag(name=name)
                self.session.add(tag)
                existing[name] = tag
            tags.append(tag)
        self.session.flush()
        return tags

    def popular_tags(self, limit: int = 20) -> list[tuple[str, int]]:
        from app.models import deck_tags

        stmt = (
            select(Tag.name, func.count(deck_tags.c.deck_id).label("n"))
            .join(deck_tags, deck_tags.c.tag_id == Tag.id)
            .join(Deck, Deck.id == deck_tags.c.deck_id)
            .where(Deck.visibility == DeckVisibility.PUBLIC, Deck.is_hidden.is_(False))
            .group_by(Tag.name)
            .order_by(func.count(deck_tags.c.deck_id).desc(), Tag.name)
            .limit(limit)
        )
        return [(name, int(n)) for name, n in self.session.execute(stmt).all()]

    def count(self, *conditions) -> int:
        return self.session.scalar(select(func.count(Deck.id)).where(*conditions)) or 0


class CardRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, card_id: uuid.UUID) -> Card | None:
        logger.debug("SELECT card id=%s", card_id)
        return self.session.get(Card, card_id)

    def list_by_deck(self, deck_id: uuid.UUID) -> list[Card]:
        logger.debug("SELECT cards deck=%s", deck_id)
        stmt = select(Card).where(Card.deck_id == deck_id).order_by(Card.position, Card.created_at)
        return list(self.session.scalars(stmt).all())

    def add_all(self, cards: list[Card]) -> list[Card]:
        self.session.add_all(cards)
        self.session.flush()
        logger.debug("INSERT cards: %s шт.", len(cards))
        return cards

    def delete(self, card: Card) -> None:
        self.session.delete(card)
        self.session.flush()
        logger.debug("DELETE card id=%s", card.id)

    def next_position(self, deck_id: uuid.UUID) -> int:
        current = self.session.scalar(select(func.max(Card.position)).where(Card.deck_id == deck_id))
        return 0 if current is None else current + 1

    def count(self, *conditions) -> int:
        return self.session.scalar(select(func.count(Card.id)).where(*conditions)) or 0
