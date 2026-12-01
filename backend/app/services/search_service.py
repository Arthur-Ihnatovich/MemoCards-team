"""Расширенный полнотекстовый поиск (задание 7/3): проверка запроса и сборка ответа.

Сам поиск — в app/repositories/search_repository.py (это SQL-запрос к PostgreSQL).
"""
import logging

from app.core.errors import ValidationFailed
from app.models import User
from app.repositories.search_repository import KINDS, SearchFilters, SearchRepository
from app.schemas.common import UserBrief
from app.schemas.search import SearchHit, SearchPage, SearchParams

logger = logging.getLogger(__name__)

MIN_QUERY = 2


class SearchService:
    def __init__(self, search: SearchRepository) -> None:
        self.search_repo = search

    def search(self, user: User, params: SearchParams) -> SearchPage:
        query = params.q.strip()
        if len(query) < MIN_QUERY:
            raise ValidationFailed(fields={"q": "Минимум 2 символа"})
        if params.date_from and params.date_to and params.date_from > params.date_to:
            raise ValidationFailed(fields={"date_to": "Дата «по» раньше даты «с»"})

        filters = SearchFilters(
            kinds=(params.kind,) if params.kind else KINDS,
            author=params.author.strip() if params.author and params.author.strip() else None,
            tag=params.tag.strip() if params.tag and params.tag.strip() else None,
            date_from=params.date_from,
            date_to=params.date_to,
            sort=params.sort,
        )
        rows, counts = self.search_repo.search(
            user.id, query, filters, offset=(params.page - 1) * params.size, limit=params.size
        )
        items = [
            SearchHit(
                kind=row.kind,
                id=row.id,
                title=row.title or "",
                snippet=row.snippet or "",
                author=UserBrief(id=row.author_id, display_name=row.author_name, avatar_url=row.author_avatar)
                if row.author_id
                else None,
                happened_at=row.happened_at,
                rank=row.rank,
                deck_id=row.deck_id,
                group_id=row.group_id,
                peer_id=row.peer_id,
            )
            for row in rows
        ]
        total = counts[params.kind] if params.kind else sum(counts.values())
        logger.info("Поиск user=%s: найдено %s", user.id, total)
        return SearchPage(query=query, items=items, total=total, counts=counts, page=params.page, size=params.size)
