"""Превращение исключений в JSON-ответы единого формата {"error": {...}}."""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.errors import AppError
from app.core.i18n import translate, translate_fields

logger = logging.getLogger(__name__)

HTTP_CODES = {
    400: ("bad_request", "Некорректный запрос"),
    401: ("unauthorized", "Требуется вход в систему"),
    403: ("forbidden", "Недостаточно прав"),
    404: ("not_found", "Ресурс не найден"),
    405: ("method_not_allowed", "Метод не поддерживается"),
}


def error_body(code: str, message: str, fields: dict[str, str] | None = None) -> dict:
    """Тело ответа-ошибки. Сообщения переводятся на язык запроса (задание 7/2):
    в коде они написаны по-русски, словарь переводов — app/core/translations.py."""
    return {"error": {"code": code, "message": translate(message), "fields": translate_fields(fields or {})}}


def translate_validation_error(error: dict) -> str:
    """Сообщение Pydantic → понятный текст на русском."""
    kind = error.get("type", "")
    ctx = error.get("ctx") or {}
    msg = str(error.get("msg", ""))

    if kind == "missing":
        return "Обязательное поле"
    if kind == "string_too_short":
        minimum = ctx.get("min_length", 1)
        return "Поле не может быть пустым" if minimum <= 1 else f"Минимум {minimum} символов"
    if kind == "string_too_long":
        return f"Максимум {ctx.get('max_length')} символов"
    if kind == "value_error" and "email" in msg.lower():
        return "Некорректный адрес электронной почты"
    if kind == "value_error":
        return str(ctx.get("error") or msg).removeprefix("Value error, ")
    if kind in ("int_parsing", "int_type", "int_from_float"):
        return "Должно быть целым числом"
    if kind in ("bool_parsing", "bool_type"):
        return "Должно быть да/нет"
    if kind == "greater_than_equal":
        return f"Не меньше {ctx.get('ge')}"
    if kind == "less_than_equal":
        return f"Не больше {ctx.get('le')}"
    if kind in ("enum", "literal_error"):
        return "Недопустимое значение"
    if kind == "uuid_parsing":
        return "Некорректный идентификатор"
    if kind in ("too_long", "list_too_long"):
        return f"Не больше {ctx.get('max_length')} элементов"
    if kind == "json_invalid":
        return "Некорректный JSON"
    if kind in ("datetime_parsing", "datetime_from_date_parsing"):
        return "Некорректная дата"
    return msg or "Некорректное значение"


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    level = logging.WARNING if exc.status_code < 500 else logging.ERROR
    logger.log(level, "%s %s → %s %s: %s", request.method, request.url.path, exc.status_code, exc.code, exc.message)
    # по стандарту HTTP ответ 401 сообщает, каким способом входить
    headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
    return JSONResponse(
        status_code=exc.status_code, content=error_body(exc.code, exc.message, exc.fields), headers=headers
    )


async def integrity_error_handler(request: Request, exc: IntegrityError) -> JSONResponse:
    """Нарушено ограничение базы. Обычно это два одинаковых запроса одновременно (двойной клик
    «Вступить»): второй натыкается на запись, которую только что создал первый.
    Это не ошибка сервера (500), а конфликт (409): данные уже изменились."""
    logger.warning("%s %s → 409: конфликт в базе (%s)", request.method, request.url.path, type(exc.orig).__name__)
    return JSONResponse(
        status_code=409,
        content=error_body(
            "conflict", "Данные только что изменились в другом запросе. Обновите страницу и попробуйте ещё раз."
        ),
    )


async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    fields: dict[str, str] = {}
    for error in exc.errors():
        location = [str(part) for part in error.get("loc", ()) if part not in ("body", "query", "path")]
        fields.setdefault(".".join(location) or "_", translate_validation_error(error))
    logger.warning("%s %s → 422: %s", request.method, request.url.path, ", ".join(fields))
    return JSONResponse(
        status_code=422, content=error_body("validation_error", "Проверьте правильность заполнения полей", fields)
    )


async def http_error_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    code, message = HTTP_CODES.get(exc.status_code, ("http_error", str(exc.detail)))
    return JSONResponse(
        status_code=exc.status_code,
        content=error_body(code, message),
        headers=getattr(exc, "headers", None),
    )


async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Необработанная ошибка: %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500, content=error_body("internal_error", "Внутренняя ошибка сервера. Попробуйте позже.")
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(IntegrityError, integrity_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_error_handler)
    app.add_exception_handler(Exception, unhandled_error_handler)
