"""Интервальное повторение: SM-2 с шагами обучения, как в Anki.

Одной фразой: новая карточка учится шагами «1 минута → 10 минут → 1 день»; дальше каждый
верный ответ умножает интервал на «лёгкость» карточки, а «Не помню» делит интервал пополам
и возвращает карточку через 10 минут.

Состояние карточки (для пары «пользователь — карточка»):
- new        — ещё ни разу не показывали;
- learning   — учим впервые: короткие шаги внутри одной сессии (1 мин, 10 мин);
- review     — выучена: показываем раз в несколько дней, и всё реже;
- relearning — выученную забыли: один короткий шаг (10 мин) и обратно в review.

Оценки (кнопки): «Снова» / «Не помню» = 1, «Трудно» = 3, «Хорошо» / «Помню» = 4, «Легко» = 5.
Шкала 0–5 осталась от классического SM-2: всё, что меньше 3, считается «Снова».

В состоянии review (i — текущий интервал в днях, EF — лёгкость):
- Снова:  EF − 0.20, интервал делится пополам (не меньше дня), карточка уходит на шаг 10 мин;
- Трудно: EF − 0.15, интервал i × 1.2;
- Хорошо: EF без изменений, интервал i × EF (за просрочку — половина просроченных дней сверху);
- Легко:  EF + 0.15, интервал i × EF × 1.3 (за просрочку — все просроченные дни сверху).
Каждая следующая кнопка даёт срок хотя бы на день больше предыдущей; EF не ниже 1.3;
интервал не больше года. К интервалам от 10 дней добавляется небольшой разброс (±5 %),
чтобы карточки, выученные в один день, потом не приходили все в один день.

Все функции здесь «чистые»: не ходят в базу и не смотрят на часы — время передаётся
параметром now. Поэтому их легко проверять тестами (tests/unit/test_sm2.py).
"""
import random
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timedelta
from enum import StrEnum


class CardState(StrEnum):
    NEW = "new"
    LEARNING = "learning"
    REVIEW = "review"
    RELEARNING = "relearning"


# Оценки для кнопок интерфейса
GRADE_AGAIN = 1
GRADE_HARD = 3
GRADE_GOOD = 4
GRADE_EASY = 5
# имена кнопок в ответах API (подсказки на кнопках: «через 10 мин», «через 4 д»)
BUTTONS = {"again": GRADE_AGAIN, "hard": GRADE_HARD, "good": GRADE_GOOD, "easy": GRADE_EASY}

LEARNING_STEPS = (timedelta(minutes=1), timedelta(minutes=10))  # шаги для новой карточки
RELEARNING_STEPS = (timedelta(minutes=10),)                      # шаг после забывания
GRADUATING_INTERVAL_DAYS = 1  # «Хорошо» на последнем шаге — первый интервал 1 день
EASY_INTERVAL_DAYS = 4        # «Легко» во время обучения — сразу 4 дня
MAX_INTERVAL_DAYS = 365

DEFAULT_EASE = 2.5
MIN_EASE = 1.3
EASE_CHANGE = {GRADE_AGAIN: -0.20, GRADE_HARD: -0.15, GRADE_GOOD: 0.0, GRADE_EASY: 0.15}
HARD_MULTIPLIER = 1.2
EASY_BONUS = 1.3
LAPSE_MULTIPLIER = 0.5  # во сколько раз уменьшается интервал, когда карточку забыли

LEECH_LAPSES = 8  # столько раз забыли — карточка помечается как «пиявка»: её стоит переформулировать
FUZZ = 0.05       # разброс интервала ±5 %

# Карточки на шаге обучения сервер отдаёт в очередь заранее, на 20 минут вперёд,
# чтобы клиент показал их в этой же сессии, не запрашивая очередь снова.
LEARN_AHEAD = timedelta(minutes=20)


