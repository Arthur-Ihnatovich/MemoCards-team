"""Разбор текста для массового импорта карточек.

Формат: одна карточка — одна строка «вопрос <разделитель> ответ».
Пустые строки и строки, начинающиеся с #, пропускаются.
Строка делится по ПЕРВОМУ разделителю, поэтому в ответе он может встречаться.

Разделитель можно указать явно или определить автоматически: выбирается тот,
который встречается в наибольшем числе строк.
"""
from dataclasses import dataclass, field

MAX_ITEMS = 500
MAX_SIDE_LENGTH = 5000

SEPARATORS: dict[str, tuple[str, ...]] = {
    "tab": ("\t",),
    "semicolon": (";",),
    "dash": (" — ", " – ", " - "),
    "pipe": ("|",),
}
SEPARATOR_LABELS = {
    "tab": "табуляция",
    "semicolon": "точка с запятой",
    "dash": "тире",
    "pipe": "вертикальная черта",
}


@dataclass(frozen=True)
class ParsedCard:
    line: int
    front: str
    back: str


@dataclass(frozen=True)
class ParseProblem:
    line: int
    text: str
    message: str


@dataclass
class ImportParseResult:
    separator: str | None
    items: list[ParsedCard] = field(default_factory=list)
    errors: list[ParseProblem] = field(default_factory=list)


def _meaningful_lines(text: str) -> list[tuple[int, str]]:
    result = []
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if line and not line.startswith("#"):
            result.append((number, raw))
    return result


def _split(line: str, variants: tuple[str, ...]) -> tuple[str, str] | None:
    # берём самый левый из подходящих разделителей
    best: tuple[int, str] | None = None
    for sep in variants:
        index = line.find(sep)
        if index != -1 and (best is None or index < best[0]):
            best = (index, sep)
    if best is None:
        return None
    index, sep = best
    return line[:index], line[index + len(sep):]


def detect_separator(text: str) -> str | None:
    lines = [line for _, line in _meaningful_lines(text)]
    best_name, best_count = None, 0
    for name, variants in SEPARATORS.items():
        count = sum(1 for line in lines if _split(line, variants) is not None)
        if count > best_count:
            best_name, best_count = name, count
    return best_name


def parse_import_text(text: str, separator: str = "auto") -> ImportParseResult:
    if separator != "auto" and separator not in SEPARATORS:
        raise ValueError(f"Неизвестный разделитель: {separator}")

    name = detect_separator(text) if separator == "auto" else separator
    result = ImportParseResult(separator=name)
    lines = _meaningful_lines(text)
    if name is None:
        result.errors.extend(
            ParseProblem(number, raw.strip(), "Не найден разделитель между вопросом и ответом")
            for number, raw in lines
        )
        return result

    variants = SEPARATORS[name]
    for number, raw in lines:
        if len(result.items) >= MAX_ITEMS:
            result.errors.append(
                ParseProblem(number, raw.strip(), f"За один раз можно импортировать не больше {MAX_ITEMS} карточек")
            )
            break
        parts = _split(raw, variants)
        if parts is None:
            result.errors.append(ParseProblem(number, raw.strip(), "Нет разделителя в строке"))
            continue
        front, back = parts[0].strip(), parts[1].strip()
        if not front or not back:
            result.errors.append(ParseProblem(number, raw.strip(), "Пустой вопрос или ответ"))
            continue
        if len(front) > MAX_SIDE_LENGTH or len(back) > MAX_SIDE_LENGTH:
            result.errors.append(
                ParseProblem(number, raw.strip()[:80], f"Сторона карточки длиннее {MAX_SIDE_LENGTH} символов")
            )
            continue
        result.items.append(ParsedCard(number, front, back))
    return result
