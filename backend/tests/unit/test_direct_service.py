"""Личные сообщения без базы: кому можно писать, доставка, прочтение, «Поддержка»."""
import pytest

from app.core.config import Settings
from app.core.errors import Forbidden, NotFound
from app.core.rate_limit import SlidingWindowLimiter
from app.models import GroupMember, GroupRole, StudyGroup, UserRole
from app.schemas.chat import MessageIn
from app.services.attachments import AttachmentBuilder
from app.services.direct_service import DirectChatService
from tests.unit.fakes import (
    FakeCardRepository,
    FakeChatRepository,
    FakeClock,
    FakeDeckService,
    FakeGroupRepository,
    FakeNotifier,
    FakeUow,
    FakeUploadRepository,
    FakeUserRepository,
    make_user,
)



@pytest.fixture
def env():
    admin = make_user("admin@example.com", "Поддержка", role=UserRole.ADMIN)
    anna = make_user("anna@example.com", "Анна")
    kirill = make_user("kirill@example.com", "Кирилл")
    stranger = make_user("stranger@example.com", "Незнакомец")
    users = FakeUserRepository(admin, anna, kirill, stranger)
    groups = FakeGroupRepository()
    group = groups.add(StudyGroup(name="Матан", subject="", description="", owner_id=anna.id, invite_code="ABCD2345"))
    groups.add_member(GroupMember(group=group, user=anna, role=GroupRole.OWNER))
    groups.add_member(GroupMember(group=group, user=kirill, role=GroupRole.MEMBER))
    chat = FakeChatRepository()
    notifier = FakeNotifier()
    clock = FakeClock()
    service = DirectChatService(
        FakeUow(),
        chat,
        users,
        groups,
        AttachmentBuilder(FakeDeckService(), FakeCardRepository(), FakeUploadRepository()),
        notifier,
        limiter=SlidingWindowLimiter(100, 1),
        clock=clock,
        settings=Settings(support_email="", _env_file=None),
    )
    return service, notifier, clock, {"admin": admin, "anna": anna, "kirill": kirill, "stranger": stranger}


def test_who_can_write_to_whom(env):
    service, _, _, p = env
    assert service.can_write(p["anna"], p["kirill"])  # общая группа
    assert service.can_write(p["stranger"], p["admin"])  # в поддержку пишет любой
    assert service.can_write(p["admin"], p["stranger"])  # и поддержка отвечает любому
    assert not service.can_write(p["stranger"], p["anna"])  # незнакомцу — нельзя (защита от спама)
    assert not service.can_write(p["anna"], p["anna"])  # самому себе — тоже

    with pytest.raises(Forbidden):
        service.post(p["stranger"], p["anna"].id, MessageIn(body="Купите курс"))
    with pytest.raises(NotFound):  # о постороннем человеке ничего не рассказываем
        service.peer(p["stranger"], p["anna"].id)


def test_message_goes_to_recipient_and_other_tabs_of_sender(env):
    service, notifier, _, p = env
    out = service.post(p["anna"], p["kirill"].id, MessageIn(body="Привет! $e^{i\\pi}+1=0$", client_id="tmp-1"))
    assert out.recipient_id == p["kirill"].id and out.client_id == "tmp-1"
    delivered = [(user_id, kind) for user_id, kind, _ in notifier.direct]
    assert (p["kirill"].id, "direct_message") in delivered
    assert (p["anna"].id, "direct_message") in delivered


def test_offline_recipient_sees_unread_and_read_receipt_goes_back(env):
    service, notifier, clock, p = env
    service.post(p["anna"], p["kirill"].id, MessageIn(body="Ты где?"))
    clock.advance(minutes=1)
    service.post(p["anna"], p["kirill"].id, MessageIn(body="Ау"))

    kirill_dialogs = service.dialogs(p["kirill"])
    with_anna = next(d for d in kirill_dialogs if d.peer.user.id == p["anna"].id)
    assert with_anna.unread_count == 2 and with_anna.last_message.body == "Ау"
    assert service.unread_total(p["kirill"]) == 2

    assert service.mark_read(p["kirill"], p["anna"].id) == 2
    assert service.unread_total(p["kirill"]) == 0
    assert (p["anna"].id, "direct_read") in [(u, k) for u, k, _ in notifier.direct]  # Анна увидит «прочитано»


def test_support_is_always_in_the_dialog_list(env):
    service, _, _, p = env
    dialogs = service.dialogs(p["stranger"])
    assert dialogs[0].peer.is_support and dialogs[0].last_message is None
    # у самой поддержки «Поддержки» в списке нет
    assert all(not d.peer.is_support for d in service.dialogs(p["admin"]))


def test_after_first_message_conversation_stays_open(env):
    service, _, clock, p = env
    service.post(p["admin"], p["stranger"].id, MessageIn(body="Здравствуйте! Чем помочь?"))
    clock.advance(seconds=30)
    # незнакомец не в группе с админом, но переписка уже есть — отвечать можно
    service.post(p["stranger"], p["admin"].id, MessageIn(body="Не приходит письмо"))
    history = service.history(p["stranger"], p["admin"].id)
    assert [m.body for m in history.items] == ["Здравствуйте! Чем помочь?", "Не приходит письмо"]


def test_contacts_are_classmates_and_support(env):
    service, _, _, p = env
    names = [c.user.display_name for c in service.contacts(p["anna"])]
    assert names == ["Поддержка", "Кирилл"]
    assert [c.user.display_name for c in service.contacts(p["anna"], "кир")] == ["Кирилл"]
