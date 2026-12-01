import logging
import uuid
from datetime import datetime

from sqlalchemy import and_, case, func, or_, select, update
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from app.models import ChatMessage

logger = logging.getLogger(__name__)


class ChatRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, message: ChatMessage) -> ChatMessage:
        self.session.add(message)
        self.session.flush()
        logger.debug("INSERT chat_message id=%s group=%s", message.id, message.group_id)
        return message

    def get(self, message_id: uuid.UUID) -> ChatMessage | None:
        return self.session.get(ChatMessage, message_id)

    def history(
        self, group_id: uuid.UUID, before: datetime | None, limit: int, before_id: uuid.UUID | None = None
    ) -> list[ChatMessage]:
        """Последние limit сообщений до сообщения-курсора (новые — первыми).

        Курсор — пара (время, id) первого уже загруженного сообщения. Одного времени мало:
        у двух сообщений оно может совпасть, и второе потерялось бы при подгрузке.
        """
        stmt = select(ChatMessage).where(ChatMessage.group_id == group_id)
        if before is not None and before_id is not None:
            stmt = stmt.where(
                or_(ChatMessage.created_at < before, and_(ChatMessage.created_at == before, ChatMessage.id < before_id))
            )
        elif before is not None:
            stmt = stmt.where(ChatMessage.created_at < before)
        stmt = stmt.order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc()).limit(limit)
        logger.debug("SELECT chat history group=%s before=%s", group_id, before)
        return list(self.session.scalars(stmt).unique().all())

    def count(self, *conditions) -> int:
        return self.session.scalar(select(func.count(ChatMessage.id)).where(*conditions)) or 0

    # ---------- личные сообщения (спринт 6) ----------
    @staticmethod
    def _pair(user_a: uuid.UUID, user_b: uuid.UUID):
        """Условие «сообщение из переписки a и b» — в любую сторону."""
        return or_(
            and_(ChatMessage.sender_id == user_a, ChatMessage.recipient_id == user_b),
            and_(ChatMessage.sender_id == user_b, ChatMessage.recipient_id == user_a),
        )

    def direct_history(
        self,
        user_a: uuid.UUID,
        user_b: uuid.UUID,
        before: datetime | None,
        limit: int,
        before_id: uuid.UUID | None = None,
    ) -> list[ChatMessage]:
        """Последние limit сообщений переписки двух людей (новые — первыми), курсор как у групп."""
        stmt = select(ChatMessage).where(self._pair(user_a, user_b))
        if before is not None and before_id is not None:
            stmt = stmt.where(
                or_(ChatMessage.created_at < before, and_(ChatMessage.created_at == before, ChatMessage.id < before_id))
            )
        elif before is not None:
            stmt = stmt.where(ChatMessage.created_at < before)
        stmt = stmt.order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc()).limit(limit)
        logger.debug("SELECT direct history %s <-> %s before=%s", user_a, user_b, before)
        return list(self.session.scalars(stmt).unique().all())

    def has_direct_conversation(self, user_a: uuid.UUID, user_b: uuid.UUID) -> bool:
        stmt = select(ChatMessage.id).where(self._pair(user_a, user_b)).limit(1)
        return self.session.scalar(stmt) is not None

    def dialogs(self, user_id: uuid.UUID) -> list[tuple[uuid.UUID, ChatMessage]]:
        """Список переписок: собеседник и последнее сообщение с ним.

        Собеседник — «другой» участник сообщения: если я отправитель, то получатель, и наоборот.
        DISTINCT ON (собеседник) оставляет по одному, самому свежему сообщению на каждого.
        """
        peer = case((ChatMessage.sender_id == user_id, ChatMessage.recipient_id), else_=ChatMessage.sender_id)
        stmt = (
            select(peer.label("peer_id"), ChatMessage)
            .where(
                ChatMessage.recipient_id.is_not(None),
                or_(ChatMessage.sender_id == user_id, ChatMessage.recipient_id == user_id),
                peer.is_not(None),  # собеседник удалил аккаунт — переписки больше нет в списке
            )
            .order_by(peer, ChatMessage.created_at.desc())
            .ext(distinct_on(peer))
        )
        logger.debug("SELECT dialogs user=%s", user_id)
        return [(peer_id, message) for peer_id, message in self.session.execute(stmt).unique().all()]

    def unread_direct_counts(self, user_id: uuid.UUID) -> dict[uuid.UUID, int]:
        """Сколько непрочитанных личных сообщений от каждого собеседника."""
        stmt = (
            select(ChatMessage.sender_id, func.count(ChatMessage.id))
            .where(
                ChatMessage.recipient_id == user_id,
                ChatMessage.read_at.is_(None),
                ChatMessage.deleted_at.is_(None),
                ChatMessage.sender_id.is_not(None),
            )
            .group_by(ChatMessage.sender_id)
        )
        return {sender_id: int(n) for sender_id, n in self.session.execute(stmt).all()}

    def mark_direct_read(self, user_id: uuid.UUID, peer_id: uuid.UUID, now: datetime) -> int:
        """Отметить прочитанными все сообщения от peer_id ко мне. Возвращает, сколько отмечено."""
        result = self.session.execute(
            update(ChatMessage)
            .where(ChatMessage.recipient_id == user_id, ChatMessage.sender_id == peer_id, ChatMessage.read_at.is_(None))
            .values(read_at=now)
        )
        logger.debug("UPDATE direct read user=%s peer=%s: %s", user_id, peer_id, result.rowcount)
        return result.rowcount or 0
