import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models import Room, RoomPlayer, RoomStatus
from app.schemas.common import UserBrief


class RoomCreate(BaseModel):
    deck_id: uuid.UUID
    question_count: int = Field(default=10, ge=3, le=20)
    seconds_per_question: int = Field(default=15, ge=5, le=60)


class RoomPlayerOut(BaseModel):
    user: UserBrief
    score: int
    correct_count: int
    place: int | None


class RoomOut(BaseModel):
    id: uuid.UUID
    group_id: uuid.UUID
    deck_id: uuid.UUID | None
    deck_title: str
    host: UserBrief | None
    status: RoomStatus
    question_count: int
    seconds_per_question: int
    players: list[RoomPlayerOut]
    max_players: int
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None

    @classmethod
    def build(cls, room: Room, max_players: int) -> "RoomOut":
        def player(p: RoomPlayer) -> RoomPlayerOut:
            return RoomPlayerOut(
                user=UserBrief.model_validate(p.user), score=p.score, correct_count=p.correct_count, place=p.place
            )

        players = sorted(room.players, key=lambda p: (p.place or 99, p.joined_at))
        return cls(
            id=room.id,
            group_id=room.group_id,
            deck_id=room.deck_id,
            deck_title=room.deck_title,
            host=UserBrief.model_validate(room.host) if room.host else None,
            status=room.status,
            question_count=room.question_count,
            seconds_per_question=room.seconds_per_question,
            players=[player(p) for p in players],
            max_players=max_players,
            created_at=room.created_at,
            started_at=room.started_at,
            finished_at=room.finished_at,
        )


class LeaderboardRow(BaseModel):
    user: UserBrief
    score: int = Field(description="Сумма очков во всех завершённых соревнованиях группы")
    wins: int = Field(description="Сколько раз занял первое место")
    games: int
