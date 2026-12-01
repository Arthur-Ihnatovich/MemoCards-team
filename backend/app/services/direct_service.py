"""Личные сообщения между двумя людьми (задание 6/4, чат часть 2).

- Сообщение сохраняется в chat_messages с recipient_id (кому) и сразу уходит получателю
  через WebSocket (событие direct_message во все его вкладки) и в другие вкладки отправителя.
- Получатель был офлайн — сообщение ждёт его в базе: при входе он видит счётчик непрочитанного
  и всю переписку (так выполняется «доставка тем, кто был офлайн»).
- Прочитал — read_at у сообщений, собеседнику приходит direct_read (отметка «прочитано»).

Кому можно писать: тем, с кем вы в одной учебной группе; тем, с кем переписка уже есть;
и в «Поддержку» (администраторам). Так незнакомые люди не могут рассылать спам.
"""
import logging
import uuid
from collections.abc import Callable
from datetime import datetime

from app.core.clock import utcnow
from app.core.config import Settings, get_settings
from app.core.errors import Forbidden, NotFound, TooManyRequests
from app.core.rate_limit import SlidingWindowLimiter
from app.models import ChatMessage, MessageKind, User
from app.repositories.chat_repository import ChatRepository
from app.repositories.group_repository import GroupRepository
from app.repositories.user_repository import UserRepository
from app.schemas.chat import DialogOut, DialogPeer, MessageIn, MessageOut, MessagePage
from app.schemas.common import UserBrief
from app.services import UnitOfWork
from app.services.attachments import AttachmentBuilder
from app.services.chat_service import HISTORY_MAX_LIMIT, default_limiter
from app.services.notifier import Notifier
from app.services.user_service import normalize_email

logger = logging.getLogger(__name__)


