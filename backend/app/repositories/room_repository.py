import logging
import uuid

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models import Room, RoomPlayer, RoomStatus, User

logger = logging.getLogger(__name__)

ACTIVE = (RoomStatus.WAITING, RoomStatus.RUNNING)


class RoomRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, room: Room) -> Room:
        self.session.add(room)
        self.session.flush()
        logger.debug("INSERT room id=%s group=%s", room.id, room.group_id)
        return room

    def get(self, room_id: uuid.UUID) -> Room | None:
        return self.session.get(Room, room_id)

    def get_player(self, room_id: uuid.UUID, user_id: uuid.UUID) -> RoomPlayer | None:
        return self.session.get(RoomPlayer, (room_id, user_id))

    def remove_player(self, player: RoomPlayer) -> None:
        self.session.delete(player)
        self.session.flush()

    def list_for_group(self, group_id: uuid.UUID, finished_limit: int = 10) -> list[Room]:
        """Открытые комнаты группы (все) и последние завершённые."""
        active = self.session.scalars(
            select(Room).where(Room.group_id == group_id, Room.status.in_(ACTIVE)).order_by(Room.created_at.desc())
        ).unique().all()
        finished = self.session.scalars(
            select(Room)
            .where(Room.group_id == group_id, Room.status == RoomStatus.FINISHED)
            .order_by(Room.finished_at.desc())
            .limit(finished_limit)
        ).unique().all()
        return [*active, *finished]

    def active_room_ids_for_user(self, user_id: uuid.UUID) -> list[uuid.UUID]:
        """Комнаты, где человек сейчас играет или ждёт старта: при переподключении WebSocket
        его снова подписывают на их каналы (так можно вернуться в игру после обрыва связи)."""
        stmt = (
            select(Room.id)
            .join(RoomPlayer, RoomPlayer.room_id == Room.id)
            .where(RoomPlayer.user_id == user_id, Room.status.in_(ACTIVE))
        )
        return list(self.session.scalars(stmt).all())

    def unfinished(self) -> list[Room]:
        return list(self.session.scalars(select(Room).where(Room.status.in_(ACTIVE))).unique().all())

    def leaderboard(self, group_id: uuid.UUID, limit: int = 20) -> list[tuple[User, int, int, int]]:
        """Рейтинг группы по завершённым соревнованиям: (участник, сумма очков, победы, игры).
        Победа — первое место с очками больше нуля (если никто не ответил верно, победителя нет)."""
        wins = func.sum(case(((RoomPlayer.place == 1) & (RoomPlayer.score > 0), 1), else_=0))
        stmt = (
            select(User, func.sum(RoomPlayer.score), wins, func.count(RoomPlayer.room_id))
            .join(RoomPlayer, RoomPlayer.user_id == User.id)
            .join(Room, Room.id == RoomPlayer.room_id)
            .where(Room.group_id == group_id, Room.status == RoomStatus.FINISHED)
            .group_by(User.id)
            .order_by(func.sum(RoomPlayer.score).desc(), wins.desc())
            .limit(limit)
        )
        return [(user, int(score or 0), int(won or 0), int(games)) for user, score, won, games in self.session.execute(stmt).all()]
