"""Загрузка файлов: тип по содержимому, лимиты, замена аватарки."""
import pytest

from app.core.config import Settings
from app.core.errors import ValidationFailed
from app.core.file_types import detect_file_type, safe_filename
from app.models import UploadKind
from app.services.storage import MemoryStorage
from app.services.upload_service import UploadService, storage_key, upload_id_from_url
from tests.unit.fakes import FakeClock, FakeUow, FakeUploadRepository, make_user

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
SETTINGS = Settings(max_upload_mb=1, max_avatar_mb=1, _env_file=None)


@pytest.fixture
def env():
    storage = MemoryStorage()
    uploads = FakeUploadRepository()
    service = UploadService(FakeUow(), uploads, storage, clock=FakeClock(), settings=SETTINGS)
    return service, uploads, storage, make_user()


@pytest.mark.parametrize(
    ("data", "name", "mime"),
    [
        (PNG, "photo.png", "image/png"),
        (JPEG, "photo.JPG", "image/jpeg"),
        (b"GIF89a....", "x.gif", "image/gif"),
        (b"RIFF\x00\x00\x00\x00WEBPVP8 ", "x.webp", "image/webp"),
        (b"%PDF-1.7 ...", "lecture.pdf", "application/pdf"),
        ("Конспект: $x^2$".encode(), "notes.md", "text/plain; charset=utf-8"),
        (b"PK\x03\x04....", "report.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
    ],
)
def test_file_type_is_detected_by_content(data, name, mime):
    assert detect_file_type(data, name).mime == mime


@pytest.mark.parametrize(
    ("data", "name"),
    [
        (b"<html><script>alert(1)</script>", "cat.png"),  # HTML под видом картинки
        (b"<svg onload=alert(1)>", "logo.svg"),  # SVG может содержать скрипт
        (b"MZ\x90\x00", "game.exe"),
        (b"\x00\x01\x02", "data.txt"),  # двоичные данные под видом текста
        (b"PK\x03\x04....", "virus.jar"),  # архив с неизвестным расширением
    ],
)
def test_dangerous_or_unknown_files_are_rejected(data, name):
    assert detect_file_type(data, name) is None


def test_safe_filename_drops_paths_and_bad_characters():
    assert safe_filename("../../etc/passwd") == "passwd"
    assert safe_filename("C:\\Users\\me\\отчёт:итог?.pdf") == "отчётитог.pdf"
    assert safe_filename("...") == "file"


def test_chat_attachment_is_stored_with_original_name(env):
    service, uploads, storage, user = env
    upload = service.save_attachment(user, "Лекция 1.pdf", b"%PDF-1.7 ...")
    assert upload.kind == UploadKind.FILE and upload.original_name == "Лекция 1.pdf"
    assert storage.files[storage_key(upload.id)] == b"%PDF-1.7 ..."
    assert uploads.get(upload.id).owner_id == user.id


def test_limits(env):
    service, _, _, user = env
    with pytest.raises(ValidationFailed) as error:
        service.save_attachment(user, "big.png", PNG + b"\x00" * (1024 * 1024))
    assert error.value.code == "file_too_large"
    with pytest.raises(ValidationFailed):
        service.save_attachment(user, "empty.txt", b"")
    with pytest.raises(ValidationFailed) as error:
        service.save_attachment(user, "page.png", b"<html></html>")
    assert error.value.code == "file_type_not_allowed"


def test_new_avatar_replaces_and_deletes_old_one(env):
    service, uploads, storage, user = env
    service.set_avatar(user, "me.png", PNG)
    first = upload_id_from_url(user.avatar_url)
    assert user.avatar_url == f"/api/uploads/{first}"

    service.set_avatar(user, "me2.jpg", JPEG)
    second = upload_id_from_url(user.avatar_url)
    assert second != first
    assert uploads.get(first) is None and storage_key(first) not in storage.files  # старая удалена

    with pytest.raises(ValidationFailed):  # аватарка — только картинка
        service.set_avatar(user, "cv.pdf", b"%PDF-1.7")

    service.remove_avatar(user)
    assert user.avatar_url is None and storage_key(second) not in storage.files
