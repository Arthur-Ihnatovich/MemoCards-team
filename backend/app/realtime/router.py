"""WebSocket-эндпоинт `/ws?token=<access-токен>`.

Протокол — JSON-сообщения вида {"type", "channel", "payload"}.

Клиент → сервер:
- {"type": "message", "channel": "group:<id>", "payload": {"body": "…", "client_id": "tmp-1"}}
  (можно приложить карточку: "attachment": {"type": "card", "card_id": "…"}
   или файл: "attachment": {"type": "file", "upload_id": "…"})
- {"type": "message", "channel": "dm:<id собеседника>", "payload": {…}} — личное сообщение
- {"type": "typing",  "channel": "group:<id>" или "dm:<id собеседника>"}
- {"type": "room_answer", "channel": "room:<id>", "payload": {"round": 0, "option": 2}} — ответ в соревновании
- {"type": "room_sync",   "channel": "room:<id>"} — где сейчас игра (после переподключения)
- {"type": "ping"}

Сервер → клиент: hello, message, presence, typing, message_deleted,
member_joined, member_left, group_updated, group_decks_changed,
group_deleted, removed_from_group, direct_message, direct_message_deleted,
direct_read, rooms_changed, room_updated, room_started, room_countdown, room_question,
room_answered, room_round_result, room_finished, room_cancelled, room_state, error, pong.

Коды закрытия: 4401 — неверный или истёкший токен, 4403 — аккаунт заблокирован,
4409 — почта не подтверждена (клиент не переподключается, пока человек не введёт код).
"""
import json
import logging
import time
import uuid
from dataclasses import dataclass

import anyio
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from app.core.errors import AppError, Forbidden
from app.core.i18n import current_language, translate
from app.db.session import SessionLocal
from app.realtime.hub import contest, manager, notifier
from app.realtime.manager import Connection, make_event
from app.repositories.group_repository import GroupRepository
from app.repositories.room_repository import RoomRepository
from app.repositories.user_repository import UserRepository
from app.schemas.chat import MessageIn
from app.services import factory
from app.services.notifier import direct_channel, group_channel, room_channel

logger = logging.getLogger(__name__)

router = APIRouter()

TYPING_INTERVAL_SECONDS = 2.0
CLOSE_NOT_VERIFIED = 4409


@dataclass(frozen=True)
class _WsUser:
    id: uuid.UUID
    display_name: str
    channels: list[str]
    verified: bool


def _authenticate(token: str) -> _WsUser | None:
    if not token:
        return None
    with SessionLocal() as db:
        try:
            user = factory.auth_service(db).authenticate(token)
        except AppError:
            return None
        channels = [group_channel(gid) for gid in GroupRepository(db).group_ids_for_user(user.id)]
        # комнаты, где человек ждёт старта или играет: после обрыва связи он вернётся в игру
        channels += [room_channel(rid) for rid in RoomRepository(db).active_room_ids_for_user(user.id)]
        return _WsUser(user.id, user.display_name, channels, user.email_verified)


def _active_user(db, user_id: uuid.UUID):
    user = UserRepository(db).get(user_id)
    if user is None or not user.is_active:
        raise Forbidden("Аккаунт недоступен")
    return user


def _post_message(user_id: uuid.UUID, channel: str, data: MessageIn) -> None:
    """Сохраняет сообщение; разошлёт его сам сервис через Notifier."""
    kind, _, raw_id = channel.partition(":")
    target_id = uuid.UUID(raw_id)
    with SessionLocal() as db:
        user = _active_user(db, user_id)
        if kind == "dm":
            factory.direct_service(db, notifier).post(user, target_id, data)
        else:
            factory.chat_service(db, notifier).post(user, target_id, data)


def _typing_allowed(user_id: uuid.UUID, peer_id: uuid.UUID) -> bool:
    with SessionLocal() as db:
        return factory.direct_service(db, notifier).typing_allowed(user_id, peer_id)


def _error(code: str, message: str, client_id: str | None = None, lang: str | None = None) -> dict:
    """Событие-ошибка; текст — на языке соединения."""
    return make_event("error", payload={"code": code, "message": translate(message, lang), "client_id": client_id})


def _dm_peer(channel: object) -> uuid.UUID | None:
    """Из «dm:<id>» достаём id собеседника; для других каналов — None."""
    if not isinstance(channel, str) or not channel.startswith("dm:"):
        return None
    try:
        return uuid.UUID(channel[3:])
    except ValueError:
        return None


