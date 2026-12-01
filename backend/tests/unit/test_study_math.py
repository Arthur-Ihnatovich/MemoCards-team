from datetime import date, datetime, timedelta, timezone

import pytest

from app.core.study_math import DEFAULT_TIMEZONE, compute_streak, end_of_local_day, local_midnight, local_today, safe_timezone
from app.schemas.study import ActivityDay
from app.services.study_service import longest_streak

TODAY = date(2026, 11, 9)


def days_ago(*offsets):
    return {TODAY - timedelta(days=n) for n in offsets}


@pytest.mark.parametrize(
    "active, expected",
    [
        (set(), 0),
        (days_ago(0), 1),
        (days_ago(0, 1, 2), 3),
        (days_ago(1, 2), 2),        # сегодня ещё не занимались — серия не прервана
        (days_ago(2, 3), 0),        # пропущен вчерашний день
        (days_ago(0, 1, 3, 4), 2),  # разрыв в серии
    ],
)
def test_compute_streak(active, expected):
    assert compute_streak(active, TODAY) == expected


def test_longest_streak():
    counts = [1, 1, 0, 3, 2, 5, 0, 1]
    series = [ActivityDay(date=TODAY - timedelta(days=len(counts) - i), count=c) for i, c in enumerate(counts)]
    assert longest_streak(series) == 3


@pytest.mark.parametrize(
    "name, expected",
    [("Europe/Moscow", "Europe/Moscow"), (None, DEFAULT_TIMEZONE), ("", DEFAULT_TIMEZONE), ("Mars/Olympus", DEFAULT_TIMEZONE)],
)
def test_safe_timezone(name, expected):
    assert safe_timezone(name) == expected


def test_local_day_boundaries_in_minsk():
    # в Минске UTC+3: 21:30 по UTC — это уже 00:30 следующего дня
    late_evening_utc = datetime(2026, 11, 17, 21, 30, tzinfo=timezone.utc)
    assert local_today(late_evening_utc, "Europe/Minsk") == date(2026, 11, 18)
    assert local_midnight(date(2026, 11, 17), "Europe/Minsk") == datetime(2026, 11, 16, 21, 0, tzinfo=timezone.utc)
    # конец «сегодня» (18 ноября по Минску) — полночь 19-го, то есть 21:00 UTC 18-го
    assert end_of_local_day(late_evening_utc, "Europe/Minsk") == datetime(2026, 11, 18, 21, 0, tzinfo=timezone.utc)
