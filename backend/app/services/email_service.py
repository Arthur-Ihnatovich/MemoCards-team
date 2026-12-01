"""Подтверждение почты (задание 6/3).

Как это работает:
1. После регистрации (или при смене почты в профиле) создаётся запись в email_codes:
   шестизначный код и длинный токен для ссылки. В базе — только их хеши.
2. На почту уходит письмо: код и ссылка вида {FRONTEND_URL}/verify-email?token=…
3. Человек вводит код на сайте (POST /api/auth/verify-email) или открывает ссылку
   (страница сайта вызывает POST /api/auth/verify-email/link).
4. Код верный — аккаунт активирован: users.email_verified_at = сейчас.

Защита: код живёт 15 минут, на один код — 5 попыток, новый код — не чаще раза в минуту.
"""
import logging
import math
from collections.abc import Callable
from datetime import datetime, timedelta

from sqlalchemy.exc import IntegrityError

from app.core.clock import utcnow
from app.core.codes import new_email_code, new_link_token, normalize_email_code, same_digest, secret_digest
from app.core.config import Settings, get_settings
from app.core.email_templates import EmailContent, email_change_email, email_changed_notice, verification_email
from app.core.errors import Conflict, ServiceUnavailable, TooManyRequests, ValidationFailed
from app.core.security import verify_password
from app.models import EmailCode, EmailCodePurpose, User
from app.repositories.user_repository import EmailCodeRepository, UserRepository
from app.schemas.user import CodeSentOut, VerifyLinkOut
from app.services import UnitOfWork
from app.services.mailer import Mailer, OutgoingEmail
from app.services.user_service import normalize_email

logger = logging.getLogger(__name__)

EMAIL_TAKEN = "Этот email уже зарегистрирован"


