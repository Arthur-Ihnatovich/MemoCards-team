"""Алгоритм повторения (app/core/sm2.py): таблица «состояние × кнопка → что получится»."""
import random
from datetime import datetime, timedelta, timezone

import pytest

from app.core.sm2 import (
    CardState,
    Sm2State,
    interval_label,
    next_state,
    previews,
    round_half_up,
)

NOW = datetime(2026, 11, 17, 12, 0, tzinfo=timezone.utc)
AGAIN, HARD, GOOD, EASY = 1, 3, 4, 5

NEW = Sm2State()
LEARNING_STEP_1 = Sm2State(state=CardState.LEARNING, step=1, due_at=NOW)
# выученная карточка: интервал 8 дней, лёгкость 2.5, срок — ровно сейчас
REVIEW_8 = Sm2State(state=CardState.REVIEW, interval_days=8, ease=2.5, repetitions=3, due_at=NOW)
RELEARNING = Sm2State(state=CardState.RELEARNING, step=0, interval_days=4, ease=2.3, lapses=1, due_at=NOW)


@pytest.mark.parametrize(
    "start, quality, state, step, wait",
    [
        # новая карточка: шаги 1 мин → 10 мин → 1 день
        (NEW, AGAIN, CardState.LEARNING, 0, timedelta(minutes=1)),
        (NEW, HARD, CardState.LEARNING, 0, timedelta(minutes=5.5)),  # середина между 1 и 10 минутами
        (NEW, GOOD, CardState.LEARNING, 1, timedelta(minutes=10)),
        (NEW, EASY, CardState.REVIEW, 0, timedelta(days=4)),        # «Легко» — сразу выучена
        # последний шаг обучения
        (LEARNING_STEP_1, AGAIN, CardState.LEARNING, 0, timedelta(minutes=1)),
        (LEARNING_STEP_1, HARD, CardState.LEARNING, 1, timedelta(minutes=15)),  # полтора шага
        (LEARNING_STEP_1, GOOD, CardState.REVIEW, 0, timedelta(days=1)),
        (LEARNING_STEP_1, EASY, CardState.REVIEW, 0, timedelta(days=4)),
        # забытая карточка: шаг 10 минут, потом обратно с уменьшенным интервалом
        (RELEARNING, AGAIN, CardState.RELEARNING, 0, timedelta(minutes=10)),
        (RELEARNING, HARD, CardState.RELEARNING, 0, timedelta(minutes=15)),
        (RELEARNING, GOOD, CardState.REVIEW, 0, timedelta(days=4)),
        (RELEARNING, EASY, CardState.REVIEW, 0, timedelta(days=5)),
    ],
)
def test_learning_steps(start, quality, state, step, wait):
    result = next_state(start, quality, NOW)
    assert (result.state, result.step) == (state, step)
    assert result.due_at - NOW == wait


@pytest.mark.parametrize("start", [NEW, LEARNING_STEP_1, RELEARNING])
@pytest.mark.parametrize("quality", [AGAIN, HARD, GOOD, EASY])
def test_learning_steps_do_not_change_ease(start, quality):
    assert next_state(start, quality, NOW).ease == start.ease


@pytest.mark.parametrize(
    "quality, interval, ease",
    [
        (HARD, 10, 2.35),  # max(8 + 1, 8 × 1.2 = 9.6 → 10)
        (GOOD, 20, 2.5),   # 8 × 2.5
        (EASY, 26, 2.65),  # 8 × 2.5 × 1.3
    ],
)
def test_review_buttons_give_growing_intervals(quality, interval, ease):
    result = next_state(REVIEW_8, quality, NOW)
    assert result.state == CardState.REVIEW
    assert result.interval_days == interval
    assert result.ease == pytest.approx(ease)
    assert result.due_at == NOW + timedelta(days=interval)
    assert result.repetitions == 4


def test_forgotten_card_halves_interval_and_relearns():
    result = next_state(REVIEW_8, AGAIN, NOW)
    assert result.state == CardState.RELEARNING
    assert result.interval_days == 4
    assert result.ease == pytest.approx(2.3)
    assert (result.lapses, result.repetitions) == (1, 0)
    assert result.due_at == NOW + timedelta(minutes=10)


