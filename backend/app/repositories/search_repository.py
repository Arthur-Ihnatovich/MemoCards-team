"""Полнотекстовый поиск по колодам, карточкам и сообщениям (задание 7/3).

Как ищет PostgreSQL:
- search_vector — «слова» текста, приведённые к основе (столбец считает сама база, миграция 0006);
- запрос превращается в tsquery: каждое слово ищется по началу («произв:*» найдёт «производная»),
  все слова должны встретиться (И);
- ts_rank — насколько хорошо строка подходит (для сортировки «по релевантности»);
- ts_headline — фрагмент текста, где найденные слова отмечены (их подсвечивает клиент).

Три источника (колоды, карточки, сообщения) объединяются UNION ALL в один список,
поэтому сортировка и страницы общие для всех типов.

Ищется только то, что человек и так может открыть: свои колоды, публичные, колоды его групп
(то же правило, что DeckService.can_view, но записанное на SQL, чтобы фильтровать в базе),
сообщения его групп и его личная переписка.
"""
import logging
import re
import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import Float, String, Uuid, and_, case, cast, func, literal, null, or_, select, union_all
from sqlalchemy.orm import Session, aliased

from app.models import Card, ChatMessage, Deck, DeckVisibility, GroupDeck, GroupMember, MessageKind, StudyGroup, Tag, User
from app.models.deck import deck_tags
from app.repositories import like_pattern

logger = logging.getLogger(__name__)

CONFIG = "russian"
MAX_WORDS = 8
# найденные слова в фрагменте обрамляются невидимыми символами STX и ETX: в обычном тексте их не бывает
MARK_START = "\x02"
MARK_END = "\x03"
HEADLINE_OPTIONS = (
    f'StartSel="{MARK_START}", StopSel="{MARK_END}", MaxWords=24, MinWords=10, ShortWord=2, '
    'MaxFragments=2, FragmentDelimiter=" … "'
)
KINDS = ("deck", "card", "message")


def tsquery_text(query: str) -> str | None:
    """«Производные синуса» → «производные:* & синуса:*». Только буквы и цифры: спецсимволы tsquery не попадут."""
    words = re.findall(r"\w+", query.lower())[:MAX_WORDS]
    return " & ".join(f"{word}:*" for word in words) or None


@dataclass(frozen=True)
class SearchFilters:
    kinds: tuple[str, ...] = KINDS  # что искать: колоды, карточки, сообщения
    author: str | None = None       # часть имени автора колоды или сообщения
    tag: str | None = None          # тег колоды («категория»)
    date_from: date | None = None   # дата изменения колоды/карточки или отправки сообщения
    date_to: date | None = None
    sort: str = "relevance"         # relevance | newest | oldest | title


class SearchRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    # ---------- кто что видит ----------
    @staticmethod
    def _visible_decks(user_id: uuid.UUID):
        """Свои колоды; публичные; колоды, которыми поделились в моих группах. Скрытые модератором — только свои."""
        shared = (
            select(GroupDeck.deck_id)
            .join(GroupMember, GroupMember.group_id == GroupDeck.group_id)
            .where(GroupMember.user_id == user_id)
        )
        return or_(
            Deck.owner_id == user_id,
            and_(Deck.is_hidden.is_(False), or_(Deck.visibility == DeckVisibility.PUBLIC, Deck.id.in_(shared))),
        )

    @staticmethod
    def _date_range(column, filters: SearchFilters):
        conditions = []
        if filters.date_from:
            conditions.append(column >= datetime.combine(filters.date_from, time.min, tzinfo=timezone.utc))
        if filters.date_to:
            # «по 17 ноября» включает весь этот день
            conditions.append(column < datetime.combine(filters.date_to + timedelta(days=1), time.min, tzinfo=timezone.utc))
        return conditions

    @staticmethod
    def _tag_condition(deck_id_column, tag: str):
        tagged = select(deck_tags.c.deck_id).join(Tag, Tag.id == deck_tags.c.tag_id).where(Tag.name == tag.lower())
        return deck_id_column.in_(tagged)

    # ---------- три источника ----------
    def _decks(self, user_id, tsq, filters: SearchFilters):
        owner = aliased(User)
        conditions = [Deck.search_vector.op("@@")(tsq), self._visible_decks(user_id)]
        conditions += self._date_range(Deck.updated_at, filters)
        if filters.author:
            conditions.append(owner.display_name.ilike(like_pattern(filters.author.strip()), escape="\\"))
        if filters.tag:
            conditions.append(self._tag_condition(Deck.id, filters.tag))
        return (
            select(
                literal("deck", String).label("kind"),
                Deck.id.label("id"),
                cast(func.ts_rank(Deck.search_vector, tsq), Float).label("rank"),
                Deck.updated_at.label("happened_at"),
                Deck.title.label("title"),
                func.concat_ws(" — ", Deck.title, func.nullif(Deck.description, "")).label("text"),
                owner.id.label("author_id"),
                owner.display_name.label("author_name"),
                owner.avatar_url.label("author_avatar"),
                Deck.id.label("deck_id"),
                cast(null(), Uuid).label("group_id"),
                cast(null(), Uuid).label("peer_id"),
            )
            .join(owner, owner.id == Deck.owner_id)
            .where(*conditions)
        )

    def _cards(self, user_id, tsq, filters: SearchFilters):
        owner = aliased(User)
        conditions = [Card.search_vector.op("@@")(tsq), self._visible_decks(user_id)]
        conditions += self._date_range(Card.updated_at, filters)
        if filters.author:
            conditions.append(owner.display_name.ilike(like_pattern(filters.author.strip()), escape="\\"))
        if filters.tag:
            conditions.append(self._tag_condition(Deck.id, filters.tag))
        return (
            select(
                literal("card", String).label("kind"),
                Card.id.label("id"),
                cast(func.ts_rank(Card.search_vector, tsq), Float).label("rank"),
                Card.updated_at.label("happened_at"),
                Deck.title.label("title"),
                func.concat_ws(" → ", Card.front, Card.back).label("text"),
                owner.id.label("author_id"),
                owner.display_name.label("author_name"),
                owner.avatar_url.label("author_avatar"),
                Deck.id.label("deck_id"),
                cast(null(), Uuid).label("group_id"),
                cast(null(), Uuid).label("peer_id"),
            )
            .join(Deck, Deck.id == Card.deck_id)
            .join(owner, owner.id == Deck.owner_id)
            .where(*conditions)
        )

    def _messages(self, user_id, tsq, filters: SearchFilters):
        sender = aliased(User)
        recipient = aliased(User)
        my_groups = select(GroupMember.group_id).where(GroupMember.user_id == user_id)
        mine = or_(
            ChatMessage.group_id.in_(my_groups),
            ChatMessage.sender_id == user_id,
            ChatMessage.recipient_id == user_id,
        )
        conditions = [
            ChatMessage.search_vector.op("@@")(tsq),
            mine,
            ChatMessage.deleted_at.is_(None),
            ChatMessage.kind == MessageKind.TEXT,
        ]
        conditions += self._date_range(ChatMessage.created_at, filters)
        if filters.author:
            conditions.append(sender.display_name.ilike(like_pattern(filters.author.strip()), escape="\\"))
        # собеседник в личной переписке — «другой» участник сообщения
        peer_id = case(
            (ChatMessage.recipient_id.is_(None), None),
            (ChatMessage.sender_id == user_id, ChatMessage.recipient_id),
            else_=ChatMessage.sender_id,
        )
        peer_name = case((ChatMessage.sender_id == user_id, recipient.display_name), else_=sender.display_name)
        return (
            select(
                literal("message", String).label("kind"),
                ChatMessage.id.label("id"),
                cast(func.ts_rank(ChatMessage.search_vector, tsq), Float).label("rank"),
                ChatMessage.created_at.label("happened_at"),
                func.coalesce(StudyGroup.name, peer_name).label("title"),
                ChatMessage.body.label("text"),
                sender.id.label("author_id"),
                sender.display_name.label("author_name"),
                sender.avatar_url.label("author_avatar"),
                cast(null(), Uuid).label("deck_id"),
                ChatMessage.group_id.label("group_id"),
                peer_id.label("peer_id"),
            )
            .outerjoin(sender, sender.id == ChatMessage.sender_id)
            .outerjoin(recipient, recipient.id == ChatMessage.recipient_id)
            .outerjoin(StudyGroup, StudyGroup.id == ChatMessage.group_id)
            .where(*conditions)
        )

    # ---------- поиск ----------
    def search(
        self, user_id: uuid.UUID, query: str, filters: SearchFilters, offset: int, limit: int
    ) -> tuple[list, dict[str, int]]:
        """Страница результатов и сколько найдено каждого типа (для вкладок «Колоды (3)» и т.п.)."""
        text = tsquery_text(query)
        if text is None:
            return [], {kind: 0 for kind in KINDS}
        tsq = func.to_tsquery(CONFIG, text)
        builders = {"deck": self._decks, "card": self._cards, "message": self._messages}
        # теги есть только у колод: при фильтре по тегу сообщения не ищем
        countable = [kind for kind in KINDS if not (filters.tag and kind == "message")]

        # счётчики — по всем типам сразу (для вкладок «Колоды (3)», «Карточки (5)»),
        # а список ниже — только выбранного типа
        counts = {kind: 0 for kind in KINDS}
        for kind in countable:
            subquery = builders[kind](user_id, tsq, filters).subquery()
            counts[kind] = self.session.scalar(select(func.count()).select_from(subquery)) or 0
        kinds = [kind for kind in filters.kinds if kind in countable and counts[kind]]
        if not kinds:
            return [], counts

        union = union_all(*(builders[kind](user_id, tsq, filters) for kind in kinds)).subquery()
        page = select(union).order_by(*_order(union.c, filters.sort)).offset(offset).limit(limit).subquery()
        # фрагменты с подсветкой считаем только для строк этой страницы: ts_headline — дорогая функция
        snippet = func.ts_headline(CONFIG, page.c.text, tsq, HEADLINE_OPTIONS).label("snippet")
        rows = self.session.execute(select(page, snippet).order_by(*_order(page.c, filters.sort))).all()
        logger.debug("SEARCH user=%s: найдено %s", user_id, counts)
        return list(rows), counts


def _order(columns, sort: str) -> list:
    """Порядок результатов. id в конце — чтобы при равенстве порядок не «прыгал» между страницами."""
    if sort == "newest":
        return [columns.happened_at.desc(), columns.id]
    if sort == "oldest":
        return [columns.happened_at.asc(), columns.id]
    if sort == "title":
        return [columns.title.asc(), columns.happened_at.desc(), columns.id]
    return [columns.rank.desc(), columns.happened_at.desc(), columns.id]  # relevance
