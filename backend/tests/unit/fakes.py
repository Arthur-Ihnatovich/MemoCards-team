"""Фейковые зависимости для модульных тестов: всё хранится в памяти.

Сервисы получают зависимости через конструктор, поэтому в тестах вместо
настоящих репозиториев (SQL) можно подставить эти простые классы.
"""
import uuid
from datetime import datetime, timedelta, timezone

from app.core.sm2 import DEFAULT_EASE, CardState
from app.models import (
    Card,
    CardProgress,
    ChatMessage,
    Deck,
    DeckVisibility,
    EmailCode,
    GroupDeck,
    GroupMember,
    RefreshToken,
    ReviewLog,
    Room,
    RoomStatus,
    StudyGroup,
    Upload,
    User,
    UserRole,
    UserStatus,
)

T0 = datetime(2026, 11, 9, 12, 0, tzinfo=timezone.utc)


class FakeClock:
    def __init__(self, now: datetime = T0) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **kwargs) -> None:
        self.now += timedelta(**kwargs)


class FakeUow:
    def __init__(self) -> None:
        self.commits = 0
        self.rollbacks = 0

    def commit(self) -> None:
        self.commits += 1

    def rollback(self) -> None:
        self.rollbacks += 1


def make_user(
    email: str = "anna@example.com",
    name: str = "Анна",
    role: UserRole = UserRole.USER,
    status: UserStatus = UserStatus.ACTIVE,
    password_hash: str = "x",
    verified: bool = True,
) -> User:
    return User(
        id=uuid.uuid4(),
        email=email,
        display_name=name,
        password_hash=password_hash,
        role=role,
        status=status,
        daily_new_limit=20,
        daily_review_limit=200,
        timezone="Europe/Minsk",
        created_at=T0,
        email_verified_at=T0 if verified else None,
    )


class FakeUserRepository:
    def __init__(self, *users: User) -> None:
        self.items: dict[uuid.UUID, User] = {u.id: u for u in users}

    def get(self, user_id):
        return self.items.get(user_id)

    def get_by_email(self, email):
        return next((u for u in self.items.values() if u.email == email), None)

    def add(self, user: User) -> User:
        user.id = user.id or uuid.uuid4()
        user.created_at = user.created_at or T0
        user.role = user.role or UserRole.USER
        user.status = user.status or UserStatus.ACTIVE
        self.items[user.id] = user
        return user

    def first_admin(self):
        admins = [u for u in self.items.values() if u.role == UserRole.ADMIN and u.status == UserStatus.ACTIVE]
        return min(admins, key=lambda u: u.created_at) if admins else None


class FakeEmailCodeRepository:
    def __init__(self) -> None:
        self.items: list[EmailCode] = []

    def add(self, code: EmailCode) -> EmailCode:
        code.id = code.id or uuid.uuid4()
        code.attempts = code.attempts or 0
        self.items.append(code)
        return code

    def latest_active(self, user_id, purpose, now):
        active = [
            c for c in self.items
            if c.user_id == user_id and c.purpose == purpose and c.used_at is None and c.expires_at > now
        ]
        return max(active, key=lambda c: c.created_at) if active else None

    def get_by_token_hash(self, token_hash):
        return next((c for c in self.items if c.token_hash == token_hash), None)

    def last_created_at(self, user_id, purpose):
        times = [c.created_at for c in self.items if c.user_id == user_id and c.purpose == purpose]
        return max(times) if times else None

    def close_active(self, user_id, purpose, now) -> int:
        count = 0
        for c in self.items:
            if c.user_id == user_id and c.purpose == purpose and c.used_at is None:
                c.used_at = now
                count += 1
        return count


class FakeUploadRepository:
    def __init__(self) -> None:
        self.items: dict[uuid.UUID, Upload] = {}

    def add(self, upload: Upload) -> Upload:
        self.items[upload.id] = upload
        return upload

    def get(self, upload_id):
        return self.items.get(upload_id)

    def delete(self, upload: Upload) -> None:
        self.items.pop(upload.id, None)


class FakeTokenRepository:
    def __init__(self) -> None:
        self.items: dict[uuid.UUID, RefreshToken] = {}

    def add(self, token: RefreshToken) -> None:
        self.items[token.jti] = token

    def get(self, jti):
        return self.items.get(jti)

    def revoke_all_for_user(self, user_id, now) -> int:
        count = 0
        for token in self.items.values():
            if token.user_id == user_id and token.revoked_at is None:
                token.revoked_at = now
                count += 1
        return count


