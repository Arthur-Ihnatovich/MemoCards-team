"""Мультиязычность на сервере (задание 7/2): выбор языка запроса и перевод сообщений."""
from datetime import timedelta

import pytest

from app.api.language import LanguageCookie, resolve_language
from app.core.i18n import current_language, normalize_language, parse_accept_language, translate
from app.core.sm2 import interval_label


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        ("en-US,en;q=0.9,ru;q=0.8", "en"),
        ("be-BY,be;q=0.9", "be"),
        ("de-DE,de;q=0.9,be;q=0.5,ru;q=0.4", "be"),  # немецкого нет — берём следующий по приоритету
        ("ru;q=0.5, en;q=0.8", "en"),  # порядок не важен, важен q
        ("fr-FR", None),
        ("", None),
        (None, None),
    ],
)
def test_accept_language(header, expected):
    assert parse_accept_language(header) == expected


def test_language_priority_cookie_then_header_then_default():
    assert resolve_language({"cookie": "lang=be; other=1", "accept-language": "en"}) == ("be", "cookie")
    assert resolve_language({"accept-language": "en-GB"}) == ("en", "header")
    assert resolve_language({"cookie": "lang=xx"}) == ("ru", "default")  # неизвестный язык в cookie не ломает
    assert resolve_language({}, query_lang="en") == ("en", "query")  # WebSocket: ?lang=en
    assert LanguageCookie.read("garbage;;;=") is None
    assert normalize_language("BE-by") == "be"


def test_exact_and_template_messages_are_translated():
    assert translate("Колода не найдена", "en") == "Deck not found"
    assert translate("Колода не найдена", "be") == "Калода не знойдзена"
    assert translate("Колода не найдена", "ru") == "Колода не найдена"
    # шаблон: число из русского текста попадает в перевод
    assert translate("Минимум 8 символов", "en") == "Must be at least 8 characters"
    assert translate("Неверный код. Осталось попыток: 3", "be") == "Няправільны код. Засталося спроб: 3"
    # перевода нет — остаётся исходный текст, а не пустота
    assert translate("Какая-то новая ошибка", "en") == "Какая-то новая ошибка"


def test_default_language_comes_from_the_request_context():
    token = current_language.set("en")
    try:
        assert translate("Группа не найдена") == "Group not found"
    finally:
        current_language.reset(token)
    assert translate("Группа не найдена") == "Группа не найдена"


@pytest.mark.parametrize(
    ("delta", "lang", "label"),
    [
        (timedelta(minutes=10), "ru", "10 мин"),
        (timedelta(minutes=10), "en", "10 min"),
        (timedelta(minutes=10), "be", "10 хв"),
        (timedelta(days=45), "ru", "1,5 мес"),
        (timedelta(days=45), "en", "1.5 mo"),
        (timedelta(days=4), "be", "4 дн"),
    ],
)
def test_interval_labels_in_three_languages(delta, lang, label):
    assert interval_label(delta, lang) == label
