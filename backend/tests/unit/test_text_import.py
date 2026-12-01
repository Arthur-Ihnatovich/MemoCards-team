import pytest

from app.core.text_import import MAX_ITEMS, detect_separator, parse_import_text


@pytest.mark.parametrize(
    "text, separator",
    [
        ("Производная $x^2$ ; $2x$\nПроизводная $\\sin x$ ; $\\cos x$", "semicolon"),
        ("dog\tсобака\ncat\tкошка", "tab"),
        ("dog — собака\ncat – кошка\nfox - лиса", "dash"),
        ("a | b\nc | d", "pipe"),
    ],
)
def test_detects_separator(text, separator):
    assert detect_separator(text) == separator
    assert len(parse_import_text(text).items) == text.count("\n") + 1


def test_splits_by_first_separator_only():
    result = parse_import_text("Формула ; $a;b$ ; ещё")
    assert result.items[0].front == "Формула"
    assert result.items[0].back == "$a;b$ ; ещё"


def test_skips_empty_lines_and_comments():
    result = parse_import_text("# мои карточки\n\nвопрос ; ответ\n   \n")
    assert [(i.line, i.front, i.back) for i in result.items] == [(3, "вопрос", "ответ")]
    assert result.errors == []


def test_reports_bad_lines_with_numbers():
    result = parse_import_text("вопрос ; ответ\nбез разделителя\n ; пустой вопрос")
    assert len(result.items) == 1
    assert [(e.line, e.message) for e in result.errors] == [
        (2, "Нет разделителя в строке"),
        (3, "Пустой вопрос или ответ"),
    ]


def test_explicit_separator_overrides_detection():
    result = parse_import_text("a;b - c", separator="dash")
    assert (result.items[0].front, result.items[0].back) == ("a;b", "c")


def test_limit_of_items():
    text = "\n".join(f"q{i} ; a{i}" for i in range(MAX_ITEMS + 3))
    result = parse_import_text(text)
    assert len(result.items) == MAX_ITEMS
    assert result.errors and "не больше" in result.errors[0].message


def test_text_without_any_separator():
    result = parse_import_text("просто текст\nещё текст")
    assert result.separator is None
    assert len(result.errors) == 2


def test_unknown_separator_name():
    with pytest.raises(ValueError):
        parse_import_text("a ; b", separator="comma")
