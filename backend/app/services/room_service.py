"""Соревновательные комнаты (use case 2.7).

Как проходит соревнование:
1. Участник группы открывает комнату по колоде — в чат группы приходит сообщение со ссылкой.
2. Остальные заходят (всего от 2 до 5 игроков). Ждут, пока организатор нажмёт «Начать».
3. Сервис готовит вопросы (как в квизе: 4 варианта, неправильные — из других карточек колоды)
   и передаёт игру «ведущему» (ContestEngine, реализация — app/realtime/contest.py).
4. Ведущий проводит раунды по времени и по окончании вызывает finish(): итоги и места
   сохраняются, в чат группы приходит сообщение о победителе, растёт рейтинг группы.

Сервис не знает ни про таймеры, ни про WebSocket: события уходят через Notifier.
"""
import logging
import random
import uuid
from collections.abc import Callable
from datetime import datetime

from app.core.clock import utcnow
from app.core.contest import MAX_PLAYERS, MIN_PLAYERS, standings
from app.core.errors import Conflict, Forbidden, NotFound
from app.core.quiz_builder import NotEnoughCards, QuizSourceCard, build_quiz
from app.models import ChatMessage, MessageKind, Room, RoomPlayer, RoomStatus, User
from app.repositories.chat_repository import ChatRepository
from app.repositories.deck_repository import CardRepository
from app.repositories.group_repository import GroupRepository
from app.repositories.room_repository import RoomRepository
from app.schemas.chat import MessageOut
from app.schemas.common import UserBrief
from app.schemas.room import LeaderboardRow, RoomCreate, RoomOut
from app.services import UnitOfWork
from app.services.contest import ContestEngine, ContestPlan, ContestQuestion
from app.services.deck_service import DeckService
from app.services.notifier import Notifier, group_channel, room_channel

logger = logging.getLogger(__name__)


