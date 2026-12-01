# MemoCards — backend

Сервер MemoCards — веб-приложения для учебных карточек с формулами LaTeX: интервальное
повторение (SM-2 с шагами обучения, как в Anki), квизы, учебные группы с чатом,
личные сообщения, полнотекстовый поиск и соревнования в реальном времени.
Клиент — в репозитории [`frontend`](../frontend/README.md).

**Стек:** Python 3.14 · FastAPI · SQLAlchemy 2 · Alembic · PostgreSQL 17 · WebSocket · pytest
([почему такой](docs/adr/ADR-0001-technology-stack.md)).

В этом репозитории лежит и **вся документация проекта** — каталог [`docs/`](docs/README.md).

## Как запустить

Нужны Python 3.12+ и PostgreSQL 15+ с базами `memocards` и `memocards_test`.

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env          # пароль от PostgreSQL, JWT_SECRET
alembic upgrade head            # таблицы
python -m scripts.seed          # демо-данные: artur@example.com / admin@example.com, пароль memocards2026
uvicorn app.main:app --reload   # на Windows при зависании перезапуска — без --reload
```

- Swagger UI: http://127.0.0.1:8000/docs — кнопка **Authorize**: email в поле *username*.
- Проверка: `GET http://127.0.0.1:8000/api/health` → `{"status": "ok", "database": "ok"}`.
- Письма с кодом подтверждения при разработке не отправляются, а лежат в `mail-outbox/`.
- Всё сразу в Docker (сервер, клиент, база, почта): `cd deploy; docker compose up --build`.

Подробно — [`docs/deployment.md`](docs/deployment.md): переменные окружения, Docker,
клиент и сервер на разных компьютерах, частые проблемы.

## Тесты и полезные команды

```powershell
pytest                                # все тесты, нужна отдельная локальная база memocards_test
pytest tests/unit                     # только модульные, база не нужна
python -m scripts.export_openapi      # обновить api/openapi.yaml после изменения API
python -m scripts.export_er           # обновить ER-диаграмму после изменения моделей
alembic revision --autogenerate -m "что изменили"; alembic upgrade head; alembic check
```

## Где узнать больше

| Вопрос | Документ |
|---|---|
| Как устроен сервер, где код каждой возможности | [`docs/architecture.md`](docs/architecture.md) |
| Какие есть запросы API | [`api/openapi.yaml`](api/openapi.yaml), Swagger UI на `/docs` |
| Протокол WebSocket (чат, личные сообщения, соревнования) | [`docs/realtime.md`](docs/realtime.md) |
| Таблицы, миграции, ER-диаграмма | [`docs/database.md`](docs/database.md) |
| Архитектура в картинках (C4) | [`docs/c4/`](docs/c4/README.md) |
| Почему так решили | [`docs/adr/`](docs/adr) |
| Какие требования где реализованы | [`docs/requirements/traceability.md`](docs/requirements/traceability.md) |
| Как работать в команде: ветки, PR, ревью | [`CONTRIBUTING.md`](CONTRIBUTING.md) |
| Что изменилось и когда релиз | [`CHANGELOG.md`](CHANGELOG.md), [`docs/release-plan.md`](docs/release-plan.md) |
| Полное оглавление | [`docs/README.md`](docs/README.md) |
