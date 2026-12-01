import pytest

from app.core.errors import Conflict, Forbidden, NotFound
from app.models import GroupRole, MessageKind
from app.schemas.group import GroupCreate
from app.services.group_service import GroupService
from app.services.notifier import group_channel
from tests.unit.fakes import (
    FakeChatRepository,
    FakeClock,
    FakeDeckService,
    FakeGroupRepository,
    FakeNotifier,
    FakeUow,
    make_deck,
    make_user,
)

OWNER = make_user("owner@example.com", "Марьяна")
MEMBER = make_user("member@example.com", "Кирилл")
STRANGER = make_user("stranger@example.com", "Гость")


@pytest.fixture
def notifier():
    return FakeNotifier()


@pytest.fixture
def chat():
    return FakeChatRepository()


@pytest.fixture
def deck():
    return make_deck(OWNER)


@pytest.fixture
def service(notifier, chat, deck):
    codes = iter(["ABCD2345", "WXYZ6789", "QWER2345"])
    return GroupService(
        FakeUow(),
        FakeGroupRepository(),
        FakeDeckService(deck),
        chat,
        notifier,
        clock=FakeClock(),
        code_factory=lambda: next(codes),
    )


@pytest.fixture
def group(service):
    return service.create(OWNER, GroupCreate(name="ИН-3 · Матан", subject="Математика"))


def test_create_makes_owner_and_subscribes(group, notifier, chat):
    assert group.my_role == GroupRole.OWNER
    assert [m.user.id for m in group.members] == [OWNER.id]
    assert ("subscribe", OWNER.id, group_channel(group.id)) in notifier.subscriptions
    assert chat.items[0].kind == MessageKind.SYSTEM


@pytest.mark.parametrize("code", ["ABCD2345", "abcd-2345", " abcd 2345 "])
def test_join_by_code_normalizes_input(service, group, code):
    joined = service.join(MEMBER, code)
    assert joined.my_role == GroupRole.MEMBER
    assert {m.user.id for m in joined.members} == {OWNER.id, MEMBER.id}


def test_join_publishes_events_and_system_message(service, group, notifier):
    service.join(MEMBER, "ABCD2345")
    assert ("subscribe", MEMBER.id, group_channel(group.id)) in notifier.subscriptions
    assert "member_joined" in notifier.types()
    assert "message" in notifier.types()


def test_join_twice_is_idempotent(service, group, chat):
    service.join(MEMBER, "ABCD2345")
    messages_before = len(chat.items)
    service.join(MEMBER, "ABCD2345")
    assert len(chat.items) == messages_before


def test_wrong_code(service, group):
    with pytest.raises(NotFound) as error:
        service.join(MEMBER, "NOPE0000")
    assert error.value.code == "invite_not_found"


def test_stranger_does_not_see_group(service, group):
    with pytest.raises(NotFound):
        service.detail(STRANGER, group.id)


def test_owner_cannot_leave(service, group):
    with pytest.raises(Conflict):
        service.leave(OWNER, group.id)


def test_member_leaves(service, group, notifier):
    service.join(MEMBER, "ABCD2345")
    service.leave(MEMBER, group.id)
    assert ("unsubscribe", MEMBER.id, group_channel(group.id)) in notifier.subscriptions
    assert "member_left" in notifier.types()


def test_only_owner_removes_members(service, group):
    service.join(MEMBER, "ABCD2345")
    service.join(STRANGER, "ABCD2345")
    with pytest.raises(Forbidden):
        service.remove_member(MEMBER, group.id, STRANGER.id)
    service.remove_member(OWNER, group.id, STRANGER.id)
    assert {m.user.id for m in service.detail(OWNER, group.id).members} == {OWNER.id, MEMBER.id}


def test_regenerate_code_invalidates_old_one(service, group):
    new_code = service.regenerate_code(OWNER, group.id).invite_code
    assert new_code != "ABCD2345"
    with pytest.raises(NotFound):
        service.join(MEMBER, "ABCD2345")


def test_share_only_own_deck(service, group, deck):
    service.join(MEMBER, "ABCD2345")
    with pytest.raises(Forbidden):
        service.share_deck(MEMBER, group.id, deck.id)
    shared = service.share_deck(OWNER, group.id, deck.id)
    assert shared.id == deck.id
    with pytest.raises(Conflict):
        service.share_deck(OWNER, group.id, deck.id)


def test_leaving_member_takes_own_decks(service, group):
    member_deck = make_deck(MEMBER)
    service.decks.decks[member_deck.id] = member_deck
    service.join(MEMBER, "ABCD2345")
    service.share_deck(MEMBER, group.id, member_deck.id)
    service.leave(MEMBER, group.id)
    assert service.detail(OWNER, group.id).decks == []


def test_leaving_member_takes_hidden_decks_too(service, group):
    hidden = make_deck(MEMBER)
    service.decks.decks[hidden.id] = hidden
    service.join(MEMBER, "ABCD2345")
    service.share_deck(MEMBER, group.id, hidden.id)
    hidden.is_hidden = True  # модератор скрыл колоду, пока она была в группе
    service.leave(MEMBER, group.id)
    assert service.groups.list_group_decks(group.id, include_hidden=True) == []
