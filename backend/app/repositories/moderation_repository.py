import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import ModerationAction

logger = logging.getLogger(__name__)


class ModerationRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, action: ModerationAction) -> None:
        self.session.add(action)
        self.session.flush()
        logger.debug("INSERT moderation_action %s %s", action.action, action.target_label)

    def page(self, offset: int, limit: int) -> tuple[list[ModerationAction], int]:
        """Записи журнала, свежие первыми: (страница, всего записей)."""
        stmt = select(ModerationAction).order_by(ModerationAction.created_at.desc(), ModerationAction.id).offset(offset).limit(limit)
        total = self.session.scalar(select(func.count(ModerationAction.id))) or 0
        return list(self.session.scalars(stmt).unique().all()), total
