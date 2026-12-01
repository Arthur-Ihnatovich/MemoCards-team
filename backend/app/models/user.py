import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, SmallInteger, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.clock import utcnow
from app.core.study_math import DEFAULT_TIMEZONE
from app.db.base import Base, TimestampMixin, str_enum


class UserRole(StrEnum):
    USER = "user"
    ADMIN = "admin"


class UserStatus(StrEnum):
    ACTIVE = "active"
    BLOCKED = "blocked"


class User(TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("daily_new_limit BETWEEN 0 AND 500", name="new_limit_range"),
        CheckConstraint("daily_review_limit BETWEEN 0 AND 5000", name="review_limit_range"),
        CheckConstraint("answer_buttons IN (2, 4)", name="answer_buttons_choice"),
        CheckConstraint("language IN ('ru', 'be', 'en')", name="language_choice"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # email хранится в нижнем регистре, поэтому обычной уникальности достаточно
    email: Mapped[str] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(String(60))
    avatar_url: Mapped[str | None] = mapped_column(String(500))
    role: Mapped[UserRole] = mapped_column(
        str_enum(UserRole, "user_role"), default=UserRole.USER, server_default=UserRole.USER.value
    )
    status: Mapped[UserStatus] = mapped_column(
        str_enum(UserStatus, "user_status"), default=UserStatus.ACTIVE, server_default=UserStatus.ACTIVE.value
    )
    # сколько новых карточек и повторений показывать в день
    daily_new_limit: Mapped[int] = mapped_column(default=20, server_default="20")
    daily_review_limit: Mapped[int] = mapped_column(default=200, server_default="200")
    timezone: Mapped[str] = mapped_column(String(64), default=DEFAULT_TIMEZONE, server_default=DEFAULT_TIMEZONE)
    # сколько кнопок ответа при повторении: 2 («Не помню / Помню») или 4 (Снова / Трудно / Хорошо / Легко)
    answer_buttons: Mapped[int] = mapped_column(SmallInteger, default=2, server_default="2")
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # язык интерфейса и писем (задание 7/2): ru, be или en
    language: Mapped[str] = mapped_column(String(2), default="ru", server_default="ru")
    # когда человек подтвердил почту кодом или ссылкой из письма (задание 6/3);
    # пока здесь пусто, аккаунт не активирован: работают только вход, профиль и подтверждение
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    @property
    def is_admin(self) -> bool:
        return self.role == UserRole.ADMIN

    @property
    def is_active(self) -> bool:
        return self.status == UserStatus.ACTIVE

    @property
    def email_verified(self) -> bool:
        return self.email_verified_at is not None


class RefreshToken(Base):
    """Выданные refresh-токены. Нужны, чтобы токен можно было отозвать."""

    __tablename__ = "refresh_tokens"

    jti: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    replaced_by: Mapped[uuid.UUID | None]


class EmailCodePurpose(StrEnum):
    VERIFY = "verify"  # подтвердить почту после регистрации
    CHANGE = "change"  # перейти на новую почту из профиля


class EmailCode(Base):
    """Код подтверждения почты (задание 6/3).

    В письме два способа подтвердить: шестизначный код (его вводят на сайте) и ссылка с длинным
    токеном (/verify-email?token=…). В базе лежат не сами код и токен, а их HMAC-хеши:
    если базу украдут, подтвердить чужую почту по ним не получится.
    """

    __tablename__ = "email_codes"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    purpose: Mapped[EmailCodePurpose] = mapped_column(str_enum(EmailCodePurpose, "email_code_purpose"))
    # на какой адрес отправлен код: при смене почты это новый адрес
    email: Mapped[str] = mapped_column(String(255))
    code_hash: Mapped[str] = mapped_column(String(64))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    attempts: Mapped[int] = mapped_column(SmallInteger, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
