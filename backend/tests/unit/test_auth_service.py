import pytest

from app.core.clock import utcnow
from app.core.errors import Forbidden, TooManyRequests, Unauthorized, ValidationFailed
from app.core.rate_limit import SlidingWindowLimiter
from app.core.security import ACCESS_TOKEN, decode_token, hash_password
from app.models import UserStatus
from app.services.auth_service import AuthService
from tests.unit.fakes import FakeClock, FakeTokenRepository, FakeUow, FakeUserRepository, make_user

PASSWORD = "correct-horse-1"


@pytest.fixture
def user():
    return make_user(password_hash=hash_password(PASSWORD))


@pytest.fixture
def clock():
    # срок действия JWT PyJWT проверяет по настоящим часам, поэтому стартуем от «сейчас»
    return FakeClock(utcnow())


@pytest.fixture
def tokens():
    return FakeTokenRepository()


@pytest.fixture
def service(user, tokens, clock):
    return AuthService(FakeUow(), FakeUserRepository(user), tokens, clock=clock)


class TestLogin:
    def test_success_returns_tokens(self, service, user, clock):
        logged_in, pair = service.login("ANNA@example.com", PASSWORD)

        assert logged_in is user
        assert user.last_login_at == clock.now
        payload = decode_token(pair.access_token, ACCESS_TOKEN)
        assert payload["sub"] == user.id
        assert payload["role"] == "user"

    @pytest.mark.parametrize("email, password", [("anna@example.com", "wrong-pass-1"), ("nobody@example.com", PASSWORD)])
    def test_same_error_for_wrong_password_and_unknown_email(self, service, email, password):
        # одинаковое сообщение не даёт подбирать, какие email зарегистрированы
        with pytest.raises(Unauthorized) as error:
            service.login(email, password)
        assert error.value.code == "invalid_credentials"

    def test_too_many_failed_attempts_close_login_for_a_while(self, user, tokens, clock):
        seconds = [0.0]
        limiter = SlidingWindowLimiter(3, 300, clock=lambda: seconds[0])
        service = AuthService(FakeUow(), FakeUserRepository(user), tokens, clock=clock, login_limiter=limiter)
        for _ in range(3):
            with pytest.raises(Unauthorized):
                service.login(user.email, "wrong-pass-1")
        # даже верный пароль не помогает, пока не прошло окно
        with pytest.raises(TooManyRequests) as error:
            service.login(user.email, PASSWORD)
        assert error.value.code == "too_many_attempts"
        seconds[0] = 301
        assert service.login(user.email, PASSWORD)[0] is user

    def test_successful_login_resets_failed_attempts(self, user, tokens, clock):
        limiter = SlidingWindowLimiter(3, 300)
        service = AuthService(FakeUow(), FakeUserRepository(user), tokens, clock=clock, login_limiter=limiter)
        for _ in range(2):
            with pytest.raises(Unauthorized):
                service.login(user.email, "wrong-pass-1")
        service.login(user.email, PASSWORD)
        assert not limiter.blocked(user.email)

    def test_blocked_user_cannot_login(self, service, user):
        user.status = UserStatus.BLOCKED
        with pytest.raises(Forbidden) as error:
            service.login(user.email, PASSWORD)
        assert error.value.code == "account_blocked"


class TestRefresh:
    def test_rotation_revokes_old_token(self, service, user, tokens):
        _, first = service.login(user.email, PASSWORD)
        second = service.refresh(first.refresh_token)

        assert second.refresh_token != first.refresh_token
        old = [t for t in tokens.items.values() if t.revoked_at is not None]
        assert len(old) == 1 and old[0].replaced_by is not None

    def test_concurrent_refresh_within_grace_is_allowed(self, service, user, clock):
        _, first = service.login(user.email, PASSWORD)
        service.refresh(first.refresh_token)
        clock.advance(seconds=5)
        # вторая вкладка пришла со старым токеном почти одновременно — это не кража
        assert service.refresh(first.refresh_token).access_token

    def test_reuse_after_grace_revokes_everything(self, service, user, tokens, clock):
        _, first = service.login(user.email, PASSWORD)
        service.refresh(first.refresh_token)
        clock.advance(minutes=5)

        with pytest.raises(Unauthorized) as error:
            service.refresh(first.refresh_token)

        assert error.value.code == "token_reused"
        assert all(t.revoked_at is not None for t in tokens.items.values())

    def test_access_token_cannot_be_used_as_refresh(self, service, user):
        _, pair = service.login(user.email, PASSWORD)
        with pytest.raises(Unauthorized) as error:
            service.refresh(pair.access_token)
        assert error.value.code == "invalid_token"


class TestLogout:
    def test_logout_revokes_token_and_is_idempotent(self, service, user, tokens):
        _, pair = service.login(user.email, PASSWORD)
        service.logout(pair.refresh_token)
        service.logout(pair.refresh_token)
        service.logout("garbage-token-value")

        assert all(t.revoked_at is not None for t in tokens.items.values())
        with pytest.raises(Unauthorized):
            service.refresh(pair.refresh_token)


class TestChangePassword:
    @pytest.mark.parametrize(
        "current, new, field",
        [
            ("wrong-pass-1", "new-secret-2", "current_password"),
            (PASSWORD, "short1", "new_password"),
            (PASSWORD, PASSWORD, "new_password"),
        ],
    )
    def test_validation(self, service, user, current, new, field):
        with pytest.raises(ValidationFailed) as error:
            service.change_password(user, current, new)
        assert field in error.value.fields

    def test_success_revokes_other_sessions(self, service, user, tokens):
        _, other_device = service.login(user.email, PASSWORD)
        service.change_password(user, PASSWORD, "new-secret-2")

        with pytest.raises(Unauthorized):
            service.refresh(other_device.refresh_token)
        assert service.login(user.email, "new-secret-2")[0] is user


def test_authenticate_rejects_blocked_user(service, user):
    _, pair = service.login(user.email, PASSWORD)
    user.status = UserStatus.BLOCKED
    with pytest.raises(Forbidden):
        service.authenticate(pair.access_token)