@dataclass(frozen=True)
class Sm2State:
    state: CardState = CardState.NEW
    step: int = 0                 # номер шага обучения (для learning / relearning)
    ease: float = DEFAULT_EASE    # лёгкость, E-Factor
    interval_days: int = 0        # интервал review в днях
    repetitions: int = 0          # сколько раз подряд вспомнили
    lapses: int = 0               # сколько раз забыли выученную карточку
    is_leech: bool = False
    due_at: datetime | None = None

    def to_dict(self) -> dict:
        """Для снимка в журнале ответов (JSON): по нему работает «Отменить ответ»."""
        data = asdict(self)
        data["state"] = self.state.value
        data["due_at"] = self.due_at.isoformat() if self.due_at else None
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "Sm2State":
        due = data.get("due_at")
        return cls(
            state=CardState(data["state"]),
            step=data.get("step", 0),
            ease=data.get("ease", DEFAULT_EASE),
            interval_days=data.get("interval_days", 0),
            repetitions=data.get("repetitions", 0),
            lapses=data.get("lapses", 0),
            is_leech=data.get("is_leech", False),
            due_at=datetime.fromisoformat(due) if due else None,
        )


def round_half_up(value: float) -> int:
    """Округление «как в школе»: 32.5 → 33. Встроенный round() округляет 32.5 до 32 (к чётному)."""
    return int(value + 0.5)


def grade_of(quality: int) -> int:
    """Оценка 0–5 → одна из четырёх кнопок."""
    if isinstance(quality, bool) or not isinstance(quality, int) or not 0 <= quality <= 5:
        raise ValueError("Оценка должна быть целым числом от 0 до 5")
    return GRADE_AGAIN if quality < 3 else quality


def next_state(state: Sm2State, quality: int, now: datetime, rng: random.Random | None = None) -> Sm2State:
    """Новое состояние карточки после ответа. rng — для разброса интервала (None — без разброса)."""
    grade = grade_of(quality)
    if state.state in (CardState.NEW, CardState.LEARNING):
        return _answer_learning(state, grade, now)
    if state.state == CardState.RELEARNING:
        return _answer_relearning(state, grade, now)
    return _answer_review(state, grade, now, rng)


def previews(state: Sm2State, now: datetime) -> dict[str, timedelta]:
    """Через сколько карточка вернётся после каждой кнопки — для подписей над кнопками.

    Считается тем же next_state, поэтому подписи всегда совпадают с тем, что произойдёт
    (кроме небольшого разброса, его в подсказках нет).
    """
    return {name: next_state(state, grade, now).due_at - now for name, grade in BUTTONS.items()}


# сокращения единиц на языках интерфейса (задание 7/2): минута, час, день, месяц, год
INTERVAL_UNITS = {
    "ru": ("мин", "ч", "д", "мес", "г"),
    "be": ("хв", "гадз", "дн", "мес", "г"),
    "en": ("min", "h", "d", "mo", "y"),
}


def interval_label(delta: timedelta, lang: str = "ru") -> str:
    """Подпись над кнопкой: «<1 мин», «6 мин», «1 д», «1,5 мес», «1,2 г» (или на другом языке)."""
    minute, hour, day, month, year = INTERVAL_UNITS.get(lang, INTERVAL_UNITS["ru"])
    seconds = delta.total_seconds()
    if seconds < 60:
        return f"<1 {minute}"
    if seconds < 3600:
        return f"{round_half_up(seconds / 60)} {minute}"
    if seconds < 86400:
        return f"{round_half_up(seconds / 3600)} {hour}"
    days = round_half_up(seconds / 86400)
    if days < 30:
        return f"{days} {day}"
    if days < 365:
        return f"{_one_decimal(days / 30, lang)} {month}"
    return f"{_one_decimal(days / 365, lang)} {year}"


def _one_decimal(value: float, lang: str = "ru") -> str:
    """1.5 → «1,5» (по-русски и по-белорусски дробь пишется через запятую) или «1.5» по-английски."""
    text = f"{value:.1f}"
    text = text[:-2] if text.endswith(".0") else text
    return text if lang == "en" else text.replace(".", ",")


# ---------- ответы в каждом состоянии ----------
def _answer_learning(state: Sm2State, grade: int, now: datetime) -> Sm2State:
    """Новая карточка или шаги обучения. Лёгкость здесь не меняется."""
    last = len(LEARNING_STEPS) - 1
    step = min(state.step, last) if state.state == CardState.LEARNING else 0
    if grade == GRADE_AGAIN:
        return replace(state, state=CardState.LEARNING, step=0, due_at=now + LEARNING_STEPS[0])
    if grade == GRADE_HARD:
        return replace(state, state=CardState.LEARNING, step=step, due_at=now + _hard_delay(LEARNING_STEPS, step))
    if grade == GRADE_GOOD and step < last:
        return replace(state, state=CardState.LEARNING, step=step + 1, due_at=now + LEARNING_STEPS[step + 1])
    # «Хорошо» на последнем шаге или «Легко» — карточка выучена
    days = EASY_INTERVAL_DAYS if grade == GRADE_EASY else GRADUATING_INTERVAL_DAYS
    return _to_review(state, days, now)


