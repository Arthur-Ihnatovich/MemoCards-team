"""Случайные коды: приглашения в группу и подтверждение почты."""
import hashlib
import hmac
import secrets

from app.core.config import get_settings

# без похожих символов: нет 0/O, 1/I/L
INVITE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
INVITE_CODE_LENGTH = 8

EMAIL_CODE_LENGTH = 6


def new_invite_code() -> str:
    return "".join(secrets.choice(INVITE_ALPHABET) for _ in range(INVITE_CODE_LENGTH))


def normalize_invite_code(code: str) -> str:
    return code.strip().upper().replace("-", "").replace(" ", "")


def new_email_code() -> str:
    """Шестизначный код из письма, например «048213». secrets, а не random: его нельзя предсказать."""
    return "".join(secrets.choice("0123456789") for _ in range(EMAIL_CODE_LENGTH))


def normalize_email_code(code: str) -> str:
    """Человек мог вставить код с пробелами или дефисом («048 213») — оставляем только цифры."""
    return "".join(ch for ch in code if ch.isdigit())


def new_link_token() -> str:
    """Длинный токен для ссылки из письма (/verify-email?token=…): 32 случайных байта."""
    return secrets.token_urlsafe(32)


def secret_digest(value: str) -> str:
    """HMAC-SHA256 от кода или токена с секретом сервера.

    В базе хранится только этот хеш. Обычный SHA-256 от шестизначного кода не спас бы:
    миллион вариантов перебирается за секунду. С секретом сервера перебор без него невозможен.
    """
    key = get_settings().jwt_secret.encode()
    return hmac.new(key, value.encode(), hashlib.sha256).hexdigest()


def same_digest(a: str, b: str) -> bool:
    """Сравнение хешей за одинаковое время (по времени ответа нельзя угадать, сколько символов совпало)."""
    return hmac.compare_digest(a, b)
