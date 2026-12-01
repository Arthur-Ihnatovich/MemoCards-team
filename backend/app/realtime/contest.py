"""Ведущий соревнования (use case 2.7): проводит игру по времени.

Игра целиком живёт в памяти сервера, в цикле событий asyncio:
1. отсчёт (room_countdown) — несколько секунд, чтобы все успели приготовиться;
2. раунд: всем игрокам одновременно уходит вопрос (room_question). Время считает СЕРВЕР
   (time.monotonic), а не браузер: так нельзя «подкрутить» таймер у себя;
3. ответ игрока (room_answer по WebSocket) запоминается вместе с временем ответа;
   остальным приходит только «ответили 2 из 4» (room_answered), чтобы нельзя было подсмотреть;
4. раунд заканчивается, когда ответили все или вышло время; очки — app/core/contest.py;
   всем приходит правильный ответ и счёт (room_round_result);
5. после последнего раунда итоги сохраняет RoomService.finish (в базе) и рассылает room_finished.

Если связь у игрока оборвалась, после переподключения клиент отправляет room_sync
и получает room_state — где сейчас игра и какой вопрос на экране.
"""
import asyncio
import logging
import time
import uuid
from dataclasses import dataclass, field

from starlette.concurrency import run_in_threadpool

from app.core.config import get_settings
from app.core.contest import points
from app.realtime.manager import ConnectionManager, make_event
from app.services.contest import ContestPlan
from app.services.notifier import room_channel

logger = logging.getLogger(__name__)


@dataclass
class Game:
    plan: ContestPlan
    phase: str = "countdown"  # countdown | question | result | finished
    round: int = -1
    round_started: float = 0.0
    countdown_until: float = 0.0  # когда кончится отсчёт перед первым вопросом (time.monotonic)
    answers: dict[uuid.UUID, tuple[int, float]] = field(default_factory=dict)  # игрок → (вариант, секунды)
    scores: dict[uuid.UUID, int] = field(default_factory=dict)
    correct: dict[uuid.UUID, int] = field(default_factory=dict)
    last_result: dict | None = None
    everyone_answered: asyncio.Event = field(default_factory=asyncio.Event)
    task: asyncio.Task | None = None

    @property
    def channel(self) -> str:
        return room_channel(self.plan.room_id)

    def score_table(self) -> dict[str, int]:
        return {str(uid): self.scores.get(uid, 0) for uid in self.plan.player_ids}


def _room_service(db):
    # импорт внутри функции: модуль hub создаёт ведущего раньше, чем нужны фабрика сервисов и база
    from app.realtime.hub import notifier
    from app.services import factory
    from app.services.contest import NullContestEngine

    return factory.room_service(db, notifier, NullContestEngine())


def _finish_in_db(room_id: uuid.UUID, scores: dict[uuid.UUID, tuple[int, int]]) -> None:
    """Сохранить итоги через RoomService (в отдельном потоке: работа с базой синхронная).
    Событие room_finished игрокам рассылает сам сервис."""
    from app.db.session import SessionLocal

    with SessionLocal() as db:
        _room_service(db).finish(room_id, scores)


def _abort_in_db(room_id: uuid.UUID) -> None:
    from app.db.session import SessionLocal

    with SessionLocal() as db:
        _room_service(db).abort(room_id)