class EmailService:
    def __init__(
        self,
        uow: UnitOfWork,
        users: UserRepository,
        codes: EmailCodeRepository,
        mailer: Mailer,
        clock: Callable[[], datetime] = utcnow,
        settings: Settings | None = None,
    ) -> None:
        self.uow = uow
        self.users = users
        self.codes = codes
        self.mailer = mailer
        self.clock = clock
        self.settings = settings or get_settings()

    # ---------- отправка кода ----------
    def send_verification(self, user: User, *, first: bool = False) -> CodeSentOut:
        """Письмо с кодом подтверждения. first=True — сразу после регистрации (без паузы между письмами)."""
        if user.email_verified:
            raise Conflict("Почта уже подтверждена", code="already_verified")
        now = self.clock()
        if not first:
            self._check_cooldown(user, EmailCodePurpose.VERIFY, now)
        code, token = self._new_code(user, EmailCodePurpose.VERIFY, user.email, now)
        self.uow.commit()
        content = verification_email(
            user.display_name, code, self._link(token), self.settings.email_code_ttl_minutes, user.language
        )
        # после регистрации ошибка почты не должна отменять сам аккаунт: письмо можно запросить ещё раз
        self._deliver(user.email, content, quiet=first)
        logger.info("Код подтверждения почты отправлен пользователю id=%s", user.id)
        return self._sent(user.email)

    def request_email_change(self, user: User, new_email: str, password: str) -> CodeSentOut:
        """Смена почты: код уходит на НОВЫЙ адрес, а сама почта меняется только после ввода кода."""
        if not verify_password(password, user.password_hash):
            raise ValidationFailed(fields={"password": "Неверный пароль"})
        email = normalize_email(new_email)
        if email == user.email:
            raise ValidationFailed(fields={"new_email": "Это ваша текущая почта"})
        if self.users.get_by_email(email):
            raise Conflict(EMAIL_TAKEN, code="email_taken", fields={"new_email": EMAIL_TAKEN})
        now = self.clock()
        self._check_cooldown(user, EmailCodePurpose.CHANGE, now)
        code, token = self._new_code(user, EmailCodePurpose.CHANGE, email, now)
        self.uow.commit()
        content = email_change_email(
            user.display_name, code, self._link(token), self.settings.email_code_ttl_minutes, user.language
        )
        self._deliver(email, content)
        logger.info("Пользователь id=%s запросил смену почты", user.id)
        return self._sent(email)

    # ---------- проверка кода ----------
    def verify_code(self, user: User, raw_code: str) -> User:
        """Код из письма после регистрации. Повторное подтверждение — не ошибка."""
        if user.email_verified:
            return user
        now = self.clock()
        record = self.codes.latest_active(user.id, EmailCodePurpose.VERIFY, now)
        self._check_code(record, raw_code, now)
        self._apply(record, user, now)
        return user

    def confirm_email_change(self, user: User, raw_code: str) -> User:
        now = self.clock()
        record = self.codes.latest_active(user.id, EmailCodePurpose.CHANGE, now)
        self._check_code(record, raw_code, now)
        self._apply(record, user, now)
        return user

    def confirm_link(self, token: str) -> VerifyLinkOut:
        """Ссылка из письма. Вход не нужен: письмо могли открыть на телефоне, а не там, где регистрировались."""
        now = self.clock()
        record = self.codes.get_by_token_hash(secret_digest(token.strip()))
        if record is None or record.used_at is not None or record.expires_at <= now:
            raise ValidationFailed(
                "Ссылка устарела или уже использована. Запросите новый код на сайте.", code="link_expired"
            )
        user = self.users.get(record.user_id)
        if user is None:
            raise ValidationFailed("Ссылка устарела или уже использована.", code="link_expired")
        self._apply(record, user, now)
        return VerifyLinkOut(purpose=record.purpose.value, email=record.email)

    # ---------- внутреннее ----------
    def _new_code(self, user: User, purpose: EmailCodePurpose, email: str, now: datetime) -> tuple[str, str]:
        # действует только самый новый код: старые письма больше не подходят
        self.codes.close_active(user.id, purpose, now)
        code, token = new_email_code(), new_link_token()
        self.codes.add(
            EmailCode(
                user_id=user.id,
                purpose=purpose,
                email=email,
                code_hash=secret_digest(code),
                token_hash=secret_digest(token),
                created_at=now,
                expires_at=now + timedelta(minutes=self.settings.email_code_ttl_minutes),
            )
        )
        return code, token

    def _check_cooldown(self, user: User, purpose: EmailCodePurpose, now: datetime) -> None:
        last = self.codes.last_created_at(user.id, purpose)
        if last is None:
            return
        wait = self.settings.email_resend_seconds - (now - last).total_seconds()
        if wait > 0:
            seconds = math.ceil(wait)
            raise TooManyRequests(f"Новый код можно запросить через {seconds} с", code="resend_too_soon")

    def _check_code(self, record: EmailCode | None, raw_code: str, now: datetime) -> None:
        if record is None:
            raise ValidationFailed(
                code="code_expired", fields={"code": "Код устарел или уже использован. Запросите новый"}
            )
        if same_digest(record.code_hash, secret_digest(normalize_email_code(raw_code))):
            return
        record.attempts += 1
        left = self.settings.email_code_max_attempts - record.attempts
        if left <= 0:
            record.used_at = now  # код «сгорел»: дальше подбирать бесполезно
            message = "Слишком много неверных попыток. Запросите новый код"
        else:
            message = f"Неверный код. Осталось попыток: {left}"
        self.uow.commit()
        logger.warning("Неверный код подтверждения почты, user=%s", record.user_id)
        raise ValidationFailed(code="invalid_code", fields={"code": message})

    def _apply(self, record: EmailCode, user: User, now: datetime) -> None:
        record.used_at = now
        if record.purpose == EmailCodePurpose.VERIFY:
            if record.email != user.email:
                # пока письмо шло, почту в аккаунте поменяли — старый код больше не подходит
                self.uow.commit()
                raise ValidationFailed(code="code_expired", fields={"code": "Код отправлен на другой адрес"})
            user.email_verified_at = now
            self.uow.commit()
            logger.info("Почта подтверждена, user=%s", user.id)
            return

        other = self.users.get_by_email(record.email)
        if other is not None and other.id != user.id:
            self.uow.commit()
            raise Conflict(EMAIL_TAKEN, code="email_taken", fields={"code": EMAIL_TAKEN})
        old_email = user.email
        user.email = record.email
        user.email_verified_at = now  # новый адрес подтверждён этим же кодом
        try:
            self.uow.commit()
        except IntegrityError as exc:
            self.uow.rollback()
            raise Conflict(EMAIL_TAKEN, code="email_taken", fields={"code": EMAIL_TAKEN}) from exc
        logger.info("Пользователь id=%s сменил почту", user.id)
        # старый адрес узнаёт о смене: если это сделал не владелец, он сразу заметит
        self._deliver(old_email, email_changed_notice(user.display_name, user.email, user.language), quiet=True)

    def _link(self, token: str) -> str:
        return f"{self.settings.frontend_url.rstrip('/')}/verify-email?token={token}"

    def _sent(self, email: str) -> CodeSentOut:
        return CodeSentOut(
            email=email,
            expires_in_minutes=self.settings.email_code_ttl_minutes,
            resend_after_seconds=self.settings.email_resend_seconds,
        )

    def _deliver(self, to: str, content: EmailContent, *, quiet: bool = False) -> None:
        try:
            self.mailer.send(OutgoingEmail(to=to, subject=content.subject, text=content.text, html=content.html))
        except Exception as exc:  # noqa: BLE001 — SMTP может ответить чем угодно
            logger.error("Не удалось отправить письмо: %s", exc, exc_info=True)
            if not quiet:
                raise ServiceUnavailable(
                    "Не удалось отправить письмо. Попробуйте ещё раз через минуту.", code="mail_unavailable"
                ) from exc
