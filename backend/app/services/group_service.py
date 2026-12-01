"""Учебные группы: создание, приглашения, участники, общие колоды.

Все изменения сначала сохраняются в базе (commit), и только потом
участникам рассылаются события через Notifier — чтобы клиент, получив
событие и перезапросив данные, уже видел изменения.
"""
import logging
import uuid
from collections.abc import Callable
from datetime import datetime

from app.core.clock import utcnow
from app.core.codes import new_invite_code, normalize_invite_code
from app.core.errors import Conflict, Forbidden, NotFound
from app.models import ChatMessage, GroupDeck, GroupMember, GroupRole, MessageKind, StudyGroup, User
from app.repositories.chat_repository import ChatRepository
from app.repositories.group_repository import GroupRepository
from app.schemas.chat import MessageOut
from app.schemas.common import UserBrief
from app.schemas.group import (
    GroupCreate,
    GroupDeckOut,
    GroupDetail,
    GroupMemberOut,
    GroupPreview,
    GroupSummary,
    GroupUpdate,
    InviteCodeOut,
)
from app.services import UnitOfWork
from app.services.deck_service import DeckService
from app.services.notifier import Notifier, group_channel

logger = logging.getLogger(__name__)

MAX_MEMBERS = 100


class GroupService:
    def __init__(
        self,
        uow: UnitOfWork,
        groups: GroupRepository,
        decks: DeckService,
        chat: ChatRepository,
        notifier: Notifier,
        clock: Callable[[], datetime] = utcnow,
        code_factory: Callable[[], str] = new_invite_code,
    ) -> None:
        self.uow = uow
        self.groups = groups
        self.decks = decks
        self.chat = chat
        self.notifier = notifier
        self.clock = clock
        self.code_factory = code_factory

    # ---------- проверки доступа ----------
    def _membership(self, user: User, group_id: uuid.UUID) -> tuple[StudyGroup, GroupMember | None]:
        group = self.groups.get(group_id)
        if group is None:
            raise NotFound("Группа не найдена")
        member = self.groups.get_member(group.id, user.id)
        if member is None and not user.is_admin:
            # посторонним не сообщаем, что группа существует
            raise NotFound("Группа не найдена")
        return group, member

    def require_member(self, user: User, group_id: uuid.UUID) -> tuple[StudyGroup, GroupMember]:
        group, member = self._membership(user, group_id)
        if member is None:
            raise Forbidden("Вы не состоите в этой группе")
        return group, member

    def _require_owner(self, user: User, group_id: uuid.UUID) -> tuple[StudyGroup, GroupMember | None]:
        group, member = self._membership(user, group_id)
        is_owner = member is not None and member.role == GroupRole.OWNER
        if not is_owner and not user.is_admin:
            raise Forbidden("Это может сделать только владелец группы")
        return group, member

    # ---------- вспомогательное ----------
    def _new_code(self) -> str:
        for _ in range(20):
            code = self.code_factory()
            if not self.groups.code_exists(code):
                return code
        raise RuntimeError("Не удалось сгенерировать уникальный код приглашения")

    def _system_message(self, group_id: uuid.UUID, actor: User, text: str, event: dict) -> ChatMessage:
        """Системное сообщение «Кирилл вступил(а) в группу».

        body — готовый русский текст (его видно в базе и в старых клиентах), а в attachment —
        то же событие данными: {"type": "event", "event": "member_joined", "name": "Кирилл"}.
        По нему клиент пишет фразу на языке интерфейса каждого участника (задание 7/2).
        """
        message = ChatMessage(
            group_id=group_id,
            sender_id=actor.id,
            kind=MessageKind.SYSTEM,
            body=text,
            attachment={"type": "event", **event},
            created_at=self.clock(),
        )
        message.sender = actor
        return self.chat.add(message)

    def _publish_message(self, message: ChatMessage) -> None:
        self.notifier.publish(
            group_channel(message.group_id), "message", MessageOut.build(message).model_dump(mode="json")
        )

    def _member_out(self, member: GroupMember, online: set[uuid.UUID]) -> GroupMemberOut:
        return GroupMemberOut(
            user=UserBrief.model_validate(member.user),
            role=member.role,
            joined_at=member.joined_at,
            online=member.user_id in online,
        )

    def _detail(self, group: StudyGroup, member: GroupMember | None) -> GroupDetail:
        online = self.notifier.online_user_ids(group_channel(group.id))
        return GroupDetail(
            id=group.id,
            name=group.name,
            subject=group.subject,
            description=group.description,
            owner=UserBrief.model_validate(group.owner),
            invite_code=group.invite_code,
            my_role=member.role if member else None,
            members=[self._member_out(m, online) for m in self.groups.list_members(group.id)],
            decks=[
                GroupDeckOut.build(link.deck, count, added_by=link.added_by, added_at=link.added_at)
                for link, count in self.groups.list_group_decks(group.id)
            ],
            created_at=group.created_at,
        )

    def _drop_member_decks(self, group: StudyGroup, user_id: uuid.UUID) -> int:
        """Ушедший участник забирает свои колоды из группы — в том числе скрытые модератором,
        иначе они остались бы привязаны к группе, где у автора уже нет доступа."""
        removed = 0
        for link, _ in self.groups.list_group_decks(group.id, include_hidden=True):
            if link.deck.owner_id == user_id:
                self.groups.remove_group_deck(link)
                removed += 1
        return removed

    # ---------- чтение ----------
    def list_mine(self, user: User) -> list[GroupSummary]:
        memberships = self.groups.memberships_for_user(user.id)
        ids = [m.group_id for m in memberships]
        counts = self.groups.member_counts(ids)
        unread = self.groups.unread_counts(user.id)
        last = self.groups.last_messages(ids)

        result = []
        for membership in memberships:
            group = membership.group
            last_message = last.get(group.id)
            result.append(
                GroupSummary(
                    id=group.id,
                    name=group.name,
                    subject=group.subject,
                    description=group.description,
                    my_role=membership.role,
                    member_count=counts.get(group.id, 1),
                    online_count=len(self.notifier.online_user_ids(group_channel(group.id))),
                    unread_count=unread.get(group.id, 0),
                    last_message=MessageOut.build(last_message) if last_message else None,
                    created_at=group.created_at,
                )
            )
        # сверху группы, где недавно что-то происходило
        result.sort(key=lambda g: g.last_message.created_at if g.last_message else g.created_at, reverse=True)
        return result

    def detail(self, user: User, group_id: uuid.UUID) -> GroupDetail:
        group, member = self._membership(user, group_id)
        return self._detail(group, member)

    def preview(self, user: User, code: str) -> GroupPreview:
        group = self.groups.get_by_code(normalize_invite_code(code))
        if group is None:
            raise NotFound("Приглашение недействительно или устарело", code="invite_not_found")
        return GroupPreview(
            id=group.id,
            name=group.name,
            subject=group.subject,
            description=group.description,
            owner=UserBrief.model_validate(group.owner),
            member_count=self.groups.member_counts([group.id]).get(group.id, 0),
            is_member=self.groups.get_member(group.id, user.id) is not None,
        )

    # ---------- изменения ----------
    def create(self, user: User, data: GroupCreate) -> GroupDetail:
        now = self.clock()
        group = StudyGroup(
            name=data.name,
            description=data.description,
            subject=data.subject,
            owner=user,
            invite_code=self._new_code(),
            created_at=now,
        )
        self.groups.add(group)
        member = GroupMember(group=group, user=user, role=GroupRole.OWNER, joined_at=now, last_read_at=now)
        self.groups.add_member(member)
        self._system_message(
            group.id,
            user,
            f"{user.display_name} создал(а) группу «{group.name}»",
            {"event": "group_created", "name": user.display_name, "group": group.name},
        )
        self.uow.commit()

        self.notifier.subscribe(user.id, group_channel(group.id))
        logger.info("Создана группа id=%s пользователем id=%s", group.id, user.id)
        return self._detail(group, member)

    def update(self, user: User, group_id: uuid.UUID, data: GroupUpdate) -> GroupDetail:
        group, member = self._require_owner(user, group_id)
        changes = data.model_dump(exclude_unset=True, exclude_none=True)
        for field, value in changes.items():
            setattr(group, field, value)
        self.uow.commit()

        self.notifier.publish(
            group_channel(group.id),
            "group_updated",
            {"group_id": str(group.id), "name": group.name, "subject": group.subject, "description": group.description},
        )
        logger.info("Изменена группа id=%s: %s", group.id, ", ".join(changes))
        return self._detail(group, member)

    def delete(self, user: User, group_id: uuid.UUID) -> None:
        group, _ = self._require_owner(user, group_id)
        channel = group_channel(group.id)
        name = group.name
        self.groups.delete(group)
        self.uow.commit()

        self.notifier.publish(channel, "group_deleted", {"group_id": str(group_id), "name": name})
        self.notifier.close_channel(channel)
        logger.info("Удалена группа id=%s пользователем id=%s", group_id, user.id)

    def join(self, user: User, code: str) -> GroupDetail:
        group = self.groups.get_by_code(normalize_invite_code(code))
        if group is None:
            raise NotFound("Приглашение недействительно или устарело", code="invite_not_found")

        existing = self.groups.get_member(group.id, user.id)
        if existing is not None:
            return self._detail(group, existing)
        if self.groups.member_counts([group.id]).get(group.id, 0) >= MAX_MEMBERS:
            raise Conflict(f"В группе уже {MAX_MEMBERS} участников, больше нельзя", code="group_full")

        now = self.clock()
        member = GroupMember(group=group, user=user, role=GroupRole.MEMBER, joined_at=now, last_read_at=now)
        self.groups.add_member(member)
        message = self._system_message(
            group.id, user, f"{user.display_name} вступил(а) в группу", {"event": "member_joined", "name": user.display_name}
        )
        self.uow.commit()

        channel = group_channel(group.id)
        self.notifier.subscribe(user.id, channel)
        self.notifier.publish(
            channel,
            "member_joined",
            {"group_id": str(group.id), "member": self._member_out(member, {user.id}).model_dump(mode="json")},
        )
        self._publish_message(message)
        logger.info("Пользователь id=%s вступил в группу id=%s", user.id, group.id)
        return self._detail(group, member)

    def leave(self, user: User, group_id: uuid.UUID) -> None:
        group, member = self.require_member(user, group_id)
        if member.role == GroupRole.OWNER:
            raise Conflict(
                "Владелец не может выйти из группы, её можно только удалить", code="owner_cannot_leave"
            )
        self.groups.remove_member(member)
        decks_removed = self._drop_member_decks(group, user.id)
        message = self._system_message(
            group.id, user, f"{user.display_name} покинул(а) группу", {"event": "member_left", "name": user.display_name}
        )
        self.uow.commit()

        channel = group_channel(group.id)
        self.notifier.publish(channel, "member_left", {"group_id": str(group.id), "user_id": str(user.id)})
        if decks_removed:
            self.notifier.publish(channel, "group_decks_changed", {"group_id": str(group.id)})
        self._publish_message(message)
        self.notifier.unsubscribe(user.id, channel)
        logger.info("Пользователь id=%s покинул группу id=%s", user.id, group.id)

    def remove_member(self, user: User, group_id: uuid.UUID, target_user_id: uuid.UUID) -> None:
        group, _ = self._require_owner(user, group_id)
        if target_user_id == user.id:
            raise Conflict("Нельзя исключить самого себя", code="cannot_remove_self")
        target = self.groups.get_member(group.id, target_user_id)
        if target is None:
            raise NotFound("Участник не найден")
        if target.role == GroupRole.OWNER:
            raise Conflict("Нельзя исключить владельца группы", code="cannot_remove_owner")

        target_name = target.user.display_name
        self.groups.remove_member(target)
        decks_removed = self._drop_member_decks(group, target_user_id)
        message = self._system_message(
            group.id, user, f"{target_name} исключён(а) из группы", {"event": "member_removed", "name": target_name}
        )
        self.uow.commit()

        channel = group_channel(group.id)
        self.notifier.publish(
            channel, "member_left", {"group_id": str(group.id), "user_id": str(target_user_id), "removed": True}
        )
        if decks_removed:
            self.notifier.publish(channel, "group_decks_changed", {"group_id": str(group.id)})
        self._publish_message(message)
        self.notifier.send_to_user(
            target_user_id, "removed_from_group", {"group_id": str(group.id), "name": group.name}
        )
        self.notifier.unsubscribe(target_user_id, channel)
        logger.info("Пользователь id=%s исключён из группы id=%s", target_user_id, group.id)

    def regenerate_code(self, user: User, group_id: uuid.UUID) -> InviteCodeOut:
        group, _ = self._require_owner(user, group_id)
        group.invite_code = self._new_code()
        self.uow.commit()
        logger.info("Перевыпущен код приглашения группы id=%s", group.id)
        return InviteCodeOut(invite_code=group.invite_code)

    def share_deck(self, user: User, group_id: uuid.UUID, deck_id: uuid.UUID) -> GroupDeckOut:
        group, _ = self.require_member(user, group_id)
        deck = self.decks.get_editable(user, deck_id)  # делиться можно только своими колодами
        if self.groups.get_group_deck(group.id, deck.id) is not None:
            raise Conflict("Эта колода уже есть в группе", code="deck_already_shared")

        link = GroupDeck(group_id=group.id, deck_id=deck.id, added_by=user.id, added_at=self.clock())
        link.deck = deck
        self.groups.add_group_deck(link)
        message = self._system_message(
            group.id,
            user,
            f"{user.display_name} добавил(а) колоду «{deck.title}»",
            {"event": "deck_shared", "name": user.display_name, "deck": deck.title},
        )
        self.uow.commit()

        self.notifier.publish(group_channel(group.id), "group_decks_changed", {"group_id": str(group.id)})
        self._publish_message(message)
        logger.info("Колода id=%s добавлена в группу id=%s", deck.id, group.id)
        return GroupDeckOut.build(deck, self.decks.card_count(deck.id), added_by=user.id, added_at=link.added_at)

    def unshare_deck(self, user: User, group_id: uuid.UUID, deck_id: uuid.UUID) -> None:
        group, member = self.require_member(user, group_id)
        link = self.groups.get_group_deck(group.id, deck_id)
        if link is None:
            raise NotFound("Колоды нет в этой группе")
        if link.deck.owner_id != user.id and member.role != GroupRole.OWNER:
            raise Forbidden("Убрать колоду может её автор или владелец группы")

        title = link.deck.title
        self.groups.remove_group_deck(link)
        message = self._system_message(
            group.id,
            user,
            f"{user.display_name} убрал(а) колоду «{title}»",
            {"event": "deck_unshared", "name": user.display_name, "deck": title},
        )
        self.uow.commit()

        self.notifier.publish(group_channel(group.id), "group_decks_changed", {"group_id": str(group.id)})
        self._publish_message(message)

    def mark_read(self, user: User, group_id: uuid.UUID) -> None:
        _, member = self.require_member(user, group_id)
        self.groups.mark_read(member, self.clock())
        self.uow.commit()
