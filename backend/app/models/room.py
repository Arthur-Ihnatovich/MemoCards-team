import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import JSON, CheckConstraint, DateTime, ForeignKey, Integer, SmallInteger, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.clock import utcnow
from app.db.base import Base, CreatedAtMixin, str_enum
from app.models.user import User


class RoomStatus(StrEnum):
    WAITING = "waiting"      # собираем игроков
    RUNNING = "running"      # идут раунды
    FINISHED = "finished"    # итоги сохранены
    CANCELLED = "cancelled"  # организатор ушёл до старта или сервер перезапустился посреди игры


class Room(CreatedAtMixin, Base):
    """Соревновательная комната внутри учебной группы (use case 2.7).

    Несколько участников группы одновременно отвечают на одни и те же вопросы по колоде;
    очки — за правильность и скорость. Ход игры живёт в памяти сервера (app/realtime/contest.py),
    а в базе — кто играл, вопросы и итоги.
    """

    __tablename__ = "rooms"
    __table_args__ = (
        CheckConstraint("question_count BETWEEN 3 AND 20", name="question_count_range"),
        CheckConstraint("seconds_per_question BETWEEN 5 AND 60", name="seconds_range"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    group_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("study_groups.id", ondelete="CASCADE"), index=True)
    # колоду могут потом удалить, а итоги соревнования должны остаться — поэтому SET NULL и название-снимок
    deck_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("decks.id", ondelete="SET NULL"), index=True)
    deck_title: Mapped[str] = mapped_column(String(120))
    host_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    status: Mapped[RoomStatus] = mapped_column(
        str_enum(RoomStatus, "room_status"), default=RoomStatus.WAITING, server_default=RoomStatus.WAITING.value
    )
    question_count: Mapped[int] = mapped_column(SmallInteger, default=10, server_default="10")
    seconds_per_question: Mapped[int] = mapped_column(SmallInteger, default=15, server_default="15")
    # вопросы появляются при старте: [{"prompt", "options", "correct_index"}]
    questions: Mapped[list | None] = mapped_column(JSON().with_variant(JSONB(), "postgresql"))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    host: Mapped[User | None] = relationship(lazy="joined")
    players: Mapped[list["RoomPlayer"]] = relationship(
        back_populates="room", cascade="all, delete-orphan", lazy="selectin", order_by="RoomPlayer.joined_at"
    )


class RoomPlayer(Base):
    """Участник комнаты и его итог."""

    __tablename__ = "room_players"

    room_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("rooms.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True)
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now())
    score: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    correct_count: Mapped[int] = mapped_column(SmallInteger, default=0, server_default="0")
    place: Mapped[int | None] = mapped_column(SmallInteger)

    room: Mapped[Room] = relationship(back_populates="players")
    user: Mapped[User] = relationship(lazy="joined")
