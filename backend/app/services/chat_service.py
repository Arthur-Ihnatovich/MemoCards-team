"""Чат учебной группы (задания 5/2–5/4).

Групповая рассылка: сообщение сохраняется в базе и мгновенно рассылается
всем участникам группы, которые сейчас онлайн (через Notifier → WebSocket).
Те, кто был офлайн, увидят его в истории и в счётчике непрочитанного.
"""
import logging
import uuid
from collections.abc import Callable
from datetime import datetime

from app.core.clock import utcnow
from app.core.config import get_settings
from app.core.errors import Forbidden, NotFound, TooManyRequests
from app.core.rate_limit import SlidingWindowLimiter
from app.models import ChatMessage, GroupRole, MessageKind, User
from app.repositories.chat_repository import ChatRepository
from app.repositories.group_repository import GroupRepository
from app.schemas.chat import MessageIn, MessageOut, MessagePage
from app.services import UnitOfWork
from app.services.attachments import AttachmentBuilder
from app.services.notifier import Notifier, group_channel

logger = logging.getLogger(__name__)

HISTORY_MAX_LIMIT = 100

_settings = get_settings()
default_limiter = SlidingWindowLimiter(_settings.chat_rate_limit, _settings.chat_rate_window_seconds)


class ChatService:
    def __init__(
        self,
        uow: UnitOfWork,
        chat: ChatRepository,
        groups: GroupRepository,
        attachments: AttachmentBuilder,
        notifier: Notifier,
        limiter: SlidingWindowLimiter = default_limiter,
        clock: Callable[[], datetime] = utcnow,
    ) -> None:
        self.uow = uow
        self.chat = chat
        self.groups = groups
        self.attachments = attachments
        self.notifier = notifier
        self.limiter = limiter
        self.clock = clock

    def _group_and_member(self, user: User, group_id: uuid.UUID):
        group = self.groups.get(group_id)
        if group is None:
            raise NotFound("Группа не найдена")
        member = self.groups.get_member(group.id, user.id)
        if member is None and not user.is_admin:
            raise NotFound("Группа не найдена")
        return group, member

    def history(
        self,
        user: User,
        group_id: uuid.UUID,
        before: datetime | None = None,
        limit: int = 50,
        before_id: uuid.UUID | None = None,
    ) -> MessagePage:
        group, _ = self._group_and_member(user, group_id)
        limit = max(1, min(limit, HISTORY_MAX_LIMIT))
        rows = self.chat.history(group.id, before, limit + 1, before_id)
        has_more = len(rows) > limit
        # из базы пришли новые → старые, а показывать нужно по порядку
        items = [MessageOut.build(m) for m in reversed(rows[:limit])]
        return MessagePage(items=items, has_more=has_more)

    def post(self, user: User, group_id: uuid.UUID, data: MessageIn) -> MessageOut:
        group, member = self._group_and_member(user, group_id)
        if member is None:
            raise Forbidden("Писать в чат могут только участники группы")
        if not self.limiter.allow(user.id):
            logger.warning("Слишком частые сообщения от user=%s", user.id)
            raise TooManyRequests("Вы отправляете сообщения слишком часто, подождите пару секунд")

        attachment = self.attachments.build(user, data.attachment)
        now = self.clock()
        message = ChatMessage(
            group_id=group.id,
            sender_id=user.id,
            kind=MessageKind.TEXT,
            body=data.body,
            attachment=attachment,
            created_at=now,
        )
        message.sender = user
        self.chat.add(message)
        member.last_read_at = now  # своё сообщение — прочитано
        self.uow.commit()

        out = MessageOut.build(message, client_id=data.client_id)
        self.notifier.publish(group_channel(group.id), "message", out.model_dump(mode="json"))
        logger.info("Сообщение id=%s в группе id=%s от user=%s", message.id, group.id, user.id)
        return out

    def delete(self, user: User, message_id: uuid.UUID) -> None:
        """Удалить сообщение (оно помечается удалённым, текст больше не показывается).

        В группе: автор, владелец группы или администратор. Личное сообщение: автор или администратор.
        """
        message = self.chat.get(message_id)
        if message is None:
            raise NotFound("Сообщение не найдено")
        if message.group_id is None:
            self._delete_direct(user, message)
            return
        _, member = self._group_and_member(user, message.group_id)
        is_group_owner = member is not None and member.role == GroupRole.OWNER
        is_author = message.sender_id == user.id and message.kind == MessageKind.TEXT
        if not (is_author or is_group_owner or user.is_admin):
            raise Forbidden("Удалить сообщение может автор, владелец группы или администратор")
        if message.deleted_at is not None:
            return

        message.deleted_at = self.clock()
        message.deleted_by = user.id
        self.uow.commit()

        self.notifier.publish(
            group_channel(message.group_id),
            "message_deleted",
            {"id": str(message.id), "group_id": str(message.group_id)},
        )
        logger.info("Сообщение id=%s удалено пользователем id=%s", message.id, user.id)

    def _delete_direct(self, user: User, message: ChatMessage) -> None:
        participants = {message.sender_id, message.recipient_id}
        if user.id not in participants and not user.is_admin:
            raise NotFound("Сообщение не найдено")  # чужую переписку не показываем даже ошибкой «нет прав»
        if message.sender_id != user.id and not user.is_admin:
            raise Forbidden("Удалить личное сообщение может только его автор")
        if message.deleted_at is not None:
            return
        message.deleted_at = self.clock()
        message.deleted_by = user.id
        self.uow.commit()
        payload = {"id": str(message.id), "sender_id": str(message.sender_id), "recipient_id": str(message.recipient_id)}
        for person in participants:
            if person is not None:
                self.notifier.send_to_user(person, "direct_message_deleted", payload)
        logger.info("Личное сообщение id=%s удалено пользователем id=%s", message.id, user.id)
