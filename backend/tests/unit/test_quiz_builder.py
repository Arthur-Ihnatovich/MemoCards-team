import random
import uuid

import pytest

from app.core.quiz_builder import NotEnoughCards, QuizSourceCard, build_quiz


def cards(*answers):
    return [QuizSourceCard(uuid.uuid4(), f"Вопрос {i}", answer) for i, answer in enumerate(answers)]


def test_each_question_has_four_distinct_options_with_one_correct():
    deck = cards("1", "2", "3", "4", "5", "6")
    questions = build_quiz(deck, size=6, rng=random.Random(42))

    assert len(questions) == 6
    by_id = {c.card_id: c for c in deck}
    for q in questions:
        assert len(q.options) == 4
        assert len(set(q.options)) == 4
        assert q.options[q.correct_index] == by_id[q.card_id].back


def test_size_is_limited_by_deck():
    assert len(build_quiz(cards("a", "b", "c", "d"), size=30, rng=random.Random(1))) == 4


@pytest.mark.parametrize(
    "answers",
    [
        ("a", "b", "c"),            # мало карточек
        ("a", "A", " a ", "b", "c"),  # 5 карточек, но различных ответов только 3
    ],
)
def test_not_enough_cards(answers):
    with pytest.raises(NotEnoughCards):
        build_quiz(cards(*answers), size=10, rng=random.Random(1))


def test_duplicate_answers_are_not_repeated_in_options():
    deck = cards("x", "X", "y", "z", "w")
    for q in build_quiz(deck, size=5, rng=random.Random(7)):
        normalized = [o.casefold() for o in q.options]
        assert len(set(normalized)) == 4


def test_same_seed_same_quiz():
    deck = cards("1", "2", "3", "4", "5")
    first = build_quiz(deck, 5, random.Random(3))
    second = build_quiz(deck, 5, random.Random(3))
    assert first == second