@pytest.mark.parametrize("quality", [0, 1, 2])
def test_any_quality_below_3_is_again(quality):
    assert next_state(REVIEW_8, quality, NOW).state == CardState.RELEARNING


def test_overdue_days_count_for_good_and_easy_but_not_hard():
    late = Sm2State(state=CardState.REVIEW, interval_days=8, ease=2.5, due_at=NOW - timedelta(days=4))
    assert next_state(late, HARD, NOW).interval_days == 10   # без учёта опоздания
    assert next_state(late, GOOD, NOW).interval_days == 25   # (8 + 4/2) × 2.5
    assert next_state(late, EASY, NOW).interval_days == 39   # (8 + 4) × 2.5 × 1.3


def test_each_button_gives_at_least_one_more_day():
    tiny = Sm2State(state=CardState.REVIEW, interval_days=1, ease=1.3, due_at=NOW)
    days = [next_state(tiny, q, NOW).interval_days for q in (HARD, GOOD, EASY)]
    assert days == [2, 3, 4]


def test_interval_is_capped_at_one_year():
    long = Sm2State(state=CardState.REVIEW, interval_days=300, ease=2.5, due_at=NOW)
    assert next_state(long, HARD, NOW).interval_days == 360
    assert next_state(long, GOOD, NOW).interval_days == 365
    assert next_state(long, EASY, NOW).interval_days == 365


def test_ease_never_drops_below_minimum():
    state = Sm2State(state=CardState.REVIEW, interval_days=5, ease=1.35, due_at=NOW)
    assert next_state(state, HARD, NOW).ease == pytest.approx(1.3)
    assert next_state(state, AGAIN, NOW).ease == pytest.approx(1.3)


@pytest.mark.parametrize("lapses, leech", [(3, False), (7, True)])
def test_leech_after_eight_lapses(lapses, leech):
    state = Sm2State(state=CardState.REVIEW, interval_days=5, lapses=lapses, due_at=NOW)
    result = next_state(state, AGAIN, NOW)
    assert result.lapses == lapses + 1
    assert result.is_leech is leech


def test_fuzz_stays_within_five_percent():
    # 8 × 2.5 = 20 дней, разброс ±5 % = ±1 день
    seen = {next_state(REVIEW_8, GOOD, NOW, random.Random(seed)).interval_days for seed in range(50)}
    assert seen <= {19, 20, 21} and len(seen) > 1


def test_no_fuzz_for_short_intervals():
    short = Sm2State(state=CardState.REVIEW, interval_days=1, ease=2.5, due_at=NOW)
    seen = {next_state(short, GOOD, NOW, random.Random(seed)).interval_days for seed in range(20)}
    assert seen == {3}


def test_previews_match_buttons():
    assert {k: interval_label(v) for k, v in previews(NEW, NOW).items()} == {
        "again": "1 мин",
        "hard": "6 мин",
        "good": "10 мин",
        "easy": "4 д",
    }
    assert {k: interval_label(v) for k, v in previews(REVIEW_8, NOW).items()} == {
        "again": "10 мин",
        "hard": "10 д",
        "good": "20 д",
        "easy": "26 д",
    }


@pytest.mark.parametrize(
    "delta, label",
    [
        (timedelta(seconds=30), "<1 мин"),
        (timedelta(minutes=5.5), "6 мин"),
        (timedelta(minutes=90), "2 ч"),
        (timedelta(days=1), "1 д"),
        (timedelta(days=45), "1,5 мес"),
        (timedelta(days=60), "2 мес"),
        (timedelta(days=365), "1 г"),
    ],
)
def test_interval_label(delta, label):
    assert interval_label(delta) == label


def test_round_half_up():
    assert [round_half_up(x) for x in (2.4, 2.5, 32.5, 33.5)] == [2, 3, 33, 34]


def test_state_survives_json_snapshot():
    state = Sm2State(state=CardState.RELEARNING, step=0, ease=2.3, interval_days=4, lapses=2, is_leech=False, due_at=NOW)
    assert Sm2State.from_dict(state.to_dict()) == state


@pytest.mark.parametrize("quality", [-1, 6, 2.5, None, True])
def test_invalid_quality(quality):
    with pytest.raises(ValueError):
        next_state(NEW, quality, NOW)
