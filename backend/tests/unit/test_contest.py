"""Соревнование: правила очков и мест (app/core/contest.py) и ведущий игры (app/realtime/contest.py)."""
import asyncio
import uuid

from app.core.contest import points, standings
from app.realtime.contest import RealtimeContestEngine
from app.services.contest import ContestPlan, ContestQuestion


# ---------- очки и места ----------
def test_points_reward_correct_and_fast_answers():
    assert points(True, 0, 15) == 1000      # сразу — максимум
    assert points(True, 3, 15) == 900       # 500 + 500 × 12/15
    assert points(True, 15, 15) == 500      # в последний миг — только за верность
    assert points(False, 1, 15) == 0        # неверно
    assert points(True, 16, 15) == 0        # после конца раунда


def test_standings_share_places_on_full_tie():
    table = standings({"a": (1800, 2), "b": (1800, 2), "c": (900, 1), "d": (1800, 3)})
    assert [(row.user_id, row.place) for row in table] == [("d", 1), ("a", 2), ("b", 2), ("c", 4)]


def test_standings_of_nobody_is_empty():
    assert standings({}) == []


# ---------- ведущий игры ----------
class FakeManager:
    """Вместо WebSocket: события складываются в очередь, тест читает их по порядку."""

    def __init__(self) -> None:
        self.events: asyncio.Queue = asyncio.Queue()

    async def publish(self, channel, event, exclude_user=None, exclude_conn=None):
        await self.events.put(event)

    def schedule(self, coro):
        asyncio.get_running_loop().create_task(coro)


async def next_event(manager: FakeManager, event_type: str) -> dict:
    while True:
        event = await asyncio.wait_for(manager.events.get(), timeout=3)
        if event["type"] == event_type:
            return event["payload"]


def make_plan(players: list[uuid.UUID], rounds: int = 2) -> ContestPlan:
    questions = [ContestQuestion(f"Вопрос {i}", ["a", "b", "c", "d"], correct_index=i % 4) for i in range(rounds)]
    return ContestPlan(room_id=uuid.uuid4(), questions=questions, seconds_per_question=5, player_ids=players)


def test_engine_runs_rounds_and_reports_totals():
    anna, kirill, stranger = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    finished: list = []

    async def scenario():
        manager = FakeManager()
        engine = RealtimeContestEngine(manager, finish=lambda room_id, totals: finished.append((room_id, totals)))
        plan = make_plan([anna, kirill])
        engine.start(plan)

        await next_event(manager, "room_countdown")
        countdown = engine.snapshot(plan.room_id, anna)
        assert countdown["phase"] == "countdown" and countdown["seconds_left"] >= 0
        first = await next_event(manager, "room_question")
        assert first["round"] == 0 and first["options"] == ["a", "b", "c", "d"] and "correct_index" not in first
        await engine.answer(plan.room_id, stranger, 0, 0)  # не игрок — не засчитывается
        await engine.answer(plan.room_id, anna, 0, 0)  # верно
        await engine.answer(plan.room_id, anna, 0, 1)  # второй ответ не принимается
        assert engine.snapshot(plan.room_id, anna)["my_option"] == 0
        await engine.answer(plan.room_id, kirill, 0, 3)  # неверно; ответили все — раунд закончился сразу
        result = await next_event(manager, "room_round_result")
        assert result["correct_index"] == 0 and result["chosen"] == {str(anna): 0, str(kirill): 3}
        assert result["gained"][str(anna)] > 500 and result["gained"][str(kirill)] == 0

        await next_event(manager, "room_question")
        await engine.answer(plan.room_id, kirill, 0, 1)  # ответ на прошлый вопрос — мимо
        await engine.answer(plan.room_id, kirill, 1, 1)
        await engine.answer(plan.room_id, anna, 1, 2)
        await next_event(manager, "room_round_result")
        for _ in range(50):  # итоги сохраняются в отдельном потоке
            if finished:
                break
            await asyncio.sleep(0.02)
        assert engine.snapshot(plan.room_id, anna) == {"phase": "idle"}  # игра закончилась и убрана из памяти
        return plan

    plan = asyncio.run(scenario())
    room_id, totals = finished[0]
    assert room_id == plan.room_id
    assert totals[anna][1] == 1 and totals[kirill][1] == 1  # по одному верному ответу
    assert totals[anna][0] > 500 and totals[kirill][0] > 500


def test_engine_closes_room_when_saving_fails():
    aborted: list = []

    def broken_finish(room_id, totals):
        raise RuntimeError("база недоступна")

    async def scenario():
        manager = FakeManager()
        engine = RealtimeContestEngine(manager, finish=broken_finish, abort=aborted.append)
        player = uuid.uuid4()
        plan = make_plan([player], rounds=1)
        engine.start(plan)
        await next_event(manager, "room_question")
        await engine.answer(plan.room_id, player, 0, 0)
        for _ in range(50):
            if aborted:
                break
            await asyncio.sleep(0.02)
        return plan

    plan = asyncio.run(scenario())
    assert aborted == [plan.room_id]
