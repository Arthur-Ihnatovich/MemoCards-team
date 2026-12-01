"""Интерфейс «ведущего» соревнования.

Сервис комнат (room_service.py) решает, можно ли начать игру, и готовит вопросы. Сам ход игры
по времени (отсчёт, раунды по N секунд, приём ответов) ведёт реализация этого интерфейса —
app/realtime/contest.py: ей нужны таймеры и WebSocket, о которых сервис не знает.
Так же устроены Notifier и Mailer.
"""
import uuid
from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class ContestQuestion:
    prompt: str
    options: list[str]
    correct_index: int


@dataclass(frozen=True)
class ContestPlan:
    """Всё, что нужно ведущему, чтобы провести игру."""

    room_id: uuid.UUID
    questions: list[ContestQuestion]
    seconds_per_question: int
    player_ids: list[uuid.UUID]
    names: dict[uuid.UUID, str] = field(default_factory=dict)


class ContestEngine(Protocol):
    def start(self, plan: ContestPlan) -> None: ...


class NullContestEngine:
    """Ничего не проводит: для скриптов и тестов, где игра не нужна (тест сам проверяет plans)."""

    def __init__(self) -> None:
        self.plans: list[ContestPlan] = []

    def start(self, plan: ContestPlan) -> None:
        self.plans.append(plan)
