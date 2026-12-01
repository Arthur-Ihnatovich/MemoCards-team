"""Все модели импортируются здесь, чтобы Alembic и create_all видели все таблицы."""
from app.models.chat import ChatMessage, MessageKind
from app.models.deck import Card, Deck, DeckVisibility, Tag, deck_tags
from app.models.group import GroupDeck, GroupMember, GroupRole, StudyGroup
from app.models.moderation import ModerationAction
from app.models.quiz import QuizAttempt, QuizItem
from app.models.room import Room, RoomPlayer, RoomStatus
from app.models.study import CardProgress, ReviewLog
from app.models.upload import Upload, UploadKind
from app.models.user import EmailCode, EmailCodePurpose, RefreshToken, User, UserRole, UserStatus

__all__ = [
    "Card",
    "CardProgress",
    "ChatMessage",
    "Deck",
    "DeckVisibility",
    "EmailCode",
    "EmailCodePurpose",
    "GroupDeck",
    "GroupMember",
    "GroupRole",
    "MessageKind",
    "ModerationAction",
    "QuizAttempt",
    "QuizItem",
    "RefreshToken",
    "ReviewLog",
    "Room",
    "RoomPlayer",
    "RoomStatus",
    "StudyGroup",
    "Tag",
    "Upload",
    "UploadKind",
    "User",
    "UserRole",
    "UserStatus",
    "deck_tags",
]
