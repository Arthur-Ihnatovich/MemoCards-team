"""Расширенный полнотекстовый поиск (задание 7/3)."""
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import SearchServiceDep, VerifiedUser
from app.api.routes import errors
from app.schemas.search import SearchPage, SearchParams

router = APIRouter(prefix="/api/search", tags=["Поиск"])


@router.get("", response_model=SearchPage, summary="Поиск по колодам, карточкам и сообщениям", responses=errors(401, 403, 422))
def search(
    user: VerifiedUser,
    service: SearchServiceDep,
    params: Annotated[SearchParams, Query()],
) -> SearchPage:
    """Ищет по смыслу слов, а не по точному совпадению: «производные» найдёт «производная»,
    «интеграл» — «интегралы». Слова ищутся по началу («произв» найдёт «производная»), все слова
    запроса должны встретиться.

    Где ищется: свои колоды, публичные колоды каталога и колоды ваших групп (названия и описания),
    их карточки (вопрос и ответ), сообщения ваших групп и ваша личная переписка.

    Фильтры: `kind` — тип (deck, card, message), `author` — часть имени автора, `tag` — тег колоды,
    `date_from` / `date_to` — даты (изменение колоды и карточки, отправка сообщения).
    Порядок: `sort` = relevance (по умолчанию), newest, oldest, title.
    В `snippet` найденные слова обрамлены символами U+0002 и U+0003 — клиент их подсвечивает."""
    return service.search(user, params)