class RoomService:
    def __init__(
        self,
        uow: UnitOfWork,
        rooms: RoomRepository,
        groups: GroupRepository,
        decks: DeckService,
        cards: CardRepository,
        chat: ChatRepository,
        notifier: Notifier,
        engine: ContestEngine,
        rng: random.Random | None = None,
        clock: Callable[[], datetime] = utcnow,
    ) -> None:
        self.uow = uow
        self.rooms = rooms
        self.groups = groups
        self.decks = decks
        self.cards = cards
        self.chat = chat
        self.notifier = notifier
        self.engine = engine
        self.rng = rng or random.Random()
        self.clock = clock

    # ---------- проверки ----------
    def _membership(self, user: User, group_id: uuid.UUID, *, to_play: bool = False, missing: str = "Группа не найдена"):
        group = self.groups.get(group_id)
        member = self.groups.get_member(group_id, user.id) if group else None
        if group is None or (member is None and not user.is_admin):
            raise NotFound(missing)  # чужая группа (и её комнаты) выглядит как несуществующая
        if to_play and member is None:
            raise Forbidden("Соревноваться могут только участники группы")
        return group

    def _room(self, user: User, room_id: uuid.UUID, *, to_play: bool = False) -> Room:
        room = self.rooms.get(room_id)
        if room is None:
            raise NotFound("Комната не найдена")
        self._membership(user, room.group_id, to_play=to_play, missing="Комната не найдена")
        return room

    def _out(self, room: Room) -> RoomOut:
        return RoomOut.build(room, MAX_PLAYERS)

    def _sources(self, deck_id: uuid.UUID) -> list[QuizSourceCard]:
        return [QuizSourceCard(c.id, c.front, c.back) for c in self.cards.list_by_deck(deck_id)]

    def _system_message(self, room: Room, actor: User | None, text: str, event: dict) -> ChatMessage:
        """Сообщение в чат группы: «Кирилл открыл соревнование…». Как и другие системные сообщения,
        кроме русского текста хранит событие — клиент покажет его на языке читателя."""
        message = ChatMessage(
            group_id=room.group_id,
            sender_id=actor.id if actor else None,
            kind=MessageKind.SYSTEM,
            body=text,
            attachment={"type": "event", "room_id": str(room.id), **event},
            created_at=self.clock(),
        )
        message.sender = actor
        return self.chat.add(message)

    def _publish_changes(self, room: Room, event: str, message: ChatMessage | None = None) -> None:
        """После commit: событие в канал комнаты, «список комнат изменился» — в канал группы
        и, если есть, системное сообщение в чат группы."""
        payload = {"room": self._out(room).model_dump(mode="json")}
        self.notifier.publish(room_channel(room.id), event, payload)
        self.notifier.publish(
            group_channel(room.group_id),
            "rooms_changed",
            {"group_id": str(room.group_id), "room_id": str(room.id), "status": room.status.value},
        )
        if message is not None:
            self.notifier.publish(group_channel(room.group_id), "message", MessageOut.build(message).model_dump(mode="json"))

    # ---------- чтение ----------
    def detail(self, user: User, room_id: uuid.UUID) -> RoomOut:
        return self._out(self._room(user, room_id))

    def list_for_group(self, user: User, group_id: uuid.UUID) -> list[RoomOut]:
        self._membership(user, group_id)
        return [self._out(room) for room in self.rooms.list_for_group(group_id)]

    def leaderboard(self, user: User, group_id: uuid.UUID) -> list[LeaderboardRow]:
        self._membership(user, group_id)
        return [
            LeaderboardRow(user=UserBrief.model_validate(person), score=score, wins=wins, games=games)
            for person, score, wins, games in self.rooms.leaderboard(group_id)
        ]

    # ---------- действия ----------
    def create(self, user: User, group_id: uuid.UUID, data: RoomCreate) -> RoomOut:
        self._membership(user, group_id, to_play=True)
        deck = self.decks.get_viewable(user, data.deck_id)
        try:
            build_quiz(self._sources(deck.id), data.question_count, self.rng)  # проверка: хватает ли карточек
        except NotEnoughCards as exc:
            raise Conflict(str(exc), code="not_enough_cards") from exc

        now = self.clock()
        room = Room(
            group_id=group_id,
            deck_id=deck.id,
            deck_title=deck.title,
            host_id=user.id,
            status=RoomStatus.WAITING,
            question_count=data.question_count,
            seconds_per_question=data.seconds_per_question,
            created_at=now,
        )
        room.host = user
        player = RoomPlayer(user_id=user.id, joined_at=now, score=0, correct_count=0)
        player.user = user
        room.players = [player]
        self.rooms.add(room)
        message = self._system_message(
            room,
            user,
            f"{user.display_name} открыл(а) соревнование по колоде «{deck.title}»",
            {"event": "room_opened", "name": user.display_name, "deck": deck.title},
        )
        self.uow.commit()
        self.notifier.subscribe(user.id, room_channel(room.id))
        self._publish_changes(room, "room_updated", message)
        logger.info("Открыта комната id=%s в группе id=%s", room.id, group_id)
        return self._out(room)

    def join(self, user: User, room_id: uuid.UUID) -> RoomOut:
        room = self._room(user, room_id, to_play=True)
        if self.rooms.get_player(room.id, user.id) is not None:
            return self._out(room)  # уже в комнате — например, вернулся после обрыва связи
        if room.status != RoomStatus.WAITING:
            raise Conflict("Соревнование уже началось или закончилось", code="room_closed")
        if len(room.players) >= MAX_PLAYERS:
            raise Conflict(f"В комнате уже {MAX_PLAYERS} игроков, больше нельзя", code="room_full")
        player = RoomPlayer(user_id=user.id, joined_at=self.clock(), score=0, correct_count=0)
        player.user = user
        room.players.append(player)
        self.uow.commit()
        self.notifier.subscribe(user.id, room_channel(room.id))
        self._publish_changes(room, "room_updated")
        logger.info("user=%s вошёл в комнату id=%s", user.id, room.id)
        return self._out(room)

    def leave(self, user: User, room_id: uuid.UUID) -> None:
        room = self._room(user, room_id)
        player = self.rooms.get_player(room.id, user.id)
        if player is None:
            raise NotFound("Вы не в этой комнате")
        if room.status != RoomStatus.WAITING:
            raise Conflict("Выйти можно только до начала соревнования", code="room_started")
        if room.host_id == user.id:
            # организатор ушёл до старта — комната закрывается для всех
            room.status = RoomStatus.CANCELLED
            room.finished_at = self.clock()
            self.uow.commit()
            self._publish_changes(room, "room_cancelled")
            self.notifier.close_channel(room_channel(room.id))
            logger.info("Комната id=%s закрыта организатором", room.id)
            return
        room.players.remove(player)
        self.uow.commit()
        self.notifier.unsubscribe(user.id, room_channel(room.id))
        self._publish_changes(room, "room_updated")

    def start(self, user: User, room_id: uuid.UUID) -> RoomOut:
        room = self._room(user, room_id, to_play=True)
        if room.host_id != user.id:
            raise Forbidden("Начать может только тот, кто открыл комнату")
        if room.status != RoomStatus.WAITING:
            raise Conflict("Соревнование уже началось или закончилось", code="room_closed")
        if len(room.players) < MIN_PLAYERS:
            raise Conflict(f"Нужно хотя бы {MIN_PLAYERS} игрока", code="not_enough_players")
        if room.deck_id is None:
            raise Conflict("Колоду удалили. Откройте новую комнату", code="deck_deleted")
        try:
            built = build_quiz(self._sources(room.deck_id), room.question_count, self.rng)
        except NotEnoughCards as exc:
            raise Conflict(str(exc), code="not_enough_cards") from exc

        questions = [ContestQuestion(q.prompt, q.options, q.correct_index) for q in built]
        room.questions = [{"prompt": q.prompt, "options": q.options, "correct_index": q.correct_index} for q in questions]
        room.status = RoomStatus.RUNNING
        room.started_at = self.clock()
        self.uow.commit()
        self.engine.start(
            ContestPlan(
                room_id=room.id,
                questions=questions,
                seconds_per_question=room.seconds_per_question,
                player_ids=[p.user_id for p in room.players],
                names={p.user_id: p.user.display_name for p in room.players},
            )
        )
        self._publish_changes(room, "room_started")
        logger.info("Соревнование в комнате id=%s началось: %s игроков", room.id, len(room.players))
        return self._out(room)

    def finish(self, room_id: uuid.UUID, scores: dict[uuid.UUID, tuple[int, int]]) -> RoomOut:
        """Итоги от ведущего: {игрок: (очки, верные ответы)}. Сохраняем места и пишем в чат о победителе."""
        room = self.rooms.get(room_id)
        if room is None:
            raise NotFound("Комната не найдена")
        if room.status != RoomStatus.RUNNING:
            return self._out(room)
        table = standings({str(p.user_id): scores.get(p.user_id, (0, 0)) for p in room.players})
        by_id = {p.user_id: p for p in room.players}
        for row in table:
            player = by_id[uuid.UUID(row.user_id)]
            player.score, player.correct_count, player.place = row.score, row.correct, row.place
        room.status = RoomStatus.FINISHED
        room.finished_at = self.clock()
        # победа засчитывается, только если есть очки: «победитель» с нулём выглядел бы странно
        best = table[0] if table and table[0].score > 0 else None
        if best is not None:
            winner = by_id[uuid.UUID(best.user_id)].user
            message = self._system_message(
                room,
                None,
                f"Соревнование по колоде «{room.deck_title}» закончилось. Победил(а) {winner.display_name}: {best.score} очков",
                {"event": "room_finished", "name": winner.display_name, "deck": room.deck_title, "score": best.score},
            )
        else:
            message = self._system_message(
                room,
                None,
                f"Соревнование по колоде «{room.deck_title}» закончилось. Верных ответов не было",
                {"event": "room_no_winner", "deck": room.deck_title},
            )
        self.uow.commit()
        self._publish_changes(room, "room_finished", message)
        self.notifier.close_channel(room_channel(room.id))
        logger.info("Соревнование в комнате id=%s закончилось", room.id)
        return self._out(room)

    def abort(self, room_id: uuid.UUID) -> None:
        """Ведущий не смог довести игру до конца (ошибка на сервере): закрываем комнату без итогов."""
        room = self.rooms.get(room_id)
        if room is None or room.status != RoomStatus.RUNNING:
            return
        room.status = RoomStatus.CANCELLED
        room.finished_at = self.clock()
        self.uow.commit()
        self._publish_changes(room, "room_cancelled")
        self.notifier.close_channel(room_channel(room.id))
        logger.warning("Соревнование в комнате id=%s прервано", room.id)

    def cancel_unfinished(self) -> int:
        """При запуске сервера: игры, которые шли до перезапуска, уже не продолжить — закрываем их."""
        count = 0
        for room in self.rooms.unfinished():
            room.status = RoomStatus.CANCELLED
            room.finished_at = self.clock()
            count += 1
        if count:
            self.uow.commit()
            logger.warning("Закрыто незавершённых комнат после перезапуска: %s", count)
        return count
