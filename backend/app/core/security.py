"""Пароли и JWT-токены (задание 4/2).

Схема авторизации:
1. При входе сервер выдаёт пару токенов:
   - access  — короткоживущий (15 минут), передаётся в заголовке
     `Authorization: Bearer <token>` с каждым запросом;
   - refresh — долгоживущий (7 дней), нужен только чтобы получить новую пару.
2. У access-токена подпись и срок проверяются без базы. Затем сервис всё же читает
   пользователя из базы (AuthService.authenticate), чтобы блокировка действовала сразу.
3. Refresh-токен дополнительно записан в таблицу `refresh_tokens` (по `jti`),
   поэтому его можно отозвать: при выходе, смене пароля, блокировке.
4. При обновлении старый refresh-токен отзывается и выдаётся новый (ротация).
   Повторное использование отозванного токена считается кражей — отзываются
   все токены пользователя.
"""
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.clock import utcnow
from app.core.config import get_settings
from app.core.errors import Unauthorized

ACCESS_TOKEN = "access"
REFRESH_TOKEN = "refresh"

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    """argon2-хеш; соль и параметры алгоритма хранятся внутри самой строки."""
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


@dataclass(frozen=True)
class IssuedRefreshToken:
    token: str
    jti: uuid.UUID
    expires_at: datetime


def create_access_token(user_id: uuid.UUID, role: str, *, now: datetime | None = None) -> str:
    settings = get_settings()
    now = now or utcnow()
    payload = {
        "sub": str(user_id),
        "role": role,
        "type": ACCESS_TOKEN,
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_ttl_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def create_refresh_token(user_id: uuid.UUID, *, now: datetime | None = None) -> IssuedRefreshToken:
    settings = get_settings()
    now = now or utcnow()
    jti = uuid.uuid4()
    expires_at = now + timedelta(days=settings.refresh_token_ttl_days)
    payload = {
        "sub": str(user_id),
        "type": REFRESH_TOKEN,
        "jti": str(jti),
        "iat": now,
        "exp": expires_at,
    }
    token = jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return IssuedRefreshToken(token=token, jti=jti, expires_at=expires_at)


def decode_token(token: str, expected_type: str) -> dict:
    """Проверяет подпись, срок действия и тип токена. Возвращает его содержимое."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "sub", "type"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise Unauthorized("Сессия истекла, войдите снова", code="token_expired") from exc
    except jwt.PyJWTError as exc:
        raise Unauthorized("Недействительный токен", code="invalid_token") from exc

    if payload.get("type") != expected_type:
        raise Unauthorized("Неверный тип токена", code="invalid_token")
    try:
        payload["sub"] = uuid.UUID(payload["sub"])
    except (ValueError, TypeError) as exc:
        raise Unauthorized("Недействительный токен", code="invalid_token") from exc
    return payload
