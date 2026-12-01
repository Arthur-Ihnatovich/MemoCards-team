import logging
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta
from functools import lru_cache

from app.core.clock import utcnow
from app.core.config import get_settings
from app.core.errors import Forbidden, TooManyRequests, Unauthorized, ValidationFailed
from app.core.rate_limit import SlidingWindowLimiter
from app.core.security import (
    ACCESS_TOKEN,
    REFRESH_TOKEN,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models import RefreshToken, User, UserStatus
from app.repositories.user_repository import TokenRepository, UserRepository
from app.schemas.user import TokensOut
from app.services import UnitOfWork
from app.services.user_service import normalize_email, password_problem

logger = logging.getLogger(__name__)

# Если две вкладки одновременно обновляют один и тот же refresh-токен,
# вторая придёт с уже отозванным токеном. Это не кража — даём короткую фору.
ROTATION_GRACE = timedelta(seconds=30)

INVALID_CREDENTIALS = "Неверный email или пароль"


@lru_cache
def _dummy_hash() -> str:
    """Хеш «ничьего» пароля. Если email не найден, пароль всё равно проверяется — с этим хешем:
    ответ занимает столько же времени, и по нему нельзя узнать, зарегистрирован ли email."""
    return hash_password("timing-equalizer-not-a-real-password")


def default_login_limiter() -> SlidingWindowLimiter:
    settings = get_settings()
    return SlidingWindowLimiter(settings.login_rate_limit, settings.login_rate_window_seconds)


# Один на всё приложение: сервисы создаются на каждый запрос, а счётчик попыток должен жить дольше.
login_limiter = default_login_limiter()


class AuthService:
    def __init__(
        self,
        uow: UnitOfWork,
        users: UserRepository,
        tokens: TokenRepository,
        clock: Callable[[], datetime] = utcnow,
        login_limiter: SlidingWindowLimiter | None = None,
    ) -> None:
        self.uow = uow
        self.users = users
        self.tokens = tokens
        self.clock = clock
        # в приложении передаётся общий login_limiter (см. factory.py), в тестах — свой
        self.login_limiter = login_limiter or default_login_limiter()

    # --- выдача токенов ---
    def _issue(self, user: User, now: datetime) -> tuple[TokensOut, uuid.UUID]:
        access = create_access_token(user.id, user.role.value, now=now)
        refresh = create_refresh_token(user.id, now=now)
        self.tokens.add(
            RefreshToken(jti=refresh.jti, user_id=user.id, created_at=now, expires_at=refresh.expires_at)
        )
        tokens = TokensOut(
            access_token=access,
            refresh_token=refresh.token,
            expires_in=get_settings().access_token_ttl_minutes * 60,
        )
        return tokens, refresh.jti

    def issue_tokens(self, user: User) -> TokensOut:
        tokens, _ = self._issue(user, self.clock())
        self.uow.commit()
        return tokens

    # --- вход, обновление, выход ---
    def login(self, email: str, password: str) -> tuple[User, TokensOut]:
        email = normalize_email(email)
        if self.login_limiter.blocked(email):
            logger.warning("Вход временно закрыт: слишком много неудачных попыток")
            raise TooManyRequests(
                "Слишком много неудачных попыток входа. Подождите несколько минут и попробуйте снова",
                code="too_many_attempts",
            )
        user = self.users.get_by_email(email)
        # пароль проверяем всегда (для неизвестного email — с «ничьим» хешем),
        # чтобы время ответа не выдавало, зарегистрирован ли такой email
        password_ok = verify_password(password, user.password_hash if user else _dummy_hash())
        if user is None or not password_ok:
            self.login_limiter.allow(email)  # запоминаем неудачную попытку
            logger.warning("Неудачная попытка входа")
            raise Unauthorized(INVALID_CREDENTIALS, code="invalid_credentials")
        self.login_limiter.reset(email)
        if user.status != UserStatus.ACTIVE:
            logger.warning("Вход заблокированного пользователя id=%s", user.id)
            raise Forbidden("Аккаунт заблокирован администратором", code="account_blocked")

        now = self.clock()
        user.last_login_at = now
        tokens, _ = self._issue(user, now)
        self.uow.commit()
        logger.info("Вход пользователя id=%s", user.id)
        return user, tokens

    def refresh(self, refresh_token: str) -> TokensOut:
        payload = decode_token(refresh_token, REFRESH_TOKEN)
        now = self.clock()
        try:
            jti = uuid.UUID(payload.get("jti", ""))
        except ValueError as exc:
            raise Unauthorized("Недействительный токен", code="invalid_token") from exc

        record = self.tokens.get(jti)
        if record is None or record.user_id != payload["sub"]:
            raise Unauthorized("Недействительный токен", code="invalid_token")

        if record.revoked_at is not None:
            concurrent = record.replaced_by is not None and now - record.revoked_at < ROTATION_GRACE
            if not concurrent:
                logger.warning("Повторное использование refresh-токена, user=%s: отзываем все сессии", record.user_id)
                self.tokens.revoke_all_for_user(record.user_id, now)
                self.uow.commit()
                raise Unauthorized("Сессия недействительна, войдите снова", code="token_reused")

        if record.expires_at <= now:
            raise Unauthorized("Сессия истекла, войдите снова", code="token_expired")

        user = self.users.get(record.user_id)
        if user is None:
            raise Unauthorized("Недействительный токен", code="invalid_token")
        if user.status != UserStatus.ACTIVE:
            raise Forbidden("Аккаунт заблокирован администратором", code="account_blocked")

        tokens, new_jti = self._issue(user, now)
        if record.revoked_at is None:
            record.revoked_at = now
            record.replaced_by = new_jti
        self.uow.commit()
        logger.info("Обновлены токены пользователя id=%s", user.id)
        return tokens

    def logout(self, refresh_token: str) -> None:
        """Выход: отзываем refresh-токен. Повторный выход — не ошибка."""
        try:
            payload = decode_token(refresh_token, REFRESH_TOKEN)
            record = self.tokens.get(uuid.UUID(payload.get("jti", "")))
        except (Unauthorized, ValueError):
            return
        if record is not None and record.revoked_at is None:
            record.revoked_at = self.clock()
            self.uow.commit()
            logger.info("Выход пользователя id=%s", record.user_id)

    def change_password(self, user: User, current_password: str, new_password: str) -> TokensOut:
        if not verify_password(current_password, user.password_hash):
            raise ValidationFailed(fields={"current_password": "Неверный текущий пароль"})
        if issue := password_problem(new_password, user.email):
            raise ValidationFailed(fields={"new_password": issue})
        if current_password == new_password:
            raise ValidationFailed(fields={"new_password": "Новый пароль совпадает с текущим"})

        now = self.clock()
        user.password_hash = hash_password(new_password)
        # все остальные устройства выходят из аккаунта, текущее получает новую пару токенов
        self.tokens.revoke_all_for_user(user.id, now)
        tokens, _ = self._issue(user, now)
        self.uow.commit()
        logger.info("Пользователь id=%s сменил пароль", user.id)
        return tokens

    # --- проверка access-токена ---
    def authenticate(self, access_token: str) -> User:
        payload = decode_token(access_token, ACCESS_TOKEN)
        user = self.users.get(payload["sub"])
        if user is None:
            raise Unauthorized("Пользователь не найден", code="invalid_token")
        if user.status != UserStatus.ACTIVE:
            raise Forbidden("Аккаунт заблокирован администратором", code="account_blocked")
        return user
