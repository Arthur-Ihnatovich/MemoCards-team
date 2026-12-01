"""Ошибки бизнес-логики.

Сервисы ничего не знают про HTTP: они выбрасывают эти исключения, а слой API
(`app/api/error_handlers.py`) превращает их в JSON-ответ единого формата:

    {"error": {"code": "conflict", "message": "…", "fields": {"email": "…"}}}

`fields` нужен фронтенду, чтобы показать ошибку прямо под нужным полем формы.
"""


class AppError(Exception):
    status_code: int = 400
    code: str = "bad_request"
    default_message: str = "Некорректный запрос"

    def __init__(
        self,
        message: str | None = None,
        *,
        code: str | None = None,
        fields: dict[str, str] | None = None,
    ) -> None:
        self.message = message or self.default_message
        if code:
            self.code = code
        self.fields = fields or {}
        super().__init__(self.message)


class ValidationFailed(AppError):
    status_code = 422
    code = "validation_error"
    default_message = "Проверьте правильность заполнения полей"


class Unauthorized(AppError):
    status_code = 401
    code = "unauthorized"
    default_message = "Требуется вход в систему"


class Forbidden(AppError):
    status_code = 403
    code = "forbidden"
    default_message = "Недостаточно прав"


class NotFound(AppError):
    status_code = 404
    code = "not_found"
    default_message = "Не найдено"


class Conflict(AppError):
    status_code = 409
    code = "conflict"
    default_message = "Конфликт данных"


class TooManyRequests(AppError):
    status_code = 429
    code = "too_many_requests"
    default_message = "Слишком много запросов, подождите немного"


class ServiceUnavailable(AppError):
    """Не работает внешняя служба (например, почтовый сервер). Сам сервер при этом жив."""

    status_code = 503
    code = "service_unavailable"
    default_message = "Служба временно недоступна, попробуйте позже"
