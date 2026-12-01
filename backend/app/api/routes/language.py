"""Язык интерфейса (задание 7/2): узнать, какой язык сервер выбрал для запроса, и сохранить выбор."""
from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel

from app.api.deps import OptionalUser, UserServiceDep
from app.api.language import LanguageCookie
from app.api.routes import errors
from app.core.i18n import SUPPORTED, current_language

router = APIRouter(prefix="/api/language", tags=["Служебное"])


class LanguageIn(BaseModel):
    language: Literal["ru", "be", "en"]


class LanguageOut(BaseModel):
    language: str
    source: str  # откуда взят: cookie, header (Accept-Language), default
    supported: list[str]


@router.get("", response_model=LanguageOut, summary="Язык этого запроса")
def get_language(request: Request) -> LanguageOut:
    """Сервер выбирает язык так: cookie `lang` → заголовок `Accept-Language` → русский."""
    return LanguageOut(
        language=current_language.get(),
        source=request.state.language_source,
        supported=list(SUPPORTED),
    )


@router.put("", response_model=LanguageOut, summary="Сохранить язык интерфейса", responses=errors(422))
def set_language(data: LanguageIn, response: Response, user: OptionalUser, users: UserServiceDep) -> LanguageOut:
    """Ставит cookie `lang` на год. Если запрос от вошедшего пользователя — язык сохраняется
    и в профиле: на другом устройстве и в письмах будет тот же язык."""
    LanguageCookie.write(response, data.language)
    if user is not None:
        users.set_language(user, data.language)
    return LanguageOut(language=data.language, source="cookie", supported=list(SUPPORTED))
