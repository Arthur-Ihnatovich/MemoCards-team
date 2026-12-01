"""Сборка квиза с множественным выбором.

Для каждой выбранной карточки: вопрос — её лицевая сторона, правильный ответ —
оборот, а три неправильных варианта берутся из оборотов других карточек той же
колоды. Одинаковые ответы (без учёта регистра и пробелов) не повторяются.
"""
import random
import uuid
from dataclasses import dataclass
from collections.abc import Sequence

OPTIONS_PER_QUESTION = 4
MIN_CARDS = OPTIONS_PER_QUESTION


class NotEnoughCards(ValueError):
    pass


@dataclass(frozen=True)
class QuizSourceCard:
    card_id: uuid.UUID
    front: str
    back: str


@dataclass(frozen=True)
class BuiltQuestion:
    card_id: uuid.UUID
    prompt: str
    options: list[str]
    correct_index: int


def _normalize(text: str) -> str:
    return " ".join(text.split()).casefold()


def build_quiz(cards: Sequence[QuizSourceCard], size: int, rng: random.Random) -> list[BuiltQuestion]:
    usable = [c for c in cards if c.front.strip() and c.back.strip()]
    distinct_answers = {_normalize(c.back) for c in usable}
    if len(usable) < MIN_CARDS or len(distinct_answers) < OPTIONS_PER_QUESTION:
        raise NotEnoughCards(
            f"Для квиза нужно минимум {MIN_CARDS} карточки с разными ответами"
        )

    chosen = rng.sample(usable, k=min(max(size, 1), len(usable)))
    questions: list[BuiltQuestion] = []
    for card in chosen:
        correct = card.back.strip()
        # пул неправильных ответов без дублей, порядок сохраняется
        pool: dict[str, str] = {}
        for other in usable:
            key = _normalize(other.back)
            if key != _normalize(correct) and key not in pool:
                pool[key] = other.back.strip()
        distractors = rng.sample(list(pool.values()), k=OPTIONS_PER_QUESTION - 1)
        options = distractors + [correct]
        rng.shuffle(options)
        questions.append(
            BuiltQuestion(
                card_id=card.card_id,
                prompt=card.front.strip(),
                options=options,
                correct_index=options.index(correct),
            )
        )
    return questions
