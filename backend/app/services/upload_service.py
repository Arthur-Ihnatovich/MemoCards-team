"""Загрузка файлов: вложения чата (задание 6/4) и аватарки (задание 6/3).

Правила:
- тип файла определяется по содержимому, а не по имени (app/core/file_types.py);
- вложение — до MAX_UPLOAD_MB, аватарка — до MAX_AVATAR_MB и только PNG, JPEG или WebP;
- файл лежит на диске под именем-UUID, в базе — исходное имя, тип и размер.
"""
import logging
import uuid
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from app.core.clock import utcnow
from app.core.config import Settings, get_settings
from app.core.errors import NotFound, ValidationFailed
from app.core.file_types import ALLOWED_DESCRIPTION, GIF, detect_file_type, safe_filename
from app.models import Upload, UploadKind, User
from app.repositories.upload_repository import UploadRepository
from app.schemas.upload import upload_url
from app.services import UnitOfWork
from app.services.storage import FileStorage

logger = logging.getLogger(__name__)

MB = 1024 * 1024


def storage_key(upload_id: uuid.UUID) -> str:
    return f"uploads/{upload_id}"


def upload_id_from_url(url: str | None) -> uuid.UUID | None:
    """Из адреса /api/uploads/<id> достаём id (нужно, чтобы удалить старую аватарку)."""
    if not url or not url.startswith("/api/uploads/"):
        return None
    try:
        return uuid.UUID(url.rsplit("/", 1)[-1])
    except ValueError:
        return None


class UploadService:
    def __init__(
        self,
        uow: UnitOfWork,
        uploads: UploadRepository,
        storage: FileStorage,
        clock: Callable[[], datetime] = utcnow,
        settings: Settings | None = None,
    ) -> None:
        self.uow = uow
        self.uploads = uploads
        self.storage = storage
        self.clock = clock
        self.settings = settings or get_settings()

    def save_attachment(self, user: User, filename: str, data: bytes) -> Upload:
        """Файл для чата: картинка или документ."""
        limit = self.settings.max_upload_mb
        self._check_size(data, limit)
        file_type = detect_file_type(data, filename)
        if file_type is None:
            raise ValidationFailed(
                code="file_type_not_allowed",
                fields={"file": f"Такой файл отправить нельзя. Можно: {ALLOWED_DESCRIPTION}"},
            )
        kind = UploadKind.IMAGE if file_type.is_image else UploadKind.FILE
        return self._store(user, kind, file_type.mime, safe_filename(filename), data)

    def set_avatar(self, user: User, filename: str, data: bytes) -> User:
        self._check_size(data, self.settings.max_avatar_mb)
        file_type = detect_file_type(data, filename)
        # GIF не берём: анимированная аватарка в каждом сообщении чата отвлекает
        if file_type is None or not file_type.is_image or file_type is GIF:
            raise ValidationFailed(code="file_type_not_allowed", fields={"file": "Нужна картинка PNG, JPEG или WebP"})
        old_id = upload_id_from_url(user.avatar_url)
        upload = self._store(user, UploadKind.AVATAR, file_type.mime, safe_filename(filename, "avatar"), data, commit=False)
        user.avatar_url = upload_url(upload.id)
        self.uow.commit()
        self._delete_upload(old_id)
        logger.info("Пользователь id=%s сменил аватарку", user.id)
        return user

    def remove_avatar(self, user: User) -> User:
        old_id = upload_id_from_url(user.avatar_url)
        user.avatar_url = None
        self.uow.commit()
        self._delete_upload(old_id)
        logger.info("Пользователь id=%s удалил аватарку", user.id)
        return user

    def open(self, upload_id: uuid.UUID) -> tuple[Upload, Path]:
        """Сведения о файле и путь к нему на диске — для отдачи браузеру."""
        upload = self.uploads.get(upload_id)
        if upload is None:
            raise NotFound("Файл не найден")
        path = self.storage.path(storage_key(upload.id))
        if not path.is_file():
            logger.error("Файл upload=%s есть в базе, но не найден на диске", upload.id)
            raise NotFound("Файл не найден")
        return upload, path

    # ---------- внутреннее ----------
    @staticmethod
    def _check_size(data: bytes, limit_mb: int) -> None:
        if not data:
            raise ValidationFailed(fields={"file": "Файл пустой"})
        if len(data) > limit_mb * MB:
            raise ValidationFailed(code="file_too_large", fields={"file": f"Файл больше {limit_mb} МБ"})

    def _store(self, user: User, kind: UploadKind, mime: str, name: str, data: bytes, commit: bool = True) -> Upload:
        upload = Upload(
            id=uuid.uuid4(),
            owner_id=user.id,
            kind=kind,
            mime=mime,
            size_bytes=len(data),
            original_name=name,
            created_at=self.clock(),
        )
        # сначала файл на диск, потом запись в базу; если база не сохранила — убираем файл
        self.storage.save(storage_key(upload.id), data)
        try:
            self.uploads.add(upload)
            if commit:
                self.uow.commit()
        except Exception:
            self.storage.delete(storage_key(upload.id))
            raise
        logger.info("Загружен файл id=%s (%s, %s байт) пользователем id=%s", upload.id, kind.value, len(data), user.id)
        return upload

    def _delete_upload(self, upload_id: uuid.UUID | None) -> None:
        if upload_id is None:
            return
        upload = self.uploads.get(upload_id)
        if upload is not None:
            self.uploads.delete(upload)
            self.uow.commit()
        self.storage.delete(storage_key(upload_id))
