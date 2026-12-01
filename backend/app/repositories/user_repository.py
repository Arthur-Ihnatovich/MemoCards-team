import logging
import uuid
from datetime import datetime

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.models import EmailCode, EmailCodePurpose, RefreshToken, User, UserRole, UserStatus
from app.repositories import like_pattern

logger = logging.getLogger(__name__)


class UserRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, user_id: uuid.UUID) -> User | None:
        logger.debug("SELECT user id=%s", user_id)
        return self.session.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        logger.debug("SELECT user by email")
        return self.session.scalar(select(User).where(User.email == email))

    def add(self, user: User) -> User:
        self.session.add(user)
        self.session.flush()
        logger.debug("INSERT user id=%s", user.id)
        return user

    def count(self, *conditions) -> int:
        return self.session.scalar(select(func.count(User.id)).where(*conditions)) or 0

    def first_admin(self) -> User | None:
        """Самый первый активный администратор: он отвечает в «Поддержке», если SUPPORT_EMAIL не задан."""
        stmt = (
            select(User)
            .where(User.role == UserRole.ADMIN, User.status == UserStatus.ACTIVE)
            .order_by(User.created_at)
            .limit(1)
        )
        return self.session.scalar(stmt)

    def search(
        self,
        *,
        query: str | None = None,
        status: UserStatus | None = None,
        role: UserRole | None = None,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[User], int]:
        conditions = []
        if query:
            pattern = like_pattern(query.strip().lower())
            conditions.append(or_(User.email.ilike(pattern, escape="\\"), User.display_name.ilike(pattern, escape="\\")))
        if status:
            conditions.append(User.status == status)
        if role:
            conditions.append(User.role == role)

        total = self.session.scalar(select(func.count(User.id)).where(*conditions)) or 0
        items = self.session.scalars(
            select(User).where(*conditions).order_by(User.created_at.desc()).offset(offset).limit(limit)
        ).all()
        logger.debug("SELECT users: найдено %s", total)
        return list(items), total


class TokenRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, token: RefreshToken) -> None:
        self.session.add(token)
        self.session.flush()
        logger.debug("INSERT refresh_token jti=%s", token.jti)

    def get(self, jti: uuid.UUID) -> RefreshToken | None:
        return self.session.get(RefreshToken, jti)

    def revoke_all_for_user(self, user_id: uuid.UUID, now: datetime) -> int:
        result = self.session.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        logger.debug("UPDATE refresh_tokens: отозвано %s у user=%s", result.rowcount, user_id)
        return result.rowcount or 0


class EmailCodeRepository:
    """Коды подтверждения почты (таблица email_codes)."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, code: EmailCode) -> EmailCode:
        self.session.add(code)
        self.session.flush()
        logger.debug("INSERT email_code user=%s purpose=%s", code.user_id, code.purpose)
        return code

    def latest_active(self, user_id: uuid.UUID, purpose: EmailCodePurpose, now: datetime) -> EmailCode | None:
        """Последний неиспользованный и не просроченный код."""
        stmt = (
            select(EmailCode)
            .where(
                EmailCode.user_id == user_id,
                EmailCode.purpose == purpose,
                EmailCode.used_at.is_(None),
                EmailCode.expires_at > now,
            )
            .order_by(EmailCode.created_at.desc())
            .limit(1)
        )
        return self.session.scalar(stmt)

    def get_by_token_hash(self, token_hash: str) -> EmailCode | None:
        return self.session.scalar(select(EmailCode).where(EmailCode.token_hash == token_hash))

    def last_created_at(self, user_id: uuid.UUID, purpose: EmailCodePurpose) -> datetime | None:
        """Когда последний раз отправляли код: «Отправить ещё раз» можно не чаще раза в минуту."""
        stmt = select(func.max(EmailCode.created_at)).where(EmailCode.user_id == user_id, EmailCode.purpose == purpose)
        return self.session.scalar(stmt)

    def close_active(self, user_id: uuid.UUID, purpose: EmailCodePurpose, now: datetime) -> int:
        """Погасить все ещё действующие коды: работает только самый новый."""
        result = self.session.execute(
            update(EmailCode)
            .where(EmailCode.user_id == user_id, EmailCode.purpose == purpose, EmailCode.used_at.is_(None))
            .values(used_at=now)
        )
        return result.rowcount or 0
