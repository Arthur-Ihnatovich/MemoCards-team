import logging
import time
import uuid

logger = logging.getLogger("app.http")


class RequestLoggingMiddleware:
    """Пишет в журнал каждый HTTP-запрос: метод, путь, код ответа, время, адрес клиента.

    Каждому запросу даётся короткий номер (request id). Он же уходит клиенту в заголовке
    X-Request-ID: по нему ошибку из браузера легко найти в журнале сервера.
    """

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        started = time.perf_counter()
        request_id = uuid.uuid4().hex[:8]
        status = {"code": 500}

        async def send_wrapper(message) -> None:
            if message["type"] == "http.response.start":
                status["code"] = message["status"]
                message.setdefault("headers", [])
                message["headers"] = [*message["headers"], (b"x-request-id", request_id.encode())]
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            elapsed_ms = (time.perf_counter() - started) * 1000
            client = (scope.get("client") or ("?", 0))[0]
            level = logging.ERROR if status["code"] >= 500 else logging.INFO
            logger.log(
                level,
                "%s %s → %s (%.0f мс) [запрос %s, клиент %s]",
                scope["method"],
                scope["path"],
                status["code"],
                elapsed_ms,
                request_id,
                client,
            )
