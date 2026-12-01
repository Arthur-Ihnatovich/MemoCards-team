"""Администрирование: статистика системы, пользователи, модерация контента.

Каждое действие администратора записывается в журнал moderation_actions.
"""
import logging
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta

from app.core.clock import utcnow
from app.core.errors import Conflict, NotFound
from app.models import (
    Card,
    ChatMessage,
    Deck,
    DeckVisibility,
    ModerationAction,
    ReviewLog,
    User,
    UserRole,
    UserStatus,
)
from app.repositories.chat_repository import ChatRepository
from app.repositories.deck_repository import CardRepository, DeckRepository
from app.repositories.group_repository import GroupRepository
from app.repositories.moderation_repository import ModerationRepository
from app.repositories.study_repository import StudyRepository
from app.repositories.user_repository import TokenRepository, UserRepository
from app.schemas.admin import AdminStats, DeckModerationIn, ModerationActionOut
from app.schemas.common import Page, UserBrief
from app.schemas.deck import DeckOut
from app.schemas.user import AdminUserOut, AdminUserUpdate
from app.services import UnitOfWork
from app.services.notifier import Notifier

logger = logging.getLogger(__name__)


class AdminService:
    def __init__(
        self,
        uow: UnitOfWork,
        users: UserRepository,
        tokens: TokenRepository,
        decks: DeckRepository,
        cards: CardRepository,
        groups: GroupRepository,
        chat: ChatRepository,
        study: StudyRepository,
        moderation: ModerationRepository,
        notifier: Notifier,
        clock: Callable[[], datetime] = utcnow,
    ) -> None:
        self.uow = uow
        self.users = users
        self.tokens = tokens
        self.decks = decks
        self.cards = cards
        self.groups = groups
        self.chat = chat
        self.study = study
        self.moderation = moderation
        self.notifier = notifier
        self.clock = clock

    def _log(self, admin: User, action: str, label: str, reason: str = "", **targets) -> None:
        self.moderation.add(
            ModerationAction(
                admin_id=admin.id, action=action, target_label=label[:200], reason=reason, created_at=self.clock(), **targets
            )
        )

    # ---------- статистика ----------
    def stats(self) -> AdminStats:
        now = self.clock()
        day_ago, week_ago = now - timedelta(days=1), now - timedelta(days=7)
        live = self.notifier.stats()
        return AdminStats(
            users_total=self.users.count(),
            users_active=self.users.count(User.status == UserStatus.ACTIVE),
            users_blocked=self.users.count(User.status == UserStatus.BLOCKED),
            users_new_7d=self.users.count(User.created_at >= week_ago),
            decks_total=self.decks.count(),
            decks_public=self.decks.count(Deck.visibility == DeckVisibility.PUBLIC, Deck.is_hidden.is_(False)),
            decks_hidden=self.decks.count(Deck.is_hidden.is_(True)),
            cards_total=self.cards.count(),
            groups_total=self.groups.count(),
            messages_total=self.chat.count(ChatMessage.deleted_at.is_(None)),
            messages_24h=self.chat.count(ChatMessage.created_at >= day_ago),
            reviews_24h=self.study.count_reviews(ReviewLog.reviewed_at >= day_ago),
            online_users=live.get("users", 0),
            ws_connections=live.get("connections", 0),
        )

    # ---------- пользователи ----------
    def list_users(
        self, query: str | None, status: UserStatus | None, role: UserRole | None, page: int, size: int
    ) -> Page[AdminUserOut]:
        items, total = self.users.search(
            query=query, status=status, role=role, offset=(page - 1) * size, limit=size
        )
        return Page[AdminUserOut](
            items=[AdminUserOut.model_validate(u) for u in items], total=total, page=page, size=size
        )

    def update_user(self, admin: User, user_id: uuid.UUID, data: AdminUserUpdate) -> AdminUserOut:
        user = self.users.get(user_id)
        if user is None:
            raise NotFound("Пользователь не найден")
        if user.id == admin.id:
            raise Conflict("Нельзя менять собственную роль или статус", code="cannot_change_self")

        if data.status is not None and data.status != user.status:
            user.status = data.status
            if data.status == UserStatus.BLOCKED:
                # блокировка действует сразу: refresh-токены отозваны, соединения разорваны
                self.tokens.revoke_all_for_user(user.id, self.clock())
                action = "block_user"
            else:
                action = "unblock_user"
            self._log(admin, action, user.email, data.reason, target_user_id=user.id)
        if data.role is not None and data.role != user.role:
            user.role = data.role
            self._log(admin, f"set_role_{data.role.value}", user.email, data.reason, target_user_id=user.id)

        self.uow.commit()
        if user.status == UserStatus.BLOCKED:
            self.notifier.kick_user(user.id)
        logger.info("Админ id=%s изменил пользователя id=%s: статус=%s роль=%s", admin.id, user.id, user.status, user.role)
        return AdminUserOut.model_validate(user)

    # ---------- модерация ----------
    def list_decks(self, query: str | None, hidden: bool | None, page: int, size: int) -> Page[DeckOut]:
        rows, total = self.decks.admin_search(query=query, hidden=hidden, offset=(page - 1) * size, limit=size)
        return Page[DeckOut](items=[DeckOut.build(d, n) for d, n in rows], total=total, page=page, size=size)

    def moderate_deck(self, admin: User, deck_id: uuid.UUID, data: DeckModerationIn) -> DeckOut:
        deck = self.decks.get(deck_id)
        if deck is None:
            raise NotFound("Колода не найдена")
        if deck.is_hidden != data.is_hidden:
            deck.is_hidden = data.is_hidden
            self._log(admin, "hide_deck" if data.is_hidden else "unhide_deck", deck.title, data.reason, target_deck_id=deck.id)
            self.uow.commit()
            logger.info("Колода id=%s %s админом id=%s", deck.id, "скрыта" if data.is_hidden else "открыта", admin.id)
        return DeckOut.build(deck, self.cards.count(Card.deck_id == deck.id))

    def delete_deck(self, admin: User, deck_id: uuid.UUID, reason: str = "") -> None:
        deck = self.decks.get(deck_id)
        if deck is None:
            raise NotFound("Колода не найдена")
        self._log(admin, "delete_deck", deck.title, reason, target_deck_id=deck.id)
        self.decks.delete(deck)
        self.uow.commit()
        logger.info("Колода id=%s удалена админом id=%s", deck_id, admin.id)

    def delete_card(self, admin: User, card_id: uuid.UUID, reason: str = "") -> None:
        card = self.cards.get(card_id)
        if card is None:
            raise NotFound("Карточка не найдена")
        self._log(admin, "delete_card", f"{card.deck.title}: {card.front[:80]}", reason,
                  target_deck_id=card.deck_id, target_card_id=card.id)
        self.cards.delete(card)
        self.uow.commit()
        logger.info("Карточка id=%s удалена админом id=%s", card_id, admin.id)

    def actions(self, page: int = 1, size: int = 50) -> Page[ModerationActionOut]:
        rows, total = self.moderation.page((page - 1) * size, size)
        items = [
            ModerationActionOut(
                id=a.id,
                action=a.action,
                admin=UserBrief.model_validate(a.admin) if a.admin else None,
                target_label=a.target_label,
                reason=a.reason,
                created_at=a.created_at,
            )
            for a in rows
        ]
        return Page(items=items, total=total, page=page, size=size)
