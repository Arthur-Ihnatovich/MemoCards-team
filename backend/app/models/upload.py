import uuid
from enum import StrEnum

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAtMixin, str_enum


class UploadKind(StrEnum):
    IMAGE = "image"    # картинка в чате: показывается прямо в ленте
    FILE = "file"      # документ в чате: показывается как ссылка для скачивания
    AVATAR = "avatar"  # аватарка пользователя


class Upload(CreatedAtMixin, Base):
    """Загруженный файл: аватарка или вложение в чате (задания 6/3 и 6/4).

    Сам файл лежит на диске в MEDIA_DIR/uploads/<id> (без расширения: тип берётся из mime),
    здесь — только сведения о нём. Отдаёт файл эндпоинт GET /api/uploads/{id}.
    """

    __tablename__ = "uploads"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # пользователь удалён — файл остаётся в старых сообщениях, как и сами сообщения
    owner_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    kind: Mapped[UploadKind] = mapped_column(str_enum(UploadKind, "upload_kind"))
    mime: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int] = mapped_column(Integer)
    original_name: Mapped[str] = mapped_column(String(255))