class DirectChatService:
    def __init__(
        self,
        uow: UnitOfWork,
        chat: ChatRepository,
        users: UserRepository,
        groups: GroupRepository,
        attachments: AttachmentBuilder,
        notifier: Notifier,
        limiter: SlidingWindowLimiter = default_limiter,
        clock: Callable[[], datetime] = utcnow,
        settings: Settings | None = None,
    ) -> None:
        self.uow = uow
        self.chat = chat
        self.users = users
        self.groups = groups
        self.attachments = attachments
        self.notifier = notifier
        self.limiter = limiter
        self.clock = clock
        self.settings = settings or get_settings()

    # ---------- кто есть кто ----------
    def support_user(self) -> User | None:
        """Кто отвечает в «Поддержке»: администратор из SUPPORT_EMAIL или первый администратор."""
        if self.settings.support_email:
            user = self.users.get_by_email(normalize_email(self.settings.support_email))
            if user is not None and user.is_admin and user.is_active:
                return user
        return self.users.first_admin()

    def can_write(self, user: User, peer: User) -> bool:
        if peer.id == user.id or not peer.is_active or not peer.email_verified:
            return False
        if user.is_admin or peer.is_admin:
            return True  # поддержка: администратору может написать любой, и он — любому
        return self.groups.share_group(user.id, peer.id) or self.chat.has_direct_conversation(user.id, peer.id)

    def _peer(self, user: User, peer_id: uuid.UUID) -> User:
        peer = self.users.get(peer_id)
        if peer is None or peer.id == user.id:
            raise NotFound("Собеседник не найден")
        return peer

    def _describe(self, user: User, peer: User, support_id: uuid.UUID | None) -> DialogPeer:
        return DialogPeer(
            user=UserBrief.model_validate(peer),
            online=bool(self.notifier.is_online(peer.id)),
            is_support=peer.id == support_id,
            can_write=self.can_write(user, peer),
        )

    def peer(self, user: User, peer_id: uuid.UUID) -> DialogPeer:
        peer = self._peer(user, peer_id)
        if not self.can_write(user, peer) and not self.chat.has_direct_conversation(user.id, peer.id):
            raise NotFound("Собеседник не найден")  # о посторонних людях ничего не рассказываем
        support = self.support_user()
        return self._describe(user, peer, support.id if support else None)

    # ---------- списки ----------
    def dialogs(self, user: User) -> list[DialogOut]:
        """Мои переписки: свежие сверху, «Поддержка» — всегда в списке."""
        rows = self.chat.dialogs(user.id)
        unread = self.chat.unread_direct_counts(user.id)
        support = self.support_user()
        support_id = support.id if support else None

        result: list[DialogOut] = []
        for peer_id, last in sorted(rows, key=lambda row: row[1].created_at, reverse=True):
            peer = self.users.get(peer_id)
            if peer is None:
                continue
            result.append(
                DialogOut(
                    peer=self._describe(user, peer, support_id),
                    last_message=MessageOut.build(last),
                    unread_count=unread.get(peer_id, 0),
                )
            )
        has_support = any(d.peer.is_support for d in result)
        if support is not None and support.id != user.id and not has_support:
            result.insert(0, DialogOut(peer=self._describe(user, support, support_id), last_message=None, unread_count=0))
        return result

    def contacts(self, user: User, query: str | None = None) -> list[DialogPeer]:
        """Кому можно написать: «Поддержка» и люди из моих групп (поиск по имени)."""
        support = self.support_user()
        support_id = support.id if support else None
        people = self.groups.classmates(user.id, query)
        if support is not None and support.id != user.id and all(p.id != support.id for p in people):
            if not query or query.strip().lower() in support.display_name.lower():
                people.insert(0, support)
        return [self._describe(user, person, support_id) for person in people]

    def unread_total(self, user: User) -> int:
        return sum(self.chat.unread_direct_counts(user.id).values())

    # ---------- переписка ----------
    def history(
        self,
        user: User,
        peer_id: uuid.UUID,
        before: datetime | None = None,
        limit: int = 50,
        before_id: uuid.UUID | None = None,
    ) -> MessagePage:
        peer = self._peer(user, peer_id)
        limit = max(1, min(limit, HISTORY_MAX_LIMIT))
        rows = self.chat.direct_history(user.id, peer.id, before, limit + 1, before_id)
        has_more = len(rows) > limit
        items = [MessageOut.build(m) for m in reversed(rows[:limit])]
        return MessagePage(items=items, has_more=has_more)

    def post(self, user: User, peer_id: uuid.UUID, data: MessageIn) -> MessageOut:
        peer = self._peer(user, peer_id)
        if not self.can_write(user, peer):
            raise Forbidden(
                "Написать можно тем, с кем вы в одной учебной группе, и в поддержку", code="cannot_write"
            )
        if not self.limiter.allow(user.id):
            logger.warning("Слишком частые личные сообщения от user=%s", user.id)
            raise TooManyRequests("Вы отправляете сообщения слишком часто, подождите пару секунд")

        attachment = self.attachments.build(user, data.attachment)
        message = ChatMessage(
            recipient_id=peer.id,
            sender_id=user.id,
            kind=MessageKind.TEXT,
            body=data.body,
            attachment=attachment,
            created_at=self.clock(),
        )
        message.sender = user
        self.chat.add(message)
        # написал в ответ — значит, прочитал всё, что прислал собеседник
        self.chat.mark_direct_read(user.id, peer.id, message.created_at)
        self.uow.commit()

        out = MessageOut.build(message, client_id=data.client_id)
        payload = out.model_dump(mode="json")
        # получателю — во все его вкладки; отправителю — в остальные его вкладки (там тоже открыт чат)
        self.notifier.send_to_user(peer.id, "direct_message", payload)
        self.notifier.send_to_user(user.id, "direct_message", payload)
        logger.info("Личное сообщение id=%s от user=%s к user=%s", message.id, user.id, peer.id)
        return out

    def mark_read(self, user: User, peer_id: uuid.UUID) -> int:
        peer = self._peer(user, peer_id)
        now = self.clock()
        count = self.chat.mark_direct_read(user.id, peer.id, now)
        self.uow.commit()
        if count:
            payload = {"reader_id": str(user.id), "peer_id": str(peer.id), "read_at": now.isoformat()}
            self.notifier.send_to_user(peer.id, "direct_read", payload)  # у собеседника появится «прочитано»
            self.notifier.send_to_user(user.id, "direct_read", payload)  # в других моих вкладках пропадёт счётчик
        return count

    def typing_allowed(self, user_id: uuid.UUID, peer_id: uuid.UUID) -> bool:
        """Для события «печатает…» в личной переписке (WebSocket)."""
        user = self.users.get(user_id)
        peer = self.users.get(peer_id)
        return user is not None and peer is not None and self.can_write(user, peer)
