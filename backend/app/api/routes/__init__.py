from fastapi import UploadFile

from app.schemas.common import ErrorResponse

_DESCRIPTIONS = {
    401: "Не выполнен вход или токен недействителен",
    403: "Недостаточно прав, аккаунт заблокирован или почта не подтверждена (email_not_verified)",
    404: "Объект не найден",
    409: "Конфликт: например, email уже занят",
    422: "Ошибка в данных; в fields — сообщения по полям",
    429: "Слишком частые запросы",
    503: "Не работает внешняя служба, например почтовый сервер",
}

MB = 1024 * 1024


def errors(*codes: int) -> dict:
    """Описание ответов-ошибок для Swagger."""
    return {code: {"model": ErrorResponse, "description": _DESCRIPTIONS[code]} for code in codes}


def read_upload(file: UploadFile, limit_mb: int) -> bytes:
    """Прочитать загруженный файл, но не больше лимита + 1 байт.

    Лишний байт нужен, чтобы сервис понял «файл больше лимита», а огромный файл
    при этом не загружался в память целиком.
    """
    return file.file.read(limit_mb * MB + 1)
