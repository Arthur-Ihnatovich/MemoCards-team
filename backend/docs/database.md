# База данных

## 1. СУБД и версия

- **PostgreSQL 17** (на машинах разработчиков — 17.11, служба Windows `postgresql-x64-17`;
  в Docker — образ `postgres:17-alpine`). Кодировка UTF8.
- Расширение `pg_trgm` (поиск по похожему названию колоды в каталоге) создаёт первая миграция.
- Драйвер — psycopg 3, доступ из кода — SQLAlchemy 2 (ORM), схема — миграции Alembic.

## 2. Как подключиться локально

```powershell
# один раз: создать базы (пароль пользователя postgres задан при установке PostgreSQL)
psql -U postgres -c "CREATE DATABASE memocards"
psql -U postgres -c "CREATE DATABASE memocards_test"

# backend/.env
DATABASE_URL=postgresql+psycopg://postgres:<пароль>@localhost:5432/memocards
TEST_DATABASE_URL=postgresql+psycopg://postgres:<пароль>@localhost:5432/memocards_test

# создать таблицы и (по желанию) демо-данные
cd backend
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m scripts.seed            # --reset — очистить все таблицы и заполнить заново
```

Посмотреть данные: `psql -U postgres -d memocards` или pgAdmin (ставится вместе с PostgreSQL).
Тестовую базу (`memocards_test`) интеграционные тесты очищают перед каждым тестом, поэтому
её имя обязано содержать «test» — иначе тесты не запустятся.

## 3. Соглашения об именах

| Что | Правило | Пример |
|---|---|---|
| Таблицы | английские слова во множественном числе, `snake_case` | `users`, `chat_messages`, `study_groups` |
| Таблицы-связки | имена обеих сторон | `deck_tags`, `group_members`, `group_decks`, `room_players` |
| Первичный ключ | `id`, тип `uuid` (создаётся в Python, `uuid4`) | `decks.id`; исключения: `review_log.id` — `bigint` (порядок ответов), `tags.id` — `integer`, `refresh_tokens.jti` |
| Внешний ключ | `<сущность>_id`, на каждом — индекс | `deck_id`, `owner_id`, `host_id` |
| Время | `<событие>_at`, тип `timestamptz`, всё хранится в UTC | `created_at`, `due_at`, `email_verified_at` |
| Флаги | `is_<свойство>` | `is_hidden`, `is_leech`, `is_correct` |
| Перечисления | `varchar` + ограничение `CHECK`, а не тип `ENUM` PostgreSQL (новое значение не требует сложной миграции) | `status IN ('waiting', 'running', …)` |
| Ограничения и индексы | имена задаёт `NAMING_CONVENTION` в `app/db/base.py` | `pk_users`, `fk_cards_deck_id_decks`, `ix_cards_deck_id`, `ck_rooms_seconds_range` |

## 4. Как создаётся и меняется схема

Источник истины — модели в `app/models/`. Таблицы создаются **только миграциями Alembic**
(`alembic/versions/`), вручную в базе ничего не меняем.

```powershell
# 1) поменяли модель в app/models
.\.venv\Scripts\python.exe -m alembic revision --autogenerate -m "что изменили"
# 2) обязательно прочитать созданный файл и поправить (autogenerate не видит, например,
#    смену ondelete у внешнего ключа и перенос данных)
# 3) применить и проверить, что модели и миграции совпадают
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic check
# 4) обновить ER-диаграмму
.\.venv\Scripts\python.exe -m scripts.export_er
```

В Docker миграции применяются сами при старте контейнера (`alembic upgrade head` в `Dockerfile`).
Интеграционные тесты пересоздают схему тестовой базы теми же миграциями, поэтому сломанная
миграция ловится тестами.

| Миграция | Что делает |
|---|---|
| `0001_initial_schema` | вся исходная схема: пользователи, колоды, карточки, теги, прогресс, квизы, группы, чат |
| `0002_learning_steps` | состояния карточки и шаги обучения, «пиявки», снимок для отмены ответа, `users.answer_buttons`; история ответов переживает удаление карточек (`SET NULL`) |
| `0003_indexes` | индексы на все внешние ключи, частичный индекс каталога, журнал модерации, история квизов |
| `0004_email_codes_uploads_direct_read` | коды подтверждения почты, загруженные файлы, личные сообщения (`recipient_id`, `read_at`), системные события чата хранятся как данные |
| `0005_user_language` | язык интерфейса пользователя (`users.language`) |
| `0006_full_text_search` | столбцы `search_vector` (`tsvector`, словарь `russian`) и GIN-индексы для поиска |
| `0007_contest_rooms` | соревнования: `rooms`, `room_players` |

## 5. ER-диаграмма

![ER-диаграмма MemoCards](uml/er-diagram.png)

Исходник — [`uml/er-diagram.puml`](uml/er-diagram.puml) (PlantUML, строится из моделей
командой `python -m scripts.export_er`).

## 6. Таблицы

| Таблица | Что хранит |
|---|---|
| `users` | пользователи: email, хеш пароля (argon2), имя, роль, статус, лимиты повторения, часовой пояс, язык, когда подтверждена почта |
| `refresh_tokens` | выданные refresh-токены (для выхода и обнаружения кражи токена) |
| `email_codes` | коды подтверждения почты и смены почты (только хеши), срок, попытки |
| `uploads` | загруженные файлы: аватарки и вложения чата (сам файл — на диске в `MEDIA_DIR`) |
| `decks`, `cards` | колоды и карточки (Markdown + LaTeX), видимость колоды, порядок карточек |
| `tags`, `deck_tags` | теги колод для каталога |
| `card_progress` | состояние карточки у пользователя: шаг, лёгкость, интервал, когда повторить |
| `review_log` | история ответов (для статистики, тепловой карты и отмены ответа) |
| `quiz_attempts`, `quiz_items` | квизы и их вопросы с ответами |
| `study_groups`, `group_members`, `group_decks` | учебные группы, участники (роль, когда читал чат), общие колоды |
| `chat_messages` | сообщения групп (`group_id`) и личные (`recipient_id`), системные события, вложения |
| `rooms`, `room_players` | соревнования: настройки, вопросы, итоги и места игроков |
| `moderation_actions` | журнал действий администраторов |

## 7. Удаление и индексы

- Удалили пользователя, колоду или группу — зависимые строки удаляются (`ON DELETE CASCADE`).
- Исключение — история: ответы (`review_log`), вопросы квизов и итоги соревнований ссылаются
  на карточку, колоду или организатора с `ON DELETE SET NULL` и хранят название-снимок,
  поэтому статистика не меняется задним числом.
- На каждом внешнем ключе есть индекс. Дополнительно: частичный индекс публичного каталога
  (`visibility = 'public' AND NOT is_hidden`), частичный индекс непрочитанных личных сообщений,
  GIN-индексы `search_vector` для поиска и триграммный индекс названий колод.

## 8. Резервная копия

```powershell
pg_dump -U postgres -d memocards -F c -f memocards.backup     # сохранить
pg_restore -U postgres -d memocards --clean memocards.backup   # восстановить
```

В Docker: `docker compose exec db pg_dump -U memocards memocards > backup.sql`.
