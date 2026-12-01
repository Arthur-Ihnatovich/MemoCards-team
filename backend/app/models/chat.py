import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import JSON, CheckConstraint, Computed, DateTime, ForeignKey, Index, Text, text
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CreatedAtMixin, str_enum
from app.models.user import User


class MessageKind(StrEnum):
    TEXT = "text"
    SYSTEM = "system"  # «Кирилл вступил в группу» и т.п.


class ChatMessage(CreatedAtMixin, Base):
    """Сообщение чата.

    Сообщение группы (спринт 5): заполнен group_id.
    Личное сообщение (спринт 6): заполнен recipient_id — кому оно отправлено.
    Ровно одно из двух полей, это проверяет ограничение one_target.
    """

    __tablename__ = "chat_messages"
    __table_args__ = (
        CheckConstraint("(group_id IS NULL) <> (recipient_id IS NULL)", name="one_target"),
        Index("ix_chat_messages_group_created", "group_id", "created_at"),
        Index("ix_chat_messages_recipient_created", "recipient_id", "created_at"),
        # непрочитанные личные сообщения: «сколько новых от каждого собеседника»
        Index(
            "ix_chat_messages_unread_direct",
            "recipient_id",
            "sender_id",
            postgresql_where=text("read_at IS NULL AND recipient_id IS NOT NULL"),
        ),
        # полнотекстовый поиск по сообщениям (задание 7/3)
        Index("ix_chat_messages_search", "search_vector", postgresql_using="gin"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    group_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("study_groups.id", ondelete="CASCADE"))
    recipient_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    sender_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    kind: Mapped[MessageKind] = mapped_column(
        str_enum(MessageKind, "message_kind"), default=MessageKind.TEXT, server_default=MessageKind.TEXT.value
    )
    body: Mapped[str] = mapped_column(Text, default="", server_default="")
    # снимок карточки, которой поделились (чтобы сообщение не менялось вместе с карточкой)
    attachment: Mapped[dict | None] = mapped_column(JSON().with_variant(JSONB(), "postgresql"))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    # только у личных сообщений: когда получатель его прочитал (для отметки «прочитано» и счётчика)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # слова сообщения для полнотекстового поиска (вычисляет PostgreSQL)
    search_vector: Mapped[str | None] = mapped_column(
        TSVECTOR, Computed("to_tsvector('russian'::regconfig, coalesce(body, ''))", persisted=True), deferred=True
    )

    sender: Mapped[User | None] = relationship(foreign_keys=[sender_id], lazy="joined")

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None
