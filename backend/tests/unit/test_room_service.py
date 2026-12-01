"""RoomService без базы: кто может открыть, войти и начать соревнование, как сохраняются итоги."""
import random

import pytest

from app.core.errors import Conflict, Forbidden, NotFound
from app.models import GroupMember, GroupRole, RoomStatus, StudyGroup
from app.schemas.room import RoomCreate
from app.services.contest import NullContestEngine
from app.services.notifier import group_channel, room_channel
from app.services.room_service import RoomService
from tests.unit.fakes import (
    FakeCardRepository,
    FakeChatRepository,
    FakeClock,
    FakeDeckService,
    FakeGroupRepository,
    FakeNotifier,
    FakeRoomRepository,
    FakeUow,
    make_card,
    make_deck,
    make_user,
)

HOST = make_user("host@example.com", "Марьяна")
NAMES = ["Кирилл", "Дарья", "Олег", "Вера", "Глеб"]
MEMBERS = [make_user(f"m{i}@example.com", name) for i, name in enumerate(NAMES)]
STRANGER = make_user("stranger@example.com", "Гость")


class Env:
    def __init__(self, cards: int = 6) -> None:
        self.groups = FakeGroupRepository()
        self.group = self.groups.add(
            StudyGroup(name="Матан", subject="", description="", owner_id=HOST.id, invite_code="ABCD2345")
        )
        self.groups.add_member(GroupMember(group=self.group, user=HOST, role=GroupRole.OWNER))
        for person in MEMBERS:
            self.groups.add_member(GroupMember(group=self.group, user=person, role=GroupRole.MEMBER))
        self.deck = make_deck(HOST)
        self.rooms = FakeRoomRepository()
        self.chat = FakeChatRepository()
        self.notifier = FakeNotifier()
        self.engine = NullContestEngine()
        self.service = RoomService(
            FakeUow(),
            self.rooms,
            self.groups,
            FakeDeckService(self.deck),
            FakeCardRepository(*(make_card(self.deck, i) for i in range(cards))),
            self.chat,
            self.notifier,
            self.engine,
            rng=random.Random(1),
            clock=FakeClock(),
        )

    def open(self, **settings):
        return self.service.create(HOST, self.group.id, RoomCreate(deck_id=self.deck.id, **settings))


@pytest.fixture
def env():
    return Env()


def test_opening_a_room_invites_the_group(env):
    room = env.open(question_count=5)
    assert room.status == RoomStatus.WAITING and [p.user.display_name for p in room.players] == ["Марьяна"]
    assert ("subscribe", HOST.id, room_channel(room.id)) in env.notifier.subscriptions
    invite = env.chat.items[-1]
    assert invite.attachment["event"] == "room_opened" and invite.attachment["room_id"] == str(room.id)
    assert (group_channel(env.group.id), "rooms_changed") in [(c, t) for c, t, _ in env.notifier.events]


def test_strangers_and_small_decks_are_refused():
    env = Env(cards=3)
    with pytest.raises(NotFound):
        env.service.create(STRANGER, env.group.id, RoomCreate(deck_id=env.deck.id))
    with pytest.raises(Conflict) as error:
        env.open()
    assert error.value.code == "not_enough_cards"


def test_join_is_limited_to_five_players_before_the_start(env):
    room = env.open()
    for person in MEMBERS[:4]:
        room = env.service.join(person, room.id)
    assert len(room.players) == 5
    assert len(env.service.join(MEMBERS[0], room.id).players) == 5  # повторный вход ничего не ломает
    with pytest.raises(Conflict) as error:
        env.service.join(MEMBERS[4], room.id)
    assert error.value.code == "room_full"
    with pytest.raises(NotFound):
        env.service.join(STRANGER, room.id)


def test_only_the_host_starts_and_needs_two_players(env):
    room = env.open(question_count=4, seconds_per_question=10)
    with pytest.raises(Conflict) as error:
        env.service.start(HOST, room.id)
    assert error.value.code == "not_enough_players"
    env.service.join(MEMBERS[0], room.id)
    with pytest.raises(Forbidden):
        env.service.start(MEMBERS[0], room.id)

    started = env.service.start(HOST, room.id)
    assert started.status == RoomStatus.RUNNING
    plan = env.engine.plans[0]
    assert len(plan.questions) == 4 and plan.seconds_per_question == 10
    assert plan.player_ids == [HOST.id, MEMBERS[0].id]
    assert all(len(q.options) == 4 for q in plan.questions)
    with pytest.raises(Conflict):  # после старта войти нельзя
        env.service.join(MEMBERS[1], room.id)
    with pytest.raises(Conflict):  # и выйти тоже
        env.service.leave(MEMBERS[0], room.id)


def test_leaving_before_the_start(env):
    room = env.open()
    env.service.join(MEMBERS[0], room.id)
    env.service.leave(MEMBERS[0], room.id)
    assert [p.user.display_name for p in env.service.detail(HOST, room.id).players] == ["Марьяна"]
    env.service.leave(HOST, room.id)  # организатор ушёл — комната закрыта
    assert env.service.detail(HOST, room.id).status == RoomStatus.CANCELLED
    assert ("close", None, room_channel(room.id)) in env.notifier.subscriptions


def test_finish_saves_places_and_announces_the_winner(env):
    room = env.open()
    env.service.join(MEMBERS[0], room.id)
    env.service.join(MEMBERS[1], room.id)
    env.service.start(HOST, room.id)

    result = env.service.finish(room.id, {HOST.id: (900, 1), MEMBERS[0].id: (1700, 2), MEMBERS[1].id: (900, 1)})
    assert result.status == RoomStatus.FINISHED
    assert [(p.user.display_name, p.place) for p in result.players] == [("Кирилл", 1), ("Марьяна", 2), ("Дарья", 2)]
    news = env.chat.items[-1]
    assert news.attachment["event"] == "room_finished" and news.attachment["name"] == "Кирилл"
    assert news.attachment["score"] == 1700
    assert env.service.finish(room.id, {}).players[0].score == 1700  # повторный вызов ничего не меняет

    board = env.service.leaderboard(MEMBERS[1], env.group.id)
    assert [(row.user.display_name, row.score, row.wins) for row in board][0] == ("Кирилл", 1700, 1)


def test_nobody_wins_without_points(env):
    room = env.open()
    env.service.join(MEMBERS[0], room.id)
    env.service.start(HOST, room.id)
    result = env.service.finish(room.id, {})  # никто не ответил
    assert [p.place for p in result.players] == [1, 1]
    assert env.chat.items[-1].attachment["event"] == "room_no_winner"
    assert all(row.wins == 0 for row in env.service.leaderboard(HOST, env.group.id))


def test_restart_cancels_games_in_progress(env):
    waiting = env.open()
    running = env.open()
    env.service.join(MEMBERS[0], running.id)
    env.service.start(HOST, running.id)
    assert env.service.cancel_unfinished() == 2
    assert env.service.detail(HOST, waiting.id).status == RoomStatus.CANCELLED
    assert env.service.detail(HOST, running.id).status == RoomStatus.CANCELLED


def test_abort_closes_only_a_running_room(env):
    room = env.open()
    env.service.abort(room.id)  # игра ещё не началась — ничего не делаем
    assert env.service.detail(HOST, room.id).status == RoomStatus.WAITING
    env.service.join(MEMBERS[0], room.id)
    env.service.start(HOST, room.id)
    env.service.abort(room.id)
    assert env.service.detail(HOST, room.id).status == RoomStatus.CANCELLED
