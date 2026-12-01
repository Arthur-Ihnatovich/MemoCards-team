# Матрица трассируемости требований

Для каждого требования видно, где оно реализовано (API, код сервера, экран клиента)
и чем проверено (тесты). Источники требований:

- **UC 2.x** — варианты использования из документа
  командный документ «Варианты использования и сценарии» (задание 2/2);
- **Отчёт N/M** — задания курса, которые добавляют требования к приложению.

Пути: сервер — от `backend/app/`, тесты сервера — от `backend/tests/`, клиент — от `frontend/src/`.

## Варианты использования

| Требование | API | Сервер | Клиент | Тесты | Статус |
|---|---|---|---|---|---|
| **UC 2.1** Регистрация | `POST /api/auth/register`, `POST /api/auth/verify-email` | `services/auth_service.py`, `services/email_service.py` | `pages/Auth.jsx`, `pages/VerifyEmail.jsx` | `unit/test_auth_service.py`, `unit/test_email_service.py`, `integration/test_api_auth.py` | ✅ |
| **UC 2.2** Аутентификация | `POST /api/auth/login`, `/refresh`, `/logout`, `GET /api/auth/me` | `services/auth_service.py`, `core/security.py` | `pages/Auth.jsx`, `context/AuthContext.jsx`, `api/client.js` (обновление токена) | `unit/test_auth_service.py`, `unit/test_security.py`, `integration/test_api_auth.py` | ✅ |
| **UC 2.3** Создание учебной карточки (с LaTeX) | `POST /api/decks`, `POST /api/decks/{id}/cards`, `POST /api/decks/{id}/import` | `services/deck_service.py`, `core/text_import.py` | `pages/CardEditor.jsx`, `components/FormulaToolbar.jsx`, `pages/ImportCards.jsx`, `lib/markdown.js` | `unit/test_text_import.py`, `integration/test_api_decks.py`, `FormulaToolbar.test.js`, `markdown.test.js` | ✅ |
| **UC 2.4** Редактирование учебной карточки | `PATCH /api/cards/{id}`, `PUT /api/decks/{id}/cards/order` | `services/deck_service.py` (права — `can_edit`) | `pages/CardEditor.jsx`, `pages/DeckDetail.jsx` | `unit/test_deck_permissions.py`, `integration/test_api_decks.py` | ✅ |
| **UC 2.5** Удаление учебной карточки | `DELETE /api/cards/{id}` | `services/deck_service.py`; история ответов остаётся (`SET NULL`) | `pages/DeckDetail.jsx`, `pages/CardEditor.jsx` | `integration/test_api_decks.py`, `integration/test_api_study.py` | ✅ |
| **UC 2.6** Прохождение квиза | `POST /api/quizzes`, `POST /api/quizzes/{id}/submit`, `GET /api/quizzes/{id}`, `GET /api/quizzes` | `services/quiz_service.py`, `core/quiz_builder.py` | `pages/Quiz.jsx` | `unit/test_quiz_builder.py`, `integration/test_api_study.py`, `pages/Quiz.test.jsx` | ✅ |
| **UC 2.7** Участие в многопользовательской комнате | `POST /api/groups/{id}/rooms`, `POST /api/rooms/{id}/join`, `/leave`, `/start`, `GET /api/groups/{id}/leaderboard`; WebSocket `room_answer`, `room_sync` | `services/room_service.py`, `realtime/contest.py`, `core/contest.py` | `components/group/GroupRoomsTab.jsx`, `pages/Room.jsx`, `lib/roomGame.js` | `unit/test_contest.py`, `unit/test_room_service.py`, `integration/test_api_rooms.py`, `roomGame.test.js` | ✅ |
| **UC 2.8** Управление пользователями | `GET /api/admin/users`, `PATCH /api/admin/users/{id}` | `services/admin_service.py`; заблокированного отключает WebSocket (4403) | `pages/Admin.jsx` | `integration/test_api_admin.py` | ✅ |
| **UC 2.9** Модерация учебных карточек | `GET /api/admin/decks`, `PATCH /api/admin/decks/{id}`, `DELETE /api/admin/decks/{id}`, `DELETE /api/admin/cards/{id}`, `GET /api/admin/actions` | `services/admin_service.py`, таблица `moderation_actions` | `pages/Admin.jsx` | `integration/test_api_admin.py` | ✅ |
| **UC 2.10** Просмотр статистики системы | `GET /api/admin/stats` | `services/admin_service.py` | `pages/Admin.jsx` | `integration/test_api_admin.py` | ✅ |

## Требования из заданий курса

