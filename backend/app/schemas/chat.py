import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.models import ChatMessage, MessageKind
from app.schemas.common import ApiModel, UserBrief

MAX_MESSAGE_LENGTH = 2000


class AttachmentIn(BaseModel):
    """Вложение: карточка из колоды (card_id) или файл, загруженный через POST /api/uploads (upload_id)."""

    type: Literal["card", "file"] = "card"
    card_id: uuid.UUID | None = None
    upload_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def matches_type(self) -> "AttachmentIn":
        if self.type == "card" and self.card_id is None:
            raise ValueError("Не указана карточка")
        if self.type == "file" and self.upload_id is None:
            raise ValueError("Не указан файл")
        return self


class MessageIn(BaseModel):
    body: str = Field(default="", max_length=MAX_MESSAGE_LENGTH)
    attachment: AttachmentIn | None = None
    # временный id сообщения на клиенте, чтобы заменить «отправляется…» на настоящее
    client_id: str | None = Field(default=None, max_length=64)

    @model_validator(mode="after")
    def not_empty(self) -> "MessageIn":
        self.body = self.body.strip()
        if not self.body and self.attachment is None:
            raise ValueError("Сообщение не может быть пустым")
        return self


class MessageOut(ApiModel):
    id: uuid.UUID
    group_id: uuid.UUID | None  # сообщение группы
    recipient_id: uuid.UUID | None = None  # личное сообщение: кому
    sender: UserBrief | None
    kind: MessageKind
    body: str
    attachment: dict | None
    created_at: datetime
    deleted: bool
    read_at: datetime | None = None  # личное сообщение прочитано получателем
    client_id: str | None = None

    @classmethod
    def build(cls, message: ChatMessage, client_id: str | None = None) -> "MessageOut":
        deleted = message.deleted_at is not None
        return cls(
            id=message.id,
            group_id=message.group_id,
            recipient_id=message.recipient_id,
            sender=UserBrief.model_validate(message.sender) if message.sender else None,
            kind=message.kind,
            body="" if deleted else message.body,
            attachment=None if deleted else message.attachment,
            created_at=message.created_at,
            deleted=deleted,
            read_at=message.read_at,
            client_id=client_id,
        )


class MessagePage(BaseModel):
    items: list[MessageOut]
    has_more: bool


# --- личные сообщения (задание 6/4) ---
class DialogPeer(BaseModel):
    """Собеседник в личной переписке."""

    user: UserBrief
    online: bool
    is_support: bool = Field(description="Это служба поддержки (администратор)")
    can_write: bool = Field(description="Можно ли ему написать (общая группа, уже есть переписка или поддержка)")


class DialogOut(BaseModel):
    """Строка списка переписок."""

    peer: DialogPeer
    last_message: MessageOut | None
    unread_count: int
