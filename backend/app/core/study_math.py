"""Небольшие чистые функции для учёбы: время пользователя и серия дней (легко тестировать)."""
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

# часовой пояс по умолчанию — для пользователей, у которых он не задан или неизвестен
DEFAULT_TIMEZONE = "Europe/Minsk"


def safe_timezone(name: str | None) -> str:
    """Имя часового пояса, если оно известно; иначе — пояс по умолчанию."""
    if not name:
        return DEFAULT_TIMEZONE
    try:
        ZoneInfo(name)
        return name
    except (ZoneInfoNotFoundError, ValueError):
        return DEFAULT_TIMEZONE


def local_today(now: datetime, tz: str) -> date:
    """Какое сегодня число у пользователя (now — в UTC)."""
    return now.astimezone(ZoneInfo(tz)).date()


def local_midnight(day: date, tz: str) -> datetime:
    """Начало дня day по времени пользователя, переведённое в UTC."""
    return datetime.combine(day, time.min, tzinfo=ZoneInfo(tz)).astimezone(timezone.utc)


def end_of_local_day(now: datetime, tz: str) -> datetime:
    """Конец сегодняшнего дня пользователя (полночь завтра) в UTC.

    «К повторению сегодня» — это карточки со сроком раньше этого момента: так числа
    одинаковые на главной, в списке колод, в обзоре колоды и в самой очереди.
    """
    return local_midnight(local_today(now, tz) + timedelta(days=1), tz)


def compute_streak(active_days: set[date], today: date) -> int:
    """Сколько дней подряд пользователь занимался.

    Серия не прерывается, если сегодня ещё не занимались, но вчера занимались:
    день ещё не закончился.
    """
    day = today if today in active_days else today - timedelta(days=1)
    streak = 0
    while day in active_days:
        streak += 1
        day -= timedelta(days=1)
    return streak