| Требование | API | Сервер | Клиент | Тесты | Статус |
|---|---|---|---|---|---|
| **Отчёт 4/3** Документация API (Swagger) | `/docs`, `api/openapi.yaml` | `api/openapi.py`, `scripts/export_openapi.py` | — | `integration` (схема строится при каждом запуске) | ✅ |
| **Отчёт 4/4** Клиент и сервер на разных компьютерах | `GET /api/health`, CORS | `core/config.py` (`CORS_ORIGINS`) | `api/config.js` (`VITE_API_URL`) | ручная проверка по [`deployment.md`](../deployment.md) | ✅ |
| **Отчёт 5/2** Групповой чат по WebSocket | WebSocket `/ws`, канал `group:<id>`; `GET/POST /api/groups/{id}/messages` | `realtime/`, `services/chat_service.py`, `services/group_service.py` | `components/Chat.jsx`, `components/group/useGroupChat.js`, `context/RealtimeContext.jsx` | `unit/test_chat_service.py`, `unit/test_group_service.py`, `integration/test_api_groups.py` | ✅ |
| **Отчёт 5/3, 5/4** Дизайн и формы чата | — | — | `components/Chat.jsx`, `styles/pages/_chat.scss`, макеты в Figma | скриншоты на 1440 / 820 / 390 px | ✅ |
| **Отчёт 6/1** Журналирование и модульные тесты на клиенте | `POST /api/logs` | `services/client_log_service.py` (`logs/client.txt`) | `lib/logger.js`; тесты `*.test.js(x)` | `unit/test_client_log_service.py`, `logger.test.js`, ещё 11 файлов тестов клиента (74 теста) | ✅ |
| **Отчёт 6/2** Базовый функционал: повторение, колоды, каталог | `/api/study/*`, `/api/decks/catalog`, `POST /api/decks/{id}/copy` | `services/study_service.py`, `core/sm2.py`, `core/study_math.py` | `pages/Dashboard.jsx`, `pages/Study.jsx`, `pages/Explore.jsx`, `pages/DeckDetail.jsx` | `unit/test_sm2.py`, `unit/test_study_service.py`, `unit/test_study_math.py`, `integration/test_api_study.py`, `Study.test.jsx` | ✅ |
| **Отчёт 6/3** Подтверждение email и аватар | `/api/auth/verify-email*`, `POST /api/users/me/email*`, `PUT/DELETE /api/users/me/avatar` | `services/email_service.py`, `services/upload_service.py`, `infra/mailer.py`, `infra/storage.py` | `pages/VerifyEmail.jsx`, `pages/Profile.jsx`, `lib/image.js` (обрезка) | `unit/test_email_service.py`, `unit/test_upload_service.py`, `integration/test_api_sprint6.py` | ✅ |
| **Отчёт 6/4** Личные сообщения | `/api/dialogs/*`, WebSocket `dm:<id>`, события `direct_message`, `direct_read` | `services/direct_service.py` | `pages/Messages.jsx`, `components/chat/useDirectChat.js` | `unit/test_direct_service.py`, `integration/test_api_sprint6.py` | ✅ |
| **Отчёт 7/1** Контейнеризация Docker | — | `Dockerfile`, `deploy/docker-compose.yml`, `deploy/.env.example` | `frontend/Dockerfile`, `frontend/nginx.conf` | проверен только синтаксис YAML; сборка не проверена: на машинах команды нет Docker | ⚠️ проверить сборку |
| **Отчёт 7/2** Мультиязычность | `GET/PUT /api/language`, заголовок `Accept-Language` | `api/language.py`, `core/i18n.py`, `core/translations.py` | `i18n/core.js`, `i18n/I18nProvider.jsx`, `i18n/texts/*` | `unit/test_i18n.py`, `i18n.test.js` | ✅ |
| **Отчёт 7/3** Полнотекстовый поиск | `GET /api/search` | `services/search_service.py`, `repositories/search_repository.py` (миграция 0006) | `pages/Search.jsx`, `components/SearchBar.jsx` | `integration/test_api_search.py`, `Search.test.jsx` | ✅ |
| **Отчёт 7/4** Руководство пользователя | — | — | скриншоты экранов | — | ✅ `07-Руководство-пользователя.docx` |

## Нефункциональные требования

| Требование | Где обеспечено | Чем проверено |
|---|---|---|
| Безопасность паролей и сессий | argon2, JWT с коротким access-токеном, ротация refresh-токенов с обнаружением повторного использования, лимит неудачных входов | `unit/test_auth_service.py`, `unit/test_security.py` |
| Защита от XSS | Markdown с `html: false`, файлы с `nosniff`, тип файла по содержимому | `markdown.test.js`, `unit/test_upload_service.py` |
| Адаптивность и доступность | брейкпоинты 640 / 1024 / 1280, фокус в диалогах, клавиатура, MathML для формул | `ui.test.jsx`, скриншоты 1440 / 820 / 390 px |
| Журналирование сервера | `core/logging_config.py`: `logs/log.txt` с ротацией; `api/middleware.py`: `X-Request-ID` | `unit/test_infrastructure.py` |
