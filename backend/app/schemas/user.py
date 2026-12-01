import uuid
from datetime import datetime
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.models import UserRole, UserStatus
from app.schemas.common import ApiModel, Stripped


class UserOut(ApiModel):
    id: uuid.UUID
    email: str
    display_name: str
    avatar_url: str | None
    role: UserRole
    status: UserStatus
    daily_new_limit: int
    daily_review_limit: int
    timezone: str
    answer_buttons: int  # 2 — «Не помню / Помню», 4 — Снова / Трудно / Хорошо / Легко
    email_verified: bool  # false — нужно ввести код из письма, остальное API пока закрыто (403 email_not_verified)
    language: str  # язык интерфейса: ru, be или en
    created_at: datetime


class AdminUserOut(UserOut):
    last_login_at: datetime | None


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: Stripped = Field(min_length=2, max_length=60)
    # часовой пояс браузера (Europe/Minsk); неизвестный или пустой — берётся пояс по умолчанию
    timezone: str | None = Field(default=None, max_length=64)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshIn(BaseModel):
    refresh_token: str = Field(min_length=10, max_length=2000)


class OAuthTokenOut(BaseModel):
    """Ответ формы входа Swagger (кнопка Authorize)."""

    access_token: str
    token_type: str = "bearer"


class TokensOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # секунды жизни access-токена


class AuthOut(BaseModel):
    user: UserOut
    tokens: TokensOut


class ProfileUpdate(BaseModel):
    display_name: Stripped | None = Field(default=None, min_length=2, max_length=60)
    daily_new_limit: int | None = Field(default=None, ge=0, le=500)
    daily_review_limit: int | None = Field(default=None, ge=0, le=5000)
    timezone: str | None = Field(default=None, max_length=64)
    answer_buttons: Literal[2, 4] | None = None

    @field_validator("timezone")
    @classmethod
    def check_timezone(cls, value: str | None) -> str | None:
        if value is None:
            return value
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("Неизвестный часовой пояс") from exc
        return value


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class AdminUserUpdate(BaseModel):
    status: UserStatus | None = None
    role: UserRole | None = None
    reason: str = Field(default="", max_length=500)


# --- подтверждение почты (задание 6/3) ---
class VerifyCodeIn(BaseModel):
    code: str = Field(min_length=6, max_length=12, description="Шестизначный код из письма")


class VerifyLinkIn(BaseModel):
    token: str = Field(min_length=20, max_length=200, description="Токен из ссылки /verify-email?token=…")


class VerifyLinkOut(BaseModel):
    purpose: Literal["verify", "change"]
    email: str


class CodeSentOut(BaseModel):
    """Письмо с кодом отправлено."""

    email: str = Field(description="Куда отправлено письмо")
    expires_in_minutes: int
    resend_after_seconds: int = Field(description="Через сколько секунд можно попросить новый код")


class EmailChangeIn(BaseModel):
    new_email: EmailStr
    password: str = Field(min_length=1, max_length=128, description="Текущий пароль: почту меняет только владелец")
