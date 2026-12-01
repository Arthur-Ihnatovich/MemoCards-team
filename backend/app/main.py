"""Точка входа: `uvicorn app.main:app --reload`, документация — http://127.0.0.1:8000/docs"""
import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app import __version__
from app.api import openapi
from app.api.error_handlers import register_error_handlers
from app.api.language import LanguageMiddleware
from app.api.middleware import RequestLoggingMiddleware
from app.api.routes import (
    admin,
    auth,
    client_logs,
    decks,
    dialogs,
    groups,
    health,
    language,
    quizzes,
    rooms,
    search,
    study,
    uploads,
    users,
)
from app.core.config import DEFAULT_JWT_SECRET, get_settings
from app.core.logging_config import setup_logging
from app.db.session import SessionLocal, engine
from app.realtime import router as realtime
from app.realtime.hub import manager
from app.services import factory
from app.services.contest import NullContestEngine
from app.services.notifier import NullNotifier

setup_logging()
logger = logging.getLogger("app")

DESCRIPTION = """
**MemoCards** — учебные карточки с формулами LaTeX, интервальное повторение (SM-2),
квизы и учебные группы с чатом в реальном времени.

### Как попробовать
1. `POST /api/auth/register` или `POST /api/auth/login` → в ответе `tokens.access_token`.
2. Кнопка **Authorize** вверху: email в поле *username*, пароль — в *password*.
3. Дальше все запросы выполняются от имени этого пользователя.

После регистрации на почту приходит код: `POST /api/auth/verify-email`. Пока почта не подтверждена,
остальные эндпоинты отвечают 403 `email_not_verified`. В режиме разработки письма не уходят
в интернет, а лежат в папке `mail-outbox/` (и тема письма с кодом видна в журнале сервера).

### Ошибки
Любая ошибка возвращается в одном формате:
```json
{"error": {"code": "email_taken", "message": "Этот email уже зарегистрирован",
           "fields": {"email": "Этот email уже зарегистрирован"}}}
```
`fields` — сообщения для конкретных полей формы (их показывает фронтенд).

### WebSocket `/ws?token=<access_token>`
Одно соединение на клиента. Сообщения — JSON `{"type", "channel", "payload"}`.
Каналы: `group:<id>` — чат группы, `dm:<id собеседника>` — личная переписка,
`room:<id>` — соревнование (вопросы, ответы `room_answer`, счёт; `room_sync` — где сейчас игра).
Клиент отправляет `message`, `typing`, `ping`; сервер присылает `hello` (кто онлайн),
`message`, `presence`, `typing`, `message_deleted`, `member_joined`, `member_left`,
`group_decks_changed`, `group_updated`, `group_deleted`, `removed_from_group`,
личные: `direct_message`, `direct_message_deleted`, `direct_read`; а также `error`, `pong`.
Сообщение группы мгновенно доставляется всем её участникам, которые онлайн;
личное — во все вкладки получателя (а если он офлайн, ждёт его в базе).
"""

TAGS = [
    {"name": "Авторизация", "description": "Регистрация, вход, JWT-токены"},
    {"name": "Профиль", "description": "Данные и настройки текущего пользователя"},
    {"name": "Колоды и карточки", "description": "Колоды, карточки с формулами, каталог, импорт"},
    {"name": "Обучение", "description": "Интервальное повторение SM-2, сводка, активность"},
    {"name": "Квизы", "description": "Проверка знаний с вариантами ответа"},
    {"name": "Учебные группы и чат", "description": "Группы, приглашения, общие колоды, чат"},
    {"name": "Личные сообщения", "description": "Переписка двух людей и «Поддержка»"},
    {"name": "Файлы", "description": "Картинки и документы для чата"},
    {"name": "Поиск", "description": "Полнотекстовый поиск по колодам, карточкам и сообщениям"},
    {"name": "Соревнования", "description": "Игра в группе: одни вопросы всем, очки за скорость, рейтинг"},
    {"name": "Администрирование", "description": "Только для роли admin"},
    {"name": "Служебное", "description": "Проверка работоспособности, журнал браузера"},
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    manager.bind_loop(asyncio.get_running_loop())
    settings = get_settings()
    if settings.jwt_secret == DEFAULT_JWT_SECRET:
        if settings.environment == "production":
            # с известным всем ключом любой может подписать себе токен администратора
            raise RuntimeError("JWT_SECRET не задан: в production сервер с ключом по умолчанию не запускается")
        logger.warning("JWT_SECRET не задан: используется небезопасный ключ для разработки")
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        logger.info("База данных доступна")
        # игры живут в памяти сервера: те, что шли до перезапуска, продолжить нельзя — закрываем их
        with SessionLocal() as db:
            factory.room_service(db, NullNotifier(), NullContestEngine()).cancel_unfinished()
    except Exception:  # noqa: BLE001
        logger.critical("База данных недоступна: проверьте DATABASE_URL и что PostgreSQL запущен", exc_info=True)
    logger.info("MemoCards API %s запущен (%s)", __version__, settings.environment)
    yield
    logger.info("MemoCards API остановлен")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="MemoCards API",
        version=__version__,
        description=DESCRIPTION,
        openapi_tags=TAGS,
        lifespan=lifespan,
        swagger_ui_parameters={"persistAuthorization": True, "docExpansion": "none", "defaultModelsExpandDepth": 0},
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(LanguageMiddleware)  # язык запроса: cookie lang → Accept-Language → ru (задание 7/2)
    register_error_handlers(app)

    for router in (
        auth.router,
        users.router,
        decks.router,
        decks.cards_router,
        study.router,
        quizzes.router,
        groups.router,
        groups.messages_router,
        dialogs.router,
        uploads.router,
        search.router,
        rooms.router,
        admin.router,
        health.router,
        client_logs.router,
        language.router,
        realtime.router,
    ):
        app.include_router(router)
    openapi.install(app)  # ответы 422 в схеме — в нашем едином формате ошибок
    return app


app = create_app()
