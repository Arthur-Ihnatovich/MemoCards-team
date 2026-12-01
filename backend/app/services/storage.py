"""Интерфейс хранилища файлов (аватарки и вложения чата).

Сервис только говорит «сохрани эти байты под таким ключом». Где они окажутся (папка на диске,
облачное хранилище S3), решает реализация: `app/infra/storage.py` — папка MEDIA_DIR.
"""
from pathlib import Path
from typing import Protocol


class FileStorage(Protocol):
    def save(self, key: str, data: bytes) -> None: ...

    def delete(self, key: str) -> None: ...

    def path(self, key: str) -> Path: ...


class MemoryStorage:
    """Хранит файлы в словаре. Для модульных тестов."""

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}

    def save(self, key: str, data: bytes) -> None:
        self.files[key] = data

    def delete(self, key: str) -> None:
        self.files.pop(key, None)

    def path(self, key: str) -> Path:
        return Path("/memory") / key
