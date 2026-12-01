"""Язык запроса и cookie `lang` (задание 7/2).

Где хранится выбранный язык и почему так (подробно — docs/adr/ADR-0003-ui-language.md):
1. cookie `lang` (ставит сервер в PUT /api/language, живёт год) — выбор в этом браузере,
   работает и до входа в аккаунт; сервер видит его в каждом запросе со своего адреса;
2. users.language — выбор в профиле: следует за человеком на любое устройство и задаёт
   язык писем (код подтверждения почты приходит на языке интерфейса);
3. заголовок Accept-Language — язык браузера; им же клиент сообщает язык интерфейса
   в каждом запросе к API (на другой порт браузер cookie без credentials не отправляет);
4. ничего не подошло — русский.

LanguageMiddleware выбирает язык по этому порядку и кладёт его в current_language
(app/core/i18n.py): оттуда его берут переводчик ошибок и подписи интервалов.
"""
from http.cookies import SimpleCookie

from fastapi import Response

from app.core.i18n import DEFAULT, current_language, normalize_language, parse_accept_language


class LanguageCookie:
    """Чтение и запись cookie с языком интерфейса."""

    name = "lang"
    max_age = 365 * 24 * 3600  # год: выбор языка — надолго

    @classmethod
    def read(cls, cookie_header: str | None) -> str | None:
        if not cookie_header:
            return None
        cookies = SimpleCookie()
        try:
            cookies.load(cookie_header)
        except Exception:  # noqa: BLE001 — испорченная cookie не должна ломать запрос
            return None
        morsel = cookies.get(cls.name)
        return normalize_language(morsel.value) if morsel else None

    @classmethod
    def write(cls, response: Response, lang: str) -> None:
        # httponly=False: сайт читает cookie сам, чтобы сразу показать страницу на нужном языке;
        # samesite=lax: cookie не уходит на чужие сайты, но работает при обычных переходах
        response.set_cookie(cls.name, lang, max_age=cls.max_age, path="/", samesite="lax", httponly=False)


def resolve_language(headers: dict[str, str], query_lang: str | None = None) -> tuple[str, str]:
    """Язык запроса и откуда он взят: query (только WebSocket), cookie, header или default."""
    if lang := normalize_language(query_lang):
        return lang, "query"
    if lang := LanguageCookie.read(headers.get("cookie")):
        return lang, "cookie"
    if lang := parse_accept_language(headers.get("accept-language")):
        return lang, "header"
    return DEFAULT, "default"


class LanguageMiddleware:
    """Для каждого запроса определяет язык и отвечает заголовком Content-Language."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        headers = {key.decode("latin-1").lower(): value.decode("latin-1") for key, value in scope.get("headers", [])}
        query_lang = None
        if scope["type"] == "websocket":
            # WebSocket: язык передаётся в адресе (/ws?token=…&lang=be)
            for part in scope.get("query_string", b"").decode("latin-1").split("&"):
                name, _, value = part.partition("=")
                if name == "lang":
                    query_lang = value
        lang, source = resolve_language(headers, query_lang)
        scope.setdefault("state", {})["language_source"] = source
        token = current_language.set(lang)

        async def send_with_language(message) -> None:
            if message["type"] == "http.response.start":
                message["headers"] = [*message.get("headers", []), (b"content-language", lang.encode())]
            await send(message)

        try:
            await self.app(scope, receive, send_with_language)
        finally:
            current_language.reset(token)