class FakeNotifier:
    """Запоминает все события, чтобы тест мог их проверить."""

    def __init__(self) -> None:
        self.events: list[tuple[str, str, dict]] = []
        self.subscriptions: list[tuple[str, uuid.UUID, str]] = []
        self.direct: list[tuple[uuid.UUID, str, dict]] = []
        self.online: dict[str, set[uuid.UUID]] = {}

    def publish(self, channel, event_type, payload):
        self.events.append((channel, event_type, payload))

    def send_to_user(self, user_id, event_type, payload):
        self.direct.append((user_id, event_type, payload))

    def subscribe(self, user_id, channel):
        self.subscriptions.append(("subscribe", user_id, channel))

    def unsubscribe(self, user_id, channel):
        self.subscriptions.append(("unsubscribe", user_id, channel))

    def close_channel(self, channel):
        self.subscriptions.append(("close", None, channel))

    def kick_user(self, user_id):
        self.direct.append((user_id, "kick", {}))

    def online_user_ids(self, channel):
        return self.online.get(channel, set())

    def is_online(self, user_id):
        return any(user_id in ids for ids in self.online.values())

    def stats(self):
        return {"connections": 0, "users": 0}

    def types(self) -> list[str]:
        return [event_type for _, event_type, _ in self.events]


class FakeGroupRepository:
    def __init__(self) -> None:
        self.groups: dict[uuid.UUID, StudyGroup] = {}
        self.members: dict[tuple[uuid.UUID, uuid.UUID], GroupMember] = {}
        self.links: dict[tuple[uuid.UUID, uuid.UUID], GroupDeck] = {}

    def get(self, group_id):
        return self.groups.get(group_id)

    def get_by_code(self, code):
        return next((g for g in self.groups.values() if g.invite_code == code), None)

    def code_exists(self, code):
        return self.get_by_code(code) is not None

    def add(self, group):
        group.id = group.id or uuid.uuid4()
        self.groups[group.id] = group
        return group

    def delete(self, group):
        self.groups.pop(group.id, None)

    def get_member(self, group_id, user_id):
        return self.members.get((group_id, user_id))

    def add_member(self, member):
        member.group_id = member.group.id
        member.user_id = member.user.id
        self.members[(member.group_id, member.user_id)] = member
        return member

    def remove_member(self, member):
        self.members.pop((member.group_id, member.user_id), None)

    def list_members(self, group_id):
        return [m for (gid, _), m in self.members.items() if gid == group_id]

    def member_counts(self, group_ids):
        return {gid: len(self.list_members(gid)) for gid in group_ids}

    def memberships_for_user(self, user_id):
        return [m for (_, uid), m in self.members.items() if uid == user_id]

    def get_group_deck(self, group_id, deck_id):
        return self.links.get((group_id, deck_id))

    def add_group_deck(self, link):
        self.links[(link.group_id, link.deck_id)] = link

    def remove_group_deck(self, link):
        self.links.pop((link.group_id, link.deck_id), None)

    def list_group_decks(self, group_id, include_hidden=False):
        return [
            (link, 0)
            for (gid, _), link in self.links.items()
            if gid == group_id and (include_hidden or not link.deck.is_hidden)
        ]

    def unread_counts(self, user_id):
        return {}

    def last_messages(self, group_ids):
        return {}

    def mark_read(self, member, now):
        member.last_read_at = now

    def share_group(self, user_a, user_b) -> bool:
        groups_a = {gid for (gid, uid) in self.members if uid == user_a}
        return any(gid in groups_a for (gid, uid) in self.members if uid == user_b)

    def classmates(self, user_id, query=None, limit=20):
        mine = {gid for (gid, uid) in self.members if uid == user_id}
        people = {m.user.id: m.user for (gid, uid), m in self.members.items() if gid in mine and uid != user_id}
        result = sorted(people.values(), key=lambda u: u.display_name)
        if query:
            result = [u for u in result if query.lower() in u.display_name.lower()]
        return result[:limit]


