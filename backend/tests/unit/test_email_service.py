"""EmailService без базы и без почты: код, попытки, срок действия, ссылка, смена почты."""
import re

import pytest

from app.core.config import Settings
from app.core.errors import Conflict, TooManyRequests, ValidationFailed
from app.core.security import hash_password
from app.models import EmailCodePurpose
from app.services.email_service import EmailService
from app.services.mailer import MemoryMailer
from tests.unit.fakes import FakeClock, FakeEmailCodeRepository, FakeUow, FakeUserRepository, make_user

SETTINGS = Settings(
    email_code_ttl_minutes=15,
    email_resend_seconds=60,
    email_code_max_attempts=5,
    frontend_url="http://site.test",
    _env_file=None,
)


@pytest.fixture
def env():
    user = make_user("anna@example.com", "Анна", password_hash=hash_password("secret-pass-1"), verified=False)
    users = FakeUserRepository(user)
    codes = FakeEmailCodeRepository()
    mailer = MemoryMailer()
    clock = FakeClock()
    service = EmailService(FakeUow(), users, codes, mailer, clock=clock, settings=SETTINGS)
    return service, user, users, codes, mailer, clock


def code_from(mailer: MemoryMailer, address: str) -> str:
    return re.search(r"\b(\d{6})\b", mailer.last_to(address).text).group(1)


def test_code_from_email_activates_account(env):
    service, user, _, codes, mailer, _ = env
    sent = service.send_verification(user, first=True)
    assert sent.email == "anna@example.com" and sent.resend_after_seconds == 60

    letter = mailer.last_to("anna@example.com")
    code = code_from(mailer, "anna@example.com")
    assert code in letter.subject and "http://site.test/verify-email?token=" in letter.text
    # в базе — только хеши: ни кода, ни токена в открытом виде
    assert code not in (codes.items[0].code_hash, codes.items[0].token_hash)

    service.verify_code(user, f" {code[:3]} {code[3:]} ")  # пробелы внутри кода не мешают
    assert user.email_verified


def test_wrong_code_counts_attempts_and_burns_after_five(env):
    service, user, _, _, mailer, _ = env
    service.send_verification(user, first=True)
    right = code_from(mailer, "anna@example.com")
    wrong = "000000" if right != "000000" else "111111"

    with pytest.raises(ValidationFailed) as error:
        service.verify_code(user, wrong)
    assert error.value.fields["code"] == "Неверный код. Осталось попыток: 4"
    for _ in range(4):
        with pytest.raises(ValidationFailed):
            service.verify_code(user, wrong)
    # после пятой ошибки код «сгорел»: даже верный уже не подходит — нужен новый
    with pytest.raises(ValidationFailed) as error:
        service.verify_code(user, right)
    assert error.value.code == "code_expired"
    assert not user.email_verified


def test_code_expires_and_new_code_replaces_old(env):
    service, user, _, _, mailer, clock = env
    service.send_verification(user, first=True)
    old = code_from(mailer, "anna@example.com")

    with pytest.raises(TooManyRequests):  # новый код — не чаще раза в минуту
        service.send_verification(user)
    clock.advance(seconds=61)
    service.send_verification(user)
    new = code_from(mailer, "anna@example.com")
    if old != new:
        with pytest.raises(ValidationFailed):  # старое письмо больше не действует
            service.verify_code(user, old)

    clock.advance(minutes=16)  # код живёт 15 минут
    with pytest.raises(ValidationFailed) as error:
        service.verify_code(user, new)
    assert error.value.code == "code_expired"


def test_link_from_email_works_without_login_and_only_once(env):
    service, user, _, _, mailer, _ = env
    service.send_verification(user, first=True)
    token = re.search(r"token=([\w-]+)", mailer.last_to("anna@example.com").text).group(1)

    result = service.confirm_link(token)
    assert result.purpose == "verify" and user.email_verified
    with pytest.raises(ValidationFailed) as error:
        service.confirm_link(token)
    assert error.value.code == "link_expired"


def test_already_verified_user_gets_no_new_code(env):
    service, user, _, _, _, _ = env
    service.send_verification(user, first=True)
    user.email_verified_at = service.clock()
    with pytest.raises(Conflict):
        service.send_verification(user)


def test_email_change_needs_password_code_and_free_address(env):
    service, user, users, _, mailer, _ = env
    user.email_verified_at = service.clock()
    users.add(make_user("taken@example.com", "Кирилл"))

    with pytest.raises(ValidationFailed) as error:
        service.request_email_change(user, "new@example.com", "wrong-password")
    assert "password" in error.value.fields
    with pytest.raises(Conflict):
        service.request_email_change(user, "Taken@Example.com", "secret-pass-1")

    service.request_email_change(user, "New@Example.com", "secret-pass-1")
    assert user.email == "anna@example.com"  # пока код не введён, почта прежняя
    service.confirm_email_change(user, code_from(mailer, "new@example.com"))
    assert user.email == "new@example.com" and user.email_verified
    # на старый адрес ушло уведомление: если это был не владелец, он узнает
    assert mailer.last_to("anna@example.com").subject == "Почта в MemoCards изменена"


def test_email_change_code_is_not_a_verification_code(env):
    service, user, _, codes, mailer, _ = env
    service.request_email_change(user, "new@example.com", "secret-pass-1")
    assert codes.items[-1].purpose == EmailCodePurpose.CHANGE
    with pytest.raises(ValidationFailed):  # код смены почты не подтверждает регистрацию
        service.verify_code(user, code_from(mailer, "new@example.com"))
