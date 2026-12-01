import logging
import uuid
from datetime import datetime

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from app.models import Card, ChatMessage, Deck, GroupDeck, GroupMember, GroupRole, MessageKind, StudyGroup, User
from app.repositories import like_pattern

logger = logging.getLogger(__name__)


class GroupRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    # --- группы ---
    def get(self, group_id: uuid.UUID) -> StudyGroup | None:
        logger.debug("SELECT group id=%s", group_id)
        return self.session.get(StudyGroup, group_id)

    def get_by_code(self, code: str) -> StudyGroup | None:
        return self.session.scalar(select(StudyGroup).where(StudyGroup.invite_code == code))

    def code_exists(self, code: str) -> bool:
        return self.get_by_code(code) is not None

    def add(self, group: StudyGroup) -> StudyGroup:
        self.session.add(group)
        self.session.flush()
        logger.debug("INSERT group id=%s", group.id)
        return group

    def delete(self, group: StudyGroup) -> None:
        self.session.delete(group)
        self.session.flush()
        logger.debug("DELETE group id=%s", group.id)

    def count(self) -> int:
        return self.session.scalar(select(func.count(StudyGroup.id))) or 0

    # --- участники ---
    def get_member(self, group_id: uuid.UUID, user_id: uuid.UUID) -> GroupMember | None:
        return self.session.get(GroupMember, (group_id, user_id))

    def add_member(self, member: GroupMember) -> GroupMember:
        self.session.add(member)
        self.session.flush()
        logger.debug("INSERT group_member group=%s user=%s", member.group_id, member.user_id)
        return member

    def remove_member(self, member: GroupMember) -> None:
        self.session.delete(member)
        self.session.flush()
        logger.debug("DELETE group_member group=%s user=%s", member.group_id, member.user_id)

    def list_members(self, group_id: uuid.UUID) -> list[GroupMember]:
        owner_first = case((GroupMember.role == GroupRole.OWNER, 0), else_=1)
        stmt = (
            select(GroupMember)
            .where(GroupMember.group_id == group_id)
            .order_by(owner_first, GroupMember.joined_at)
        )
        return list(self.session.scalars(stmt).all())

    def member_counts(self, group_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
        if not group_ids:
            return {}
        stmt = (
            select(GroupMember.group_id, func.count(GroupMember.user_id))
            .where(GroupMember.group_id.in_(group_ids))
            .group_by(GroupMember.group_id)
        )
        return {gid: int(n) for gid, n in self.session.execute(stmt).all()}

    def memberships_for_user(self, user_id: uuid.UUID) -> list[GroupMember]:
        stmt = select(GroupMember).where(GroupMember.user_id == user_id).order_by(GroupMember.joined_at)
        return list(self.session.scalars(stmt).all())

    def group_ids_for_user(self, user_id: uuid.UUID) -> list[uuid.UUID]:
        stmt = select(GroupMember.group_id).where(GroupMember.user_id == user_id)
        return list(self.session.scalars(stmt).all())

    def share_group(self, user_a: uuid.UUID, user_b: uuid.UUID) -> bool:
        """Состоят ли два человека хотя бы в одной общей группе (тогда им можно писать друг другу)."""
        mine = select(GroupMember.group_id).where(GroupMember.user_id == user_a)
        stmt = select(GroupMember.group_id).where(GroupMember.user_id == user_b, GroupMember.group_id.in_(mine)).limit(1)
        return self.session.scalar(stmt) is not None

    def classmates(self, user_id: uuid.UUID, query: str | None = None, limit: int = 20) -> list[User]:
        """Люди из моих групп — кому можно написать личное сообщение. query — часть имени."""
        mine = select(GroupMember.group_id).where(GroupMember.user_id == user_id)
        stmt = (
            select(User)
            .join(GroupMember, GroupMember.user_id == User.id)
            .where(GroupMember.group_id.in_(mine), User.id != user_id)
            .distinct()
            .order_by(User.display_name)
            .limit(limit)
        )
        if query:
            stmt = stmt.where(User.display_name.ilike(like_pattern(query.strip()), escape="\\"))
        return list(self.session.scalars(stmt).all())

    # --- общие колоды ---
    def get_group_deck(self, group_id: uuid.UUID, deck_id: uuid.UUID) -> GroupDeck | None:
        return self.session.get(GroupDeck, (group_id, deck_id))

    def add_group_deck(self, link: GroupDeck) -> None:
        self.session.add(link)
        self.session.flush()

    def remove_group_deck(self, link: GroupDeck) -> None:
        self.session.delete(link)
        self.session.flush()

    def list_group_decks(self, group_id: uuid.UUID, include_hidden: bool = False) -> list[tuple[GroupDeck, int]]:
        """Колоды группы с числом карточек. Скрытые модератором участникам не показываются
        (include_hidden=True — для служебных действий, например, когда участник уходит)."""
        counts = select(Card.deck_id, func.count(Card.id).label("n")).group_by(Card.deck_id).subquery()
        stmt = (
            select(GroupDeck, func.coalesce(counts.c.n, 0))
            .join(Deck, Deck.id == GroupDeck.deck_id)
            .outerjoin(counts, counts.c.deck_id == GroupDeck.deck_id)
            .where(GroupDeck.group_id == group_id)
            .order_by(GroupDeck.added_at.desc())
        )
        if not include_hidden:
            stmt = stmt.where(Deck.is_hidden.is_(False))
        return [(link, int(n)) for link, n in self.session.execute(stmt).unique().all()]

    # --- сводка для списка групп ---
    def unread_counts(self, user_id: uuid.UUID) -> dict[uuid.UUID, int]:
        """Сколько чужих сообщений пришло в каждую группу после last_read_at.
        Системные («вступил в группу») в счётчик не входят."""
        stmt = (
            select(ChatMessage.group_id, func.count(ChatMessage.id))
            .join(
                GroupMember,
                and_(GroupMember.group_id == ChatMessage.group_id, GroupMember.user_id == user_id),
            )
            .where(
                ChatMessage.created_at > func.coalesce(GroupMember.last_read_at, GroupMember.joined_at),
                ChatMessage.deleted_at.is_(None),
                ChatMessage.kind == MessageKind.TEXT,
                or_(ChatMessage.sender_id.is_(None), ChatMessage.sender_id != user_id),
            )
            .group_by(ChatMessage.group_id)
        )
        return {gid: int(n) for gid, n in self.session.execute(stmt).all()}

    def last_messages(self, group_ids: list[uuid.UUID]) -> dict[uuid.UUID, ChatMessage]:
        if not group_ids:
            return {}
        # DISTINCT ON (group_id) — самое свежее сообщение каждой группы
        stmt = (
            select(ChatMessage)
            .where(ChatMessage.group_id.in_(group_ids), ChatMessage.deleted_at.is_(None))
            .order_by(ChatMessage.group_id, ChatMessage.created_at.desc())
            .ext(distinct_on(ChatMessage.group_id))
        )
        return {m.group_id: m for m in self.session.scalars(stmt).unique().all()}

    def mark_read(self, member: GroupMember, now: datetime) -> None:
        member.last_read_at = now
        self.session.flush()
