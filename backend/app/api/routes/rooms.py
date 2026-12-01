"""Соревнования внутри учебной группы (use case 2.7). Ход игры идёт по WebSocket — см. app/realtime/contest.py."""
import uuid

from fastapi import APIRouter, status

from app.api.deps import RoomServiceDep, VerifiedUser
from app.api.routes import errors
from app.schemas.room import LeaderboardRow, RoomCreate, RoomOut

router = APIRouter(tags=["Соревнования"])


@router.get("/api/groups/{group_id}/rooms", response_model=list[RoomOut], summary="Комнаты группы", responses=errors(401, 403, 404))
def group_rooms(group_id: uuid.UUID, user: VerifiedUser, rooms: RoomServiceDep) -> list[RoomOut]:
    """Открытые комнаты (можно зайти) и последние завершённые (с итогами)."""
    return rooms.list_for_group(user, group_id)


@router.post(
    "/api/groups/{group_id}/rooms",
    response_model=RoomOut,
    status_code=status.HTTP_201_CREATED,
    summary="Открыть соревнование",
    responses=errors(401, 403, 404, 409, 422),
)
def create_room(group_id: uuid.UUID, data: RoomCreate, user: VerifiedUser, rooms: RoomServiceDep) -> RoomOut:
    """Организатор сразу становится игроком, в чат группы приходит приглашение.
    409 `not_enough_cards` — в колоде меньше 4 карточек с разными ответами."""
    return rooms.create(user, group_id, data)


@router.get(
    "/api/groups/{group_id}/leaderboard",
    response_model=list[LeaderboardRow],
    summary="Рейтинг группы",
    responses=errors(401, 403, 404),
)
def leaderboard(group_id: uuid.UUID, user: VerifiedUser, rooms: RoomServiceDep) -> list[LeaderboardRow]:
    """Сумма очков участников во всех завершённых соревнованиях группы и число побед."""
    return rooms.leaderboard(user, group_id)


@router.get("/api/rooms/{room_id}", response_model=RoomOut, summary="Комната", responses=errors(401, 403, 404))
def room(room_id: uuid.UUID, user: VerifiedUser, rooms: RoomServiceDep) -> RoomOut:
    return rooms.detail(user, room_id)


@router.post("/api/rooms/{room_id}/join", response_model=RoomOut, summary="Войти в комнату", responses=errors(401, 403, 404, 409))
def join(room_id: uuid.UUID, user: VerifiedUser, rooms: RoomServiceDep) -> RoomOut:
    """409 `room_full` — уже 5 игроков, `room_closed` — игра уже началась."""
    return rooms.join(user, room_id)


@router.post(
    "/api/rooms/{room_id}/leave", status_code=status.HTTP_204_NO_CONTENT, summary="Выйти из комнаты", responses=errors(401, 403, 404, 409)
)
def leave(room_id: uuid.UUID, user: VerifiedUser, rooms: RoomServiceDep) -> None:
    """До старта. Если выходит организатор, комната закрывается для всех."""
    rooms.leave(user, room_id)


@router.post("/api/rooms/{room_id}/start", response_model=RoomOut, summary="Начать соревнование", responses=errors(401, 403, 404, 409))
def start(room_id: uuid.UUID, user: VerifiedUser, rooms: RoomServiceDep) -> RoomOut:
    """Только организатор, нужно хотя бы 2 игрока. Дальше вопросы приходят по WebSocket
    (room_countdown, room_question, room_answered, room_round_result, room_finished),
    ответ отправляется событием `room_answer` с полями `round` и `option`."""
    return rooms.start(user, room_id)
