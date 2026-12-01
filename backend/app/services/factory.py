"""Сборка сервисов с настоящими зависимостями (репозитории поверх сессии БД).

Используется и в HTTP-эндпоинтах (через Depends), и в WebSocket, и в скриптах.
"""
from sqlalchemy.orm import Session

from app.infra.mailer import mailer
from app.infra.storage import storage
from app.repositories.chat_repository import ChatRepository
from app.repositories.deck_repository import CardRepository, DeckRepository
from app.repositories.group_repository import GroupRepository
from app.repositories.moderation_repository import ModerationRepository
from app.repositories.quiz_repository import QuizRepository
from app.repositories.room_repository import RoomRepository
from app.repositories.search_repository import SearchRepository
from app.repositories.study_repository import StudyRepository
from app.repositories.upload_repository import UploadRepository
from app.repositories.user_repository import EmailCodeRepository, TokenRepository, UserRepository
from app.services.admin_service import AdminService
from app.services.attachments import AttachmentBuilder
from app.services.auth_service import AuthService, login_limiter
from app.services.chat_service import ChatService
from app.services.client_log_service import ClientLogService
from app.services.contest import ContestEngine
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


def user_service(db: Session) -> UserService:
    return UserService(db, UserRepository(db))


def auth_service(db: Session) -> AuthService:
    return AuthService(db, UserRepository(db), TokenRepository(db), login_limiter=login_limiter)


def deck_service(db: Session) -> DeckService:
    return DeckService(db, DeckRepository(db), CardRepository(db), StudyRepository(db))


def card_service(db: Session) -> CardService:
    return CardService(db, deck_service(db), CardRepository(db))


def group_service(db: Session, notifier: Notifier) -> GroupService:
    return GroupService(db, GroupRepository(db), deck_service(db), ChatRepository(db), notifier)


def attachment_builder(db: Session) -> AttachmentBuilder:
    return AttachmentBuilder(deck_service(db), CardRepository(db), UploadRepository(db))


def chat_service(db: Session, notifier: Notifier) -> ChatService:
    return ChatService(db, ChatRepository(db), GroupRepository(db), attachment_builder(db), notifier)


def direct_service(db: Session, notifier: Notifier) -> DirectChatService:
    return DirectChatService(
        db, ChatRepository(db), UserRepository(db), GroupRepository(db), attachment_builder(db), notifier
    )


def email_service(db: Session) -> EmailService:
    return EmailService(db, UserRepository(db), EmailCodeRepository(db), mailer)


def upload_service(db: Session) -> UploadService:
    return UploadService(db, UploadRepository(db), storage)


def client_log_service() -> ClientLogService:
    return ClientLogService()


def search_service(db: Session) -> SearchService:
    return SearchService(SearchRepository(db))


def room_service(db: Session, notifier: Notifier, engine: ContestEngine) -> RoomService:
    return RoomService(
        db,
        RoomRepository(db),
        GroupRepository(db),
        deck_service(db),
        CardRepository(db),
        ChatRepository(db),
        notifier,
        engine,
    )


def study_service(db: Session) -> StudyService:
    return StudyService(db, deck_service(db), DeckRepository(db), CardRepository(db), StudyRepository(db))


def quiz_service(db: Session) -> QuizService:
    return QuizService(db, deck_service(db), CardRepository(db), QuizRepository(db))


def admin_service(db: Session, notifier: Notifier) -> AdminService:
    return AdminService(
        db,
        UserRepository(db),
        TokenRepository(db),
        DeckRepository(db),
        CardRepository(db),
        GroupRepository(db),
        ChatRepository(db),
        StudyRepository(db),
        ModerationRepository(db),
        notifier,
    )