def _answer_relearning(state: Sm2State, grade: int, now: datetime) -> Sm2State:
    """Карточку забыли и повторяют через 10 минут. Лёгкость уже уменьшена при забывании."""
    last = len(RELEARNING_STEPS) - 1
    step = min(state.step, last)
    if grade == GRADE_AGAIN:
        return replace(state, step=0, due_at=now + RELEARNING_STEPS[0])
    if grade == GRADE_HARD:
        return replace(state, step=step, due_at=now + _hard_delay(RELEARNING_STEPS, step))
    if grade == GRADE_GOOD and step < last:
        return replace(state, step=step + 1, due_at=now + RELEARNING_STEPS[step + 1])
    # вспомнили — обратно в review с уменьшенным интервалом («Легко» — на день дольше)
    days = max(1, state.interval_days) + (1 if grade == GRADE_EASY else 0)
    return _to_review(state, days, now)


def _answer_review(state: Sm2State, grade: int, now: datetime, rng: random.Random | None) -> Sm2State:
    """Выученная карточка."""
    ease = _new_ease(state.ease, grade)
    if grade == GRADE_AGAIN:
        lapses = state.lapses + 1
        return replace(
            state,
            state=CardState.RELEARNING,
            step=0,
            ease=ease,
            interval_days=max(1, round_half_up(max(1, state.interval_days) * LAPSE_MULTIPLIER)),
            repetitions=0,
            lapses=lapses,
            is_leech=state.is_leech or lapses >= LEECH_LAPSES,
            due_at=now + RELEARNING_STEPS[0],
        )
    days = review_intervals(state, now)[grade]
    if rng is not None:
        days = _fuzz(days, rng)
    return replace(
        state,
        ease=ease,
        interval_days=days,
        repetitions=state.repetitions + 1,
        due_at=now + timedelta(days=days),
    )


def review_intervals(state: Sm2State, now: datetime) -> dict[int, int]:
    """Сроки в днях для «Трудно», «Хорошо», «Легко» у выученной карточки (без разброса)."""
    interval = max(1, state.interval_days)
    overdue = max(0, (now - state.due_at).days) if state.due_at else 0  # на сколько дней опоздали
    hard = min(MAX_INTERVAL_DAYS, max(interval + 1, round_half_up(interval * HARD_MULTIPLIER)))
    good = min(MAX_INTERVAL_DAYS, max(hard + 1, round_half_up((interval + overdue / 2) * state.ease)))
    easy = min(MAX_INTERVAL_DAYS, max(good + 1, round_half_up((interval + overdue) * state.ease * EASY_BONUS)))
    return {GRADE_HARD: hard, GRADE_GOOD: good, GRADE_EASY: easy}


# ---------- вспомогательные ----------
def _to_review(state: Sm2State, days: int, now: datetime) -> Sm2State:
    return replace(
        state,
        state=CardState.REVIEW,
        step=0,
        interval_days=days,
        repetitions=state.repetitions + 1,
        due_at=now + timedelta(days=days),
    )


def _hard_delay(steps: tuple[timedelta, ...], step: int) -> timedelta:
    """«Трудно» на шаге обучения: середина между этим и следующим шагом (5,5 мин между 1 и 10),
    а на последнем шаге — полтора шага (15 мин вместо 10)."""
    if step + 1 < len(steps):
        return (steps[step] + steps[step + 1]) / 2
    return steps[step] * 1.5


def _new_ease(ease: float, grade: int) -> float:
    return round(max(MIN_EASE, ease + EASE_CHANGE[grade]), 2)


def _fuzz(days: int, rng: random.Random) -> int:
    """Разброс ±5 %: для 20 дней — от 19 до 21, для коротких интервалов (меньше 10 дней) — без разброса."""
    spread = round_half_up(days * FUZZ)
    if spread == 0:
        return days
    return min(MAX_INTERVAL_DAYS, max(1, days + rng.randint(-spread, spread)))
