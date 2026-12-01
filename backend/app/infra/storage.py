"""Хранилище файлов на диске: реализация интерфейса FileStorage (app/services/storage.py)."""
import logging
import os
from pathlib import Path

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class LocalFileStorage:
    """Файлы лежат в папке MEDIA_DIR. Ключ — относительный путь, например uploads/<id>."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    def path(self, key: str) -> Path:
        path = (self.root / key).resolve()
        # ключ вида «../../секрет» не должен вывести за пределы папки с файлами
        if self.root not in path.parents:
            raise ValueError("Недопустимый путь к файлу")
        return path

    def save(self, key: str, data: bytes) -> None:
        path = self.path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        # сначала во временный файл, потом переименование: недописанный файл никто не увидит
        temp = path.with_name(path.name + ".part")
        temp.write_bytes(data)
        os.replace(temp, path)
        logger.debug("Файл сохранён: %s (%s байт)", key, len(data))

    def delete(self, key: str) -> None:
        try:
            self.path(key).unlink(missing_ok=True)
        except OSError:
            logger.warning("Не удалось удалить файл %s", key, exc_info=True)


storage = LocalFileStorage(get_settings().media_dir)
