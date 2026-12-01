import logging
from datetime import datetime

from fastapi import APIRouter, Response, status
from pydantic import BaseModel
from sqlalchemy import text

from app import __version__
from app.api.deps import DbSession
from app.core.clock import utcnow

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["Служебное"])


class HealthOut(BaseModel):
    status: str
    database: str
    version: str
    time: datetime


@router.get(
    "/health",
    response_model=HealthOut,
    summary="Проверка работоспособности",
    responses={503: {"model": HealthOut, "description": "Приложение работает, но база данных недоступна"}},
)
def health(db: DbSession, response: Response) -> HealthOut:
    """200 — всё в порядке; 503 — приложение запущено, но база недоступна."""
    try:
        db.execute(text("SELECT 1"))
        database = "ok"
    except Exception:  # noqa: BLE001
        logger.error("Health-check: база данных недоступна", exc_info=True)
        database = "unavailable"
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthOut(
        status="ok" if database == "ok" else "degraded", database=database, version=__version__, time=utcnow()
    )
