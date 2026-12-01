"""Какой файл загрузили на самом деле.

Расширению и типу, который прислал браузер, верить нельзя: файл «cat.png» может оказаться
HTML-страницей со скриптом. Поэтому тип определяется по первым байтам файла («магическим числам»),
а разрешены только безопасные форматы. SVG и HTML запрещены: внутри них может быть JavaScript.
"""
from dataclasses import dataclass
from pathlib import PurePath


@dataclass(frozen=True)
class FileType:
    mime: str
    is_image: bool


PNG = FileType("image/png", True)
JPEG = FileType("image/jpeg", True)
GIF = FileType("image/gif", True)
WEBP = FileType("image/webp", True)
PDF = FileType("application/pdf", False)
TEXT = FileType("text/plain; charset=utf-8", False)
ZIP = FileType("application/zip", False)

# Документы Office — это ZIP-архивы внутри; различаем их по расширению
OFFICE_BY_EXTENSION = {
    ".docx": FileType("application/vnd.openxmlformats-officedocument.wordprocessingml.document", False),
    ".xlsx": FileType("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", False),
    ".pptx": FileType("application/vnd.openxmlformats-officedocument.presentationml.presentation", False),
    ".zip": ZIP,
}
TEXT_EXTENSIONS = {".txt", ".md", ".csv", ".tex", ".py", ".java", ".c", ".cpp", ".js", ".json"}

ALLOWED_DESCRIPTION = "картинки (PNG, JPEG, GIF, WebP), PDF, текст, документы Word, Excel, PowerPoint и ZIP"


def detect_file_type(data: bytes, filename: str) -> FileType | None:
    """Тип файла по содержимому или None, если такой файл загружать нельзя."""
    extension = PurePath(filename).suffix.lower()
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return PNG
    if data.startswith(b"\xff\xd8\xff"):
        return JPEG
    if data.startswith((b"GIF87a", b"GIF89a")):
        return GIF
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return WEBP
    if data.startswith(b"%PDF-"):
        return PDF
    if data.startswith(b"PK\x03\x04"):
        return OFFICE_BY_EXTENSION.get(extension)
    if extension in TEXT_EXTENSIONS and _is_plain_text(data):
        return TEXT
    return None


def _is_plain_text(data: bytes) -> bool:
    if b"\x00" in data:
        return False
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


def safe_filename(name: str, fallback: str = "file") -> str:
    """Имя файла без пути и служебных символов: «../../etc/passwd» превратится в «passwd»."""
    base = PurePath(name.replace("\\", "/")).name
    cleaned = "".join(ch for ch in base if ch.isprintable() and ch not in '<>:"/\\|?*').strip(" .")
    return cleaned[:255] or fallback
