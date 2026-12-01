"""Правила соревнования (use case 2.7): сколько очков за ответ и кто какое место занял.

Чистые функции без базы и без времени «сейчас»: их легко проверить тестом.
Само соревнование (раунды, таймер) ведёт app/realtime/contest.py, а результаты сохраняет
app/services/room_service.py.
"""
from dataclasses import dataclass

MIN_PLAYERS = 2
MAX_PLAYERS = 5
BASE_POINTS = 500   # за верный ответ
SPEED_POINTS = 500  # добавка за скорость: ответил сразу — все 500, в последний миг — почти 0


def points(correct: bool, elapsed: float, limit: float) -> int:
    """Очки за ответ. Неверный ответ или ответ после конца раунда — 0.

    Верный: 500 + доля оставшегося времени × 500. Ответил за 3 с из 15 → 500 + 400 = 900.
    """
    if not correct or elapsed < 0 or elapsed > limit:
        return 0
    return BASE_POINTS + round(SPEED_POINTS * (1 - elapsed / limit))


@dataclass(frozen=True)
class Standing:
    user_id: str
    score: int
    correct: int
    place: int


def standings(scores: dict[str, tuple[int, int]]) -> list[Standing]:
    """Таблица мест: больше очков — выше; при равных очках выше тот, у кого больше верных ответов.

    Одинаковые очки и верные ответы — одно место на двоих («1, 1, 3»), как в спорте.
    scores: {user_id: (очки, верных ответов)}.
    """
    ordered = sorted(scores.items(), key=lambda item: (-item[1][0], -item[1][1], item[0]))
    result: list[Standing] = []
    for position, (user_id, (score, correct)) in enumerate(ordered, start=1):
        if result and (result[-1].score, result[-1].correct) == (score, correct):
            place = result[-1].place
        else:
            place = position
        result.append(Standing(user_id=user_id, score=score, correct=correct, place=place))
    return result
