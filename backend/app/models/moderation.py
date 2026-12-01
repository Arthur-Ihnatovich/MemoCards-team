import uuid

from sqlalchemy import ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CreatedAtMixin
from app.models.user import User


class ModerationAction(CreatedAtMixin, Base):
    """Журнал действий администраторов: кто, что и почему сделал.

    Ссылки на колоду и карточку хранятся без внешнего ключа: запись в журнале
    должна остаться, даже когда сам объект удалён.
    """

    __tablename__ = "moderation_actions"
    # журнал показывается свежими записями вперёд
    __table_args__ = (Index("ix_moderation_actions_created", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    admin_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    action: Mapped[str] = mapped_column(String(32))
    target_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    target_deck_id: Mapped[uuid.UUID | None]
    target_card_id: Mapped[uuid.UUID | None]
    target_label: Mapped[str] = mapped_column(String(200), default="", server_default="")
    reason: Mapped[str] = mapped_column(Text, default="", server_default="")

    admin: Mapped[User | None] = relationship(foreign_keys=[admin_id], lazy="joined")