class FakeChatRepository:
    def __init__(self) -> None:
        self.items: list[ChatMessage] = []

    def add(self, message):
        message.id = message.id or uuid.uuid4()
        self.items.append(message)
        return message

    def get(self, message_id):
        return next((m for m in self.items if m.id == message_id), None)

    # --- личные сообщения ---
    def _pair(self, a, b):
        return [m for m in self.items if m.recipient_id is not None and {m.sender_id, m.recipient_id} == {a, b}]

    def has_direct_conversation(self, a, b) -> bool:
        return bool(self._pair(a, b))

    def direct_history(self, a, b, before, limit, before_id=None):
        rows = sorted(self._pair(a, b), key=lambda m: m.created_at, reverse=True)
        if before is not None:
            rows = [m for m in rows if m.created_at < before]
        return rows[:limit]

    def dialogs(self, user_id):
        last: dict = {}
        for m in sorted(self.items, key=lambda m: m.created_at):
            if m.recipient_id is None or user_id not in (m.sender_id, m.recipient_id):
                continue
            peer = m.recipient_id if m.sender_id == user_id else m.sender_id
            last[peer] = m
        return list(last.items())

    def unread_direct_counts(self, user_id):
        counts: dict = {}
        for m in self.items:
            if m.recipient_id == user_id and m.read_at is None and m.deleted_at is None:
                counts[m.sender_id] = counts.get(m.sender_id, 0) + 1
        return counts

    def mark_direct_read(self, user_id, peer_id, now) -> int:
        count = 0
        for m in self.items:
            if m.recipient_id == user_id and m.sender_id == peer_id and m.read_at is None:
                m.read_at = now
                count += 1
        return count


class FakeDeckService:
    """Минимальная замена DeckService для GroupService и StudyService."""

    def __init__(self, *decks: Deck) -> None:
        self.decks = {d.id: d for d in decks}

    def get_viewable(self, user, deck_id):
        from app.core.errors import NotFound

        deck = self.decks.get(deck_id)
        if deck is None:
            raise NotFound("Колода не найдена")
        return deck

    def get_editable(self, user, deck_id):
        from app.core.errors import Forbidden, NotFound

        deck = self.decks.get(deck_id)
        if deck is None:
            raise NotFound("Колода не найдена")
        if deck.owner_id != user.id:
            raise Forbidden("Изменять колоду может только её автор")
        return deck

    def card_count(self, deck_id):
        return 0


def make_deck(owner: User, visibility: DeckVisibility = DeckVisibility.PRIVATE, hidden: bool = False) -> Deck:
    deck = Deck(
        id=uuid.uuid4(),
        owner_id=owner.id,
        title="Матанализ",
        description="",
        visibility=visibility,
        is_hidden=hidden,
        created_at=T0,
        updated_at=T0,
    )
    deck.owner = owner
    deck.tags = []
    return deck


def make_card(deck: Deck, position: int = 0, front: str = "Вопрос", back: str = "Ответ") -> Card:
    return Card(
        id=uuid.uuid4(),
        deck_id=deck.id,
        front=f"{front} {position}",
        back=f"{back} {position}",
        position=position,
        created_at=T0,
        updated_at=T0,
    )


class FakeCardRepository:
    def __init__(self, *cards: Card) -> None:
        self.items = {c.id: c for c in cards}

    def get(self, card_id):
        return self.items.get(card_id)

    def list_by_deck(self, deck_id):
        return sorted((c for c in self.items.values() if c.deck_id == deck_id), key=lambda c: c.position)


class FakeRoomRepository:
    """Соревновательные комнаты в словаре; игроки лежат прямо в room.players."""

    def __init__(self) -> None:
        self.items: dict[uuid.UUID, Room] = {}

    def add(self, room):
        room.id = room.id or uuid.uuid4()
        self.items[room.id] = room
        return room

    def get(self, room_id):
        return self.items.get(room_id)

    def get_player(self, room_id, user_id):
        room = self.items.get(room_id)
        return next((p for p in room.players if p.user_id == user_id), None) if room else None

    def list_for_group(self, group_id, finished_limit=10):
        return [r for r in self.items.values() if r.group_id == group_id]

    def active_room_ids_for_user(self, user_id):
        return [
            r.id
            for r in self.items.values()
            if r.status in (RoomStatus.WAITING, RoomStatus.RUNNING) and any(p.user_id == user_id for p in r.players)
        ]

    def unfinished(self):
        return [r for r in self.items.values() if r.status in (RoomStatus.WAITING, RoomStatus.RUNNING)]

    def leaderboard(self, group_id, limit=20):
        totals: dict = {}
        for room in self.items.values():
            if room.group_id != group_id or room.status != RoomStatus.FINISHED:
                continue
            for p in room.players:
                user, score, wins, games = totals.get(p.user_id, (p.user, 0, 0, 0))
                totals[p.user_id] = (user, score + p.score, wins + int(p.place == 1 and p.score > 0), games + 1)
        return sorted(totals.values(), key=lambda row: (-row[1], -row[2]))[:limit]


