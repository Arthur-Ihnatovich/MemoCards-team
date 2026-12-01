"""Журнал браузера (задание 6/1): клиент присылает сюда ошибки и важные события."""
from fastapi import APIRouter, Request, status
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from app.api.deps import ClientLogServiceDep, OptionalUser
from app.api.routes import errors
from app.schemas.client_log import ClientLogBatch

router = APIRouter(prefix="/api/logs", tags=["Служебное"])

MAX_BODY_BYTES = 256 * 1024


@router.post(
    "",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Записи журнала из браузера",
    responses=errors(422, 429),
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ClientLogBatch"}}},
        }
    },
)
async def ingest(request: Request, user: OptionalUser, logs: ClientLogServiceDep) -> None:
    """Тело — JSON `ClientLogBatch`. Его можно прислать и с `Content-Type: text/plain`:
    так отправляет `navigator.sendBeacon` при закрытии вкладки (иначе браузер требует
    лишний предварительный CORS-запрос, а при закрытии вкладки его уже никто не дождётся).
    Вход не обязателен: ошибки бывают и на странице входа. Записи пишутся в `logs/client.txt`."""
    raw = await request.body()
    try:
        batch = ClientLogBatch.model_validate_json(raw[:MAX_BODY_BYTES])
    except ValidationError as exc:
        # тот же формат ответа 422, что и у остальных эндпоинтов
        raise RequestValidationError(exc.errors()) from exc
    client_ip = request.client.host if request.client else "?"
    # запись в файл — медленная операция: выполняем её в пуле потоков, а не в цикле событий
    await run_in_threadpool(
        logs.ingest,
        batch,
        user_id=user.id if user else None,
        client_ip=client_ip,
        user_agent=request.headers.get("user-agent", ""),
    )
