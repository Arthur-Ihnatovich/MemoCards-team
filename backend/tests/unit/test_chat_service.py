"""ChatService без базы: кто может писать и удалять, защита от спама, события для WebSocket."""
import pytest

from app.core.errors import Forbidden, NotFound, TooManyRequests
from app.core.rate_limit import SlidingWindowLimiter
from app.models import GroupMember, GroupRole, StudyGroup
from app.schemas.chat import MessageIn
from app.services.attachments import AttachmentBuilder
from app.services.chat_service import ChatService
from app.services.notifier import group_channel
from tests.unit.fakes import (
    FakeCardRepository,
    FakeChatRepository,
    FakeClock,
    FakeDeckService,
    FakeGroupRepository,
    FakeNotifier,
    FakeUow,
    FakeUploadRepository,
    make_user,
)

OWNER = make_user("owner@example.com", "Марьяна")
MEMBER = make_user("member@example.com", "Кирилл")
STRANGER = make_user("stranger@example.com", "Гость")


@pytest.fixture
def env():
    groups = FakeGroupRepository()
    group = groups.add(StudyGroup(name="Матан", subject="", description="", owner_id=OWNER.id, invite_code="ABCD2345"))
    groups.add_member(GroupMember(group=group, user=OWNER, role=GroupRole.OWNER))
    groups.add_member(GroupMember(group=group, user=MEMBER, role=GroupRole.MEMBER))
    notifier = FakeNotifier()
    seconds = [0.0]
    service = ChatService(
        FakeUow(),
        FakeChatRepository(),
        groups,
        AttachmentBuilder(FakeDeckService(), FakeCardRepository(), FakeUploadRepository()),
        notifier,
        limiter=SlidingWindowLimiter(2, 5, clock=lambda: seconds[0]),
        clock=FakeClock(),
    )
    return service, group, notifier, seconds


def test_member_message_goes_to_everyone_in_the_group(env):
    service, group, notifier, _ = env
    out = service.post(MEMBER, group.id, MessageIn(body="Привет! $x^2$", client_id="tmp-1"))
    assert out.body == "Привет! $x^2$" and out.client_id == "tmp-1"
    assert notifier.events[-1][:2] == (group_channel(group.id), "message")


def test_stranger_cannot_see_or_write(env):
    service, group, _, _ = env
    with pytest.raises(NotFound):  # чужая группа выглядит как несуществующая
        service.post(STRANGER, group.id, MessageIn(body="спам"))


def test_flood_is_limited(env):
    service, group, _, seconds = env
    service.post(MEMBER, group.id, MessageIn(body="1"))
    service.post(MEMBER, group.id, MessageIn(body="2"))
    with pytest.raises(TooManyRequests):
        service.post(MEMBER, group.id, MessageIn(body="3"))
    seconds[0] = 6  # окно прошло — снова можно
    service.post(MEMBER, group.id, MessageIn(body="4"))


def test_who_can_delete_a_message(env):
    service, group, notifier, _ = env
    by_owner = service.post(OWNER, group.id, MessageIn(body="от владельца"))
    by_member = service.post(MEMBER, group.id, MessageIn(body="от участника"))

    with pytest.raises(Forbidden):  # участник не удаляет чужие сообщения
        service.delete(MEMBER, by_owner.id)
    service.delete(OWNER, by_member.id)  # владелец группы — может

    assert notifier.events[-1][1] == "message_deleted"
    assert service.chat.get(by_member.id).deleted_at is not None