class RealtimeContestEngine:
    """Реализация ContestEngine (app/services/contest.py) поверх WebSocket."""

    def __init__(self, manager: ConnectionManager, finish=_finish_in_db, abort=_abort_in_db) -> None:
        self.manager = manager
        self.finish = finish
        self.abort = abort
        self.games: dict[uuid.UUID, Game] = {}

    # ---------- вызывает RoomService (из пула потоков) ----------
    def start(self, plan: ContestPlan) -> None:
        self.manager.schedule(self._run(plan))

    # ---------- игра ----------
    async def _publish(self, game: Game, event_type: str, payload: dict) -> None:
        await self.manager.publish(game.channel, make_event(event_type, game.channel, payload))

    async def _run(self, plan: ContestPlan) -> None:
        settings = get_settings()
        game = Game(plan=plan, scores=dict.fromkeys(plan.player_ids, 0), correct=dict.fromkeys(plan.player_ids, 0))
        # цикл событий хранит задачи по «слабой» ссылке; держим свою, чтобы игру не убрал сборщик мусора
        game.task = asyncio.current_task()
        self.games[plan.room_id] = game
        try:
            game.countdown_until = time.monotonic() + settings.contest_countdown_seconds
            await self._publish(game, "room_countdown", {"seconds": settings.contest_countdown_seconds})
            await asyncio.sleep(settings.contest_countdown_seconds)
            for index in range(len(plan.questions)):
                await self._round(game, index)
                await asyncio.sleep(settings.contest_pause_seconds)  # время посмотреть правильный ответ и счёт
            game.phase = "finished"
            totals = {uid: (game.scores[uid], game.correct[uid]) for uid in plan.player_ids}
            await run_in_threadpool(self.finish, plan.room_id, totals)
        except Exception:  # noqa: BLE001 — ошибка одной игры не должна ронять сервер
            logger.exception("Соревнование в комнате id=%s прервалось", plan.room_id)
            # комнату закрываем, иначе в группе она так и «шла» бы до перезапуска сервера
            try:
                await run_in_threadpool(self.abort, plan.room_id)
            except Exception:  # noqa: BLE001
                logger.exception("Не удалось закрыть комнату id=%s", plan.room_id)
        finally:
            self.games.pop(plan.room_id, None)

    async def _round(self, game: Game, index: int) -> None:
        question = game.plan.questions[index]
        limit = game.plan.seconds_per_question
        game.phase = "question"
        game.round = index
        game.answers = {}
        game.everyone_answered = asyncio.Event()
        game.round_started = time.monotonic()
        await self._publish(game, "room_question", self._question_payload(game))
        try:
            await asyncio.wait_for(game.everyone_answered.wait(), timeout=limit)
        except TimeoutError:
            pass  # время вышло: кто не ответил, получает 0

        gained: dict[str, int] = {}
        chosen: dict[str, int | None] = {}
        for uid in game.plan.player_ids:
            option, elapsed = game.answers.get(uid, (None, limit + 1))
            right = option == question.correct_index
            earned = points(right, elapsed, limit)
            game.scores[uid] += earned
            game.correct[uid] += int(right)
            gained[str(uid)] = earned
            chosen[str(uid)] = option
        game.phase = "result"
        game.last_result = {
            "round": index,
            "correct_index": question.correct_index,
            "chosen": chosen,
            "gained": gained,
            "scores": game.score_table(),
        }
        await self._publish(game, "room_round_result", game.last_result)

    def _question_payload(self, game: Game) -> dict:
        question = game.plan.questions[game.round]
        left = game.plan.seconds_per_question - (time.monotonic() - game.round_started)
        return {
            "round": game.round,
            "total": len(game.plan.questions),
            "prompt": question.prompt,
            "options": question.options,
            "seconds": game.plan.seconds_per_question,
            "seconds_left": max(0.0, round(left, 1)),
        }

    # ---------- вызывает WebSocket-обработчик ----------
    async def answer(self, room_id: uuid.UUID, user_id: uuid.UUID, round_index: object, option: object) -> None:
        game = self.games.get(room_id)
        if game is None or game.phase != "question" or round_index != game.round:
            return  # опоздал или прислал ответ на старый вопрос — просто не засчитываем
        if user_id not in game.plan.player_ids or user_id in game.answers:
            return  # отвечать могут только игроки и только один раз
        if not isinstance(option, int) or not 0 <= option < len(game.plan.questions[game.round].options):
            return
        game.answers[user_id] = (option, time.monotonic() - game.round_started)
        await self._publish(
            game,
            "room_answered",
            {"round": game.round, "answered": len(game.answers), "players": len(game.plan.player_ids)},
        )
        if len(game.answers) == len(game.plan.player_ids):
            game.everyone_answered.set()

    def snapshot(self, room_id: uuid.UUID, user_id: uuid.UUID) -> dict:
        """Где сейчас игра — для того, кто переподключился или открыл страницу посреди игры."""
        game = self.games.get(room_id)
        if game is None:
            return {"phase": "idle"}
        state: dict = {"phase": game.phase, "round": game.round, "scores": game.score_table()}
        if game.phase == "countdown":
            state["seconds_left"] = max(0.0, round(game.countdown_until - time.monotonic(), 1))
        if game.phase in ("question", "result"):
            # и во время вопроса, и после него: экрану нужны варианты, чтобы показать правильный
            state["question"] = self._question_payload(game)
            state["answered"] = len(game.answers)
            mine = game.answers.get(user_id)
            state["my_option"] = mine[0] if mine else None
        if game.phase == "result":
            state["result"] = game.last_result
        return state
