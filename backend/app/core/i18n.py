"""Языки интерфейса (задание 7/2): русский, белорусский, английский.

Код сервера пишет сообщения по-русски (так его читает команда). Перед отправкой клиенту
сообщение переводится на язык запроса по словарю app/core/translations.py.

Язык запроса определяет app/api/language.py (cookie lang → заголовок Accept-Language → ru)
и кладёт его в current_language. Это «контекстная переменная»: у каждого запроса своё значение,
даже если сервер обрабатывает много запросов одновременно.
"""
import re
from contextvars import ContextVar

from app.core.translations import MESSAGES

SUPPORTED = ("ru", "be", "en")
DEFAULT = "ru"

current_language: ContextVar[str] = ContextVar("current_language", default=DEFAULT)


def normalize_language(value: str | None) -> str | None:
    """«be-BY», «EN» → «be», «en». Неизвестный язык → None."""
    if not value:
        return None
    code = value.strip().lower().replace("_", "-").split("-")[0]
    return code if code in SUPPORTED else None


def parse_accept_language(header: str | None) -> str | None:
    """Первый поддерживаемый язык из заголовка браузера, с учётом приоритетов q.

    «en-US,en;q=0.9,ru;q=0.8» → en; «de-DE,de;q=0.9,be;q=0.5» → be.
    """
    if not header:
        return None
    weighted: list[tuple[float, int, str]] = []
    for index, part in enumerate(header.split(",")):
        piece = part.strip()
        if not piece:
            continue
        name, _, params = piece.partition(";")
        quality = 1.0
        if params.strip().startswith("q="):
            try:
                quality = float(params.strip()[2:])
            except ValueError:
                quality = 0.0
        code = normalize_language(name)
        if code and quality > 0:
            weighted.append((-quality, index, code))
    return min(weighted)[2] if weighted else None


# --- перевод сообщений ---
def _compile(template: str) -> re.Pattern[str]:
    """«Минимум {n} символов» → регулярное выражение, которое достаёт n из готового текста."""
    pattern = re.escape(template)
    pattern = re.sub(r"\\\{(\w+)\\\}", r"(?P<\1>.+?)", pattern)
    return re.compile(pattern)


_EXACT = {text: variants for text, variants in MESSAGES.items() if "{" not in text}
_TEMPLATES = [(_compile(text), variants) for text, variants in MESSAGES.items() if "{" in text]


def translate(text: str | None, lang: str | None = None) -> str | None:
    """Перевести русское сообщение сервера на язык lang (по умолчанию — язык текущего запроса).

    Сначала ищется точное совпадение, потом шаблон с подстановками: «Минимум 8 символов»
    подходит под «Минимум {n} символов», и в перевод подставляется то же n.
    Если перевода нет, возвращается исходный текст: лучше по-русски, чем пусто.
    """
    lang = lang or current_language.get()
    if not text or lang == DEFAULT:
        return text
    variants = _EXACT.get(text)
    if variants is not None:
        return variants.get(lang, text)
    for pattern, template_variants in _TEMPLATES:
        match = pattern.fullmatch(text)
        if match and lang in template_variants:
            return template_variants[lang].format(**match.groupdict())
    return text


def translate_fields(fields: dict[str, str], lang: str | None = None) -> dict[str, str]:
    return {name: translate(message, lang) or message for name, message in fields.items()}
