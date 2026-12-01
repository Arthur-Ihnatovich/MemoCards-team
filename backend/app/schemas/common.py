import uuid
from typing import Annotated, Generic, TypeVar

from pydantic import BaseModel, BeforeValidator, ConfigDict

T = TypeVar("T")


class ApiModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page(ApiModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    size: int


class ErrorDetail(BaseModel):
    code: str
    message: str
    fields: dict[str, str] = {}


class ErrorResponse(BaseModel):
    """Формат любой ошибки API."""

    error: ErrorDetail


class UserBrief(ApiModel):
    id: uuid.UUID
    display_name: str
    avatar_url: str | None = None


def strip_text(value: str | None) -> str | None:
    return value.strip() if isinstance(value, str) else value


# Строка, у которой перед проверкой длины обрезаются пробелы по краям
Stripped = Annotated[str, BeforeValidator(strip_text)]