@router.websocket("/ws")
async def realtime_endpoint(websocket: WebSocket, token: str = Query(default="")) -> None:
    ws_user = await run_in_threadpool(_authenticate, token)
    await websocket.accept()
    if ws_user is None:
        await websocket.send_text(json.dumps(_error("unauthorized", "Требуется вход в систему")))
        await websocket.close(code=4401, reason="unauthorized")
        return
    if not ws_user.verified:
        await websocket.send_text(json.dumps(_error("email_not_verified", "Подтвердите почту")))
        await websocket.close(code=CLOSE_NOT_VERIFIED, reason="email_not_verified")
        return

    # язык выбрал LanguageMiddleware (параметр ?lang= в адресе соединения)
    conn = Connection(
        websocket=websocket, user_id=ws_user.id, display_name=ws_user.display_name, lang=current_language.get()
    )
    await manager.connect(conn, ws_user.channels)
    await manager.send(
        conn,
        make_event(
            "hello",
            payload={
                "user_id": str(ws_user.id),
                "channels": {ch: [str(uid) for uid in manager.online_user_ids(ch)] for ch in ws_user.channels},
            },
        ),
    )
    logger.info("WS: подключился user=%s, каналов: %s", ws_user.id, len(ws_user.channels))
    try:
        while True:
            raw = await websocket.receive_text()
            await _handle(conn, raw)
    except WebSocketDisconnect:
        pass
    finally:
        # Задачу соединения могут отменить (сервер останавливается, тестовый клиент закрывает сокет).
        # Без защиты от отмены рассылка «вышел из сети» тоже отменилась бы, и остальные участники
        # продолжали бы видеть человека онлайн. shield=True даёт отключению выполниться до конца.
        with anyio.CancelScope(shield=True):
            await manager.disconnect(conn)
        logger.info("WS: отключился user=%s", ws_user.id)


async def _handle(conn: Connection, raw: str) -> None:
    try:
        data = json.loads(raw)
        event_type = data.get("type")
        channel = data.get("channel")
        payload = data.get("payload") or {}
    except (ValueError, AttributeError):
        await manager.send(conn, _error("bad_request", "Некорректный JSON", lang=conn.lang))
        return

    if event_type == "ping":
        await manager.send(conn, make_event("pong"))
        return
    if event_type in ("room_answer", "room_sync"):
        await _room_event(conn, event_type, channel, payload)
        return
    if event_type not in ("message", "typing"):
        await manager.send(conn, _error("unknown_event", f"Неизвестный тип события: {event_type}", lang=conn.lang))
        return

    peer_id = _dm_peer(channel)
    # в канал группы можно писать, только если соединение на него подписано (человек в группе);
    # личный канал проверяет сервис: можно ли этому человеку писать
    if peer_id is None and (not isinstance(channel, str) or channel not in conn.channels):
        await manager.send(conn, _error("forbidden", "Нет доступа к этому каналу", lang=conn.lang))
        return

    if event_type == "typing":
        await _typing(conn, channel, peer_id)
        return

    client_id = payload.get("client_id") if isinstance(payload, dict) else None
    try:
        message = MessageIn.model_validate(payload)
        await run_in_threadpool(_post_message, conn.user_id, channel, message)
    except ValidationError as exc:
        first = exc.errors()[0] if exc.errors() else {}
        text = str(first.get("msg", "Некорректное сообщение")).removeprefix("Value error, ")
        await manager.send(conn, _error("validation_error", text, client_id, conn.lang))
    except AppError as exc:
        await manager.send(conn, _error(exc.code, exc.message, client_id, conn.lang))
    except Exception:  # noqa: BLE001 — соединение не должно падать из-за одной ошибки
        logger.exception("WS: ошибка при обработке сообщения от user=%s", conn.user_id)
        await manager.send(conn, _error("internal_error", "Не удалось отправить сообщение", client_id, conn.lang))


async def _typing(conn: Connection, channel: str, peer_id: uuid.UUID | None) -> None:
    # «печатает…» достаточно раз в пару секунд: чаще — только лишняя нагрузка на всех участников
    now = time.monotonic()
    if now - conn.last_typing < TYPING_INTERVAL_SECONDS:
        return
    conn.last_typing = now
    who = {"user_id": str(conn.user_id), "display_name": conn.display_name}
    if peer_id is None:
        await manager.publish(channel, make_event("typing", channel, who), exclude_user=conn.user_id)
        return
    # личная переписка: собеседник видит её как канал dm:<id того, кто печатает>
    if peer_id not in conn.dm_peers:
        if not await run_in_threadpool(_typing_allowed, conn.user_id, peer_id):
            return
        conn.dm_peers.add(peer_id)  # проверили один раз — для этого соединения запоминаем
    await manager.send_to_user(peer_id, make_event("typing", direct_channel(conn.user_id), who))


async def _room_event(conn: Connection, event_type: str, channel: object, payload: object) -> None:
    """События соревнования. Канал room:<id> есть у соединения, только если человек — игрок этой комнаты."""
    if not isinstance(channel, str) or not channel.startswith("room:") or channel not in conn.channels:
        await manager.send(conn, _error("forbidden", "Нет доступа к этому каналу", lang=conn.lang))
        return
    room_id = uuid.UUID(channel[5:])  # канал взят из подписок соединения, значит id корректный
    if event_type == "room_sync":
        await manager.send(conn, make_event("room_state", channel, contest.snapshot(room_id, conn.user_id)))
        return
    if isinstance(payload, dict):
        await contest.answer(room_id, conn.user_id, payload.get("round"), payload.get("option"))
