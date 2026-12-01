import logging
import uuid
from collections.abc import Callable
from datetime import datetime

from sqlalchemy.exc import IntegrityError

from app.core.clock import utcnow
from app.core.errors import Conflict, NotFound, ValidationFailed
from app.core.security import hash_password
from app.core.study_math import safe_timezone
from app.models import User
from app.repositories.user_repository import UserRepository
from app.schemas.user import ProfileUpdate, RegisterIn
from app.services import UnitOfWork

logger = logging.getLogger(__name__)

PASSWORD_MIN_LENGTH = 8
# самые популярные пароли из утечек — их отклоняем сразу
COMMON_PASSWORDS = {
    "password1", "password123", "qwerty123", "qwerty12345", "1234567a", "12345678a",
    "a1234567", "abc12345", "abcd1234", "1q2w3e4r", "1q2w3e4r5t", "zaq12wsx", "iloveyou1",
}


def normalize_email(email: str) -> str:
    return email.strip().lower()


def password_problem(password: str, email: str | None = None) -> str | None:
    """Почему пароль не подходит (или None, если подходит)."""
    if len(password) < PASSWORD_MIN_LENGTH:
        return f"Минимум {PASSWORD_MIN_LENGTH} символов"
    if not any(ch.isalpha() for ch in password) or not any(ch.isdigit() for ch in password):
        return "Пароль должен содержать хотя бы одну букву и одну цифру"
    if password.lower() in COMMON_PASSWORDS:
        return "Слишком простой пароль, придумайте другой"
    if email and password.lower() == normalize_email(email).split("@")[0]:
        return "Пароль не должен совпадать с именем почты"
    return None


def display_name_problem(name: str) -> str | None:
    name = name.strip()
    if len(name) < 2:
        return "Минимум 2 символа"
    if len(name) > 60:
        return "Максимум 60 символов"
    if not any(ch.isalpha() for ch in name):
        return "Имя должно содержать буквы"
    return None


class UserService:
    def __init__(
        self,
        uow: UnitOfWork,
        users: UserRepository,
        clock: Callable[[], datetime] = utcnow,
    ) -> None:
        self.uow = uow
        self.users = users
        self.clock = clock

    def register(self, data: RegisterIn, language: str = "ru") -> User:
        """language — язык интерфейса, на котором человек регистрируется: на нём придёт письмо с кодом."""
        email = normalize_email(data.email)
        name = data.display_name.strip()

        problems: dict[str, str] = {}
        if issue := display_name_problem(name):
            problems["display_name"] = issue
        if issue := password_problem(data.password, email):
            problems["password"] = issue
        if problems:
            logger.warning("Регистрация отклонена: некорректные данные (%s)", ", ".join(problems))
            raise ValidationFailed(fields=problems)

        if self.users.get_by_email(email):
            logger.warning("Регистрация отклонена: email уже занят")
            raise Conflict(
                "Этот email уже зарегистрирован",
                code="email_taken",
                fields={"email": "Этот email уже зарегистрирован"},
            )

        user = User(
            email=email,
            password_hash=hash_password(data.password),
            display_name=name,
            # от часового пояса зависит, когда для человека начинается «сегодня»
            timezone=safe_timezone(data.timezone),
            language=language,
        )
        try:
            self.users.add(user)
            self.uow.commit()
        except IntegrityError as exc:
            # два одновременных запроса с одной почтой: проверку выше прошли оба, а база пропустила один
            self.uow.rollback()
            logger.warning("Регистрация отклонена базой: дубль email (гонка запросов)")
            raise Conflict(
                "Этот email уже зарегистрирован",
                code="email_taken",
                fields={"email": "Этот email уже зарегистрирован"},
            ) from exc

        logger.info("Зарегистрирован пользователь id=%s", user.id)
        return user

    def get(self, user_id: uuid.UUID) -> User:
        user = self.users.get(user_id)
        if user is None:
            raise NotFound("Пользователь не найден")
        return user

    def set_language(self, user: User, language: str) -> User:
        if user.language != language:
            user.language = language
            self.uow.commit()
            logger.info("Пользователь id=%s выбрал язык %s", user.id, language)
        return user

    def update_profile(self, user: User, data: ProfileUpdate) -> User:
        changes = data.model_dump(exclude_unset=True, exclude_none=True)
        if "display_name" in changes and (issue := display_name_problem(changes["display_name"])):
            raise ValidationFailed(fields={"display_name": issue})
        for field, value in changes.items():
            setattr(user, field, value)
        self.uow.commit()
        logger.info("Пользователь id=%s обновил профиль: %s", user.id, ", ".join(changes) or "без изменений")
        return user
