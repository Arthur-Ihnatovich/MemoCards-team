"""Зависимости FastAPI: сессия БД, текущий пользователь, сервисы.

FastAPI создаёт их на каждый запрос; одна и та же сессия БД переиспользуется
всеми зависимостями внутри запроса.
"""
from typing import Annotated

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.errors import AppError, Forbidden, Unauthorized
from app.db.session import get_db
from app.models import User
from app.realtime.hub import contest, notifier
from app.services import factory
from app.services.admin_service import AdminService
from app.services.auth_service import AuthService
from app.services.chat_service import ChatService
from app.services.client_log_service import ClientLogService
from app.services.deck_service import CardService, DeckService
from app.services.direct_service import DirectChatService
from app.services.email_service import EmailService
from app.services.group_service import GroupService
from app.services.notifier import Notifier
from app.services.quiz_service import QuizService
from app.services.room_service import RoomService
from app.services.search_service import SearchService
from app.services.study_service import StudyService
from app.services.upload_service import UploadService
from app.services.user_service import UserService

DbSession = Annotated[Session, Depends(get_db)]

# tokenUrl — куда Swagger отправит логин и пароль по кнопке Authorize
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/token", auto_error=False)


def get_notifier() -> Notifier:
    return notifier


NotifierDep = Annotated[Notifier, Depends(get_notifier)]


def get_current_user(db: DbSession, token: Annotated[str | None, Depends(oauth2_scheme)]) -> User:
    if not token:
        raise Unauthorized()
    return factory.auth_service(db).authenticate(token)


# Вошедший пользователь, даже с неподтверждённой почтой: ему доступны только профиль и подтверждение
CurrentUser = Annotated[User, Depends(get_current_user)]


def require_verified(user: CurrentUser) -> User:
    """Аккаунт активирован, только когда почта подтверждена (задание 6/3)."""
    if not user.email_verified:
        raise Forbidden("Подтвердите почту: введите код из письма", code="email_not_verified")
    return user


# Вошедший пользователь с подтверждённой почтой — для всех остальных эндпоинтов
VerifiedUser = Annotated[User, Depends(require_verified)]


def get_optional_user(db: DbSession, token: Annotated[str | None, Depends(oauth2_scheme)]) -> User | None:
    """Кто прислал запрос, если токен есть и он верный. Иначе None без ошибки: журнал клиента пишут и гости."""
    if not token:
        return None
    try:
        return factory.auth_service(db).authenticate(token)
    except AppError:
        return None


OptionalUser = Annotated[User | None, Depends(get_optional_user)]


def require_admin(user: VerifiedUser) -> User:
    if not user.is_admin:
        raise Forbidden("Раздел доступен только администраторам")
    return user


AdminUser = Annotated[User, Depends(require_admin)]


def get_user_service(db: DbSession) -> UserService:
    return factory.user_service(db)


def get_auth_service(db: DbSession) -> AuthService:
    return factory.auth_service(db)


def get_deck_service(db: DbSession) -> DeckService:
    return factory.deck_service(db)


def get_card_service(db: DbSession) -> CardService:
    return factory.card_service(db)


def get_group_service(db: DbSession, events: NotifierDep) -> GroupService:
    return factory.group_service(db, events)


def get_chat_service(db: DbSession, events: NotifierDep) -> ChatService:
    return factory.chat_service(db, events)


def get_study_service(db: DbSession) -> StudyService:
    return factory.study_service(db)


def get_quiz_service(db: DbSession) -> QuizService:
    return factory.quiz_service(db)


def get_admin_service(db: DbSession, events: NotifierDep) -> AdminService:
    return factory.admin_service(db, events)


def get_direct_service(db: DbSession, events: NotifierDep) -> DirectChatService:
    return factory.direct_service(db, events)


def get_email_service(db: DbSession) -> EmailService:
    return factory.email_service(db)


def get_upload_service(db: DbSession) -> UploadService:
    return factory.upload_service(db)


def get_client_log_service() -> ClientLogService:
    return factory.client_log_service()


def get_search_service(db: DbSession) -> SearchService:
    return factory.search_service(db)


def get_room_service(db: DbSession, events: NotifierDep) -> RoomService:
    return factory.room_service(db, events, contest)


UserServiceDep = Annotated[UserService, Depends(get_user_service)]
AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]
DeckServiceDep = Annotated[DeckService, Depends(get_deck_service)]
CardServiceDep = Annotated[CardService, Depends(get_card_service)]
GroupServiceDep = Annotated[GroupService, Depends(get_group_service)]
ChatServiceDep = Annotated[ChatService, Depends(get_chat_service)]
StudyServiceDep = Annotated[StudyService, Depends(get_study_service)]
QuizServiceDep = Annotated[QuizService, Depends(get_quiz_service)]
AdminServiceDep = Annotated[AdminService, Depends(get_admin_service)]
DirectServiceDep = Annotated[DirectChatService, Depends(get_direct_service)]
EmailServiceDep = Annotated[EmailService, Depends(get_email_service)]
UploadServiceDep = Annotated[UploadService, Depends(get_upload_service)]
ClientLogServiceDep = Annotated[ClientLogService, Depends(get_client_log_service)]
SearchServiceDep = Annotated[SearchService, Depends(get_search_service)]
RoomServiceDep = Annotated[RoomService, Depends(get_room_service)]