LEARNING_STATES = (CardState.LEARNING, CardState.RELEARNING)


class FakeStudyRepository:
    """Состояния карточек и журнал ответов — в словарях; запросы — обычными циклами Python."""

    def __init__(self, *cards: Card) -> None:
        self.cards = {c.id: c for c in cards}
        self.progress: dict[tuple[uuid.UUID, uuid.UUID], CardProgress] = {}
        self.logs: list[ReviewLog] = []
        self._next_log_id = 1

    # --- состояние карточек ---
    def get_progress(self, user_id, card_id):
        return self.progress.get((user_id, card_id))

    def get_or_create_progress(self, user_id, card_id, now):
        key = (user_id, card_id)
        if key not in self.progress:
            self.progress[key] = CardProgress(
                user_id=user_id, card_id=card_id, state=CardState.NEW, step=0, ease=DEFAULT_EASE,
                interval_days=0, repetitions=0, lapses=0, is_leech=False, due_at=now,
                last_reviewed_at=None, created_at=now,
            )
        return self.progress[key]

    def put(self, user_id, card, **values) -> CardProgress:
        """Для тестов: сразу положить карточку в нужное состояние."""
        progress = CardProgress(
            user_id=user_id, card_id=card.id, step=0, ease=DEFAULT_EASE, interval_days=0, repetitions=0,
            lapses=0, is_leech=False, last_reviewed_at=None, created_at=T0 - timedelta(days=30),
        )
        for field, value in values.items():
            setattr(progress, field, value)
        self.progress[(user_id, card.id)] = progress
        return progress

    def delete_progress(self, progress):
        del self.progress[(progress.user_id, progress.card_id)]

    def add_log(self, log):
        log.id = self._next_log_id
        self._next_log_id += 1
        self.logs.append(log)

    def lock_history(self, user_id):
        pass  # модульные тесты работают в одном потоке

    def last_log(self, user_id, review_id=None):
        logs = [log for log in self.logs if log.user_id == user_id]
        if review_id is not None:
            target = next((log for log in logs if log.id == review_id), None)
            if target is None or target.card_id is None:
                return None
            logs = [log for log in logs if log.card_id == target.card_id]
        return logs[-1] if logs else None

    def delete_log(self, log):
        self.logs.remove(log)

    # --- очередь ---
    def _rows(self, user_id, deck_id=None):
        for (uid, card_id), progress in self.progress.items():
            card = self.cards[card_id]
            if uid == user_id and (deck_id is None or card.deck_id == deck_id):
                yield card, progress

    def learning_cards(self, user_id, deck_id, until):
        rows = [(c, p) for c, p in self._rows(user_id, deck_id) if p.state in LEARNING_STATES and p.due_at <= until]
        return sorted(rows, key=lambda row: row[1].due_at)

    def review_cards(self, user_id, deck_id, until, limit):
        rows = [(c, p) for c, p in self._rows(user_id, deck_id) if p.state == CardState.REVIEW and p.due_at < until]
        return sorted(rows, key=lambda row: row[1].due_at)[:limit]

    def new_cards(self, user_id, deck_id, limit):
        fresh = [c for c in self.cards.values() if c.deck_id == deck_id and (user_id, c.id) not in self.progress]
        return sorted(fresh, key=lambda c: c.position)[:limit]

    def count_introduced_since(self, user_id, since):
        return sum(1 for _, p in self._rows(user_id) if p.created_at >= since)

    def count_answers_since(self, user_id, since, state=None):
        return sum(
            1 for log in self.logs
            if log.user_id == user_id and log.reviewed_at >= since and (state is None or log.state == state)
        )

    def due_by_deck(self, user_id, until):
        result: dict[uuid.UUID, int] = {}
        for card, p in self._rows(user_id):
            if p.state != CardState.NEW and p.due_at < until:
                result[card.deck_id] = result.get(card.deck_id, 0) + 1
        return result

    def new_by_deck(self, user_id, deck_ids):
        return {
            deck_id: sum(1 for c in self.cards.values() if c.deck_id == deck_id and (user_id, c.id) not in self.progress)
            for deck_id in deck_ids
        }
