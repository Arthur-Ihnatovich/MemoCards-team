"""Менеджер WebSocket-соединений.

Хранит, кто сейчас онлайн и на какие каналы подписано каждое соединение,
и рассылает события. У одного пользователя может быть несколько соединений
(несколько вкладок или устройств): «онлайн» он, пока открыто хотя бы одно.

Состояние защищено обычной блокировкой (threading.RLock): его читают и
синхронные HTTP-обработчики из пула потоков. Сами отправки выполняются в
цикле событий; из других потоков их ставят в очередь через schedule().
"""
import asyncio
import json
import logging
import threading
import uuid
from collections.abc import Coroutine
from dataclasses import dataclass, field

from starlette.websockets import WebSocket

from app.core.clock import utcnow

logger = logging.getLogger(__name__)


def make_event(event_type: str, channel: str | None = None, payload: dict | None = None) -> dict:
    """Формат любого события: {"type", "channel", "payload", "ts"}."""
    return {"type": event_type, "channel": channel, "payload": payload or {}, "ts": utcnow().isoformat()}


@dataclass(eq=False)
class Connection:
    websocket: WebSocket
    user_id: uuid.UUID
    display_name: str
    channels: set[str] = field(default_factory=set)
    send_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    last_typing: float = 0.0  # когда это соединение последний раз прислало «печатает…» (time.monotonic)
    dm_peers: set[uuid.UUID] = field(default_factory=set)  # кому уже проверено право писать лично
    lang: str = "ru"  # язык интерфейса: на нём приходят ошибки (задание 7/2)
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])


class ConnectionManager:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._by_user: dict[uuid.UUID, set[Connection]] = {}
        self._names: dict[uuid.UUID, str] = {}

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    # ---------- чтение состояния (из любого потока) ----------
    def online_user_ids(self, channel: str) -> set[uuid.UUID]:
        with self._lock:
            return {
                user_id
                for user_id, conns in self._by_user.items()
                if any(channel in conn.channels for conn in conns)
            }

    def is_online(self, user_id: uuid.UUID) -> bool:
        """Открыта ли у человека хотя бы одна вкладка с приложением."""
        with self._lock:
            return bool(self._by_user.get(user_id))

    def stats(self) -> dict[str, int]:
        with self._lock:
            return {
                "connections": sum(len(conns) for conns in self._by_user.values()),
                "users": len(self._by_user),
            }

    def _presence(self, user_id: uuid.UUID, channel: str, online: bool) -> dict:
        return make_event(
            "presence",
            channel,
            {"user_id": str(user_id), "display_name": self._names.get(user_id, ""), "online": online},
        )

    # ---------- подключение и отключение ----------
    async def connect(self, conn: Connection, channels: list[str]) -> None:
        with self._lock:
            others = self._by_user.get(conn.user_id, set())
            already = set().union(*(c.channels for c in others))
            conn.channels = set(channels)
            self._by_user.setdefault(conn.user_id, set()).add(conn)
            self._names[conn.user_id] = conn.display_name
            appeared = conn.channels - already
        for channel in appeared:
            await self.publish(channel, self._presence(conn.user_id, channel, True), exclude_user=conn.user_id)

    async def disconnect(self, conn: Connection) -> None:
        with self._lock:
            conns = self._by_user.get(conn.user_id)
            if not conns or conn not in conns:
                return
            conns.discard(conn)
            remaining = set().union(*(c.channels for c in conns))
            if not conns:
                del self._by_user[conn.user_id]
            disappeared = conn.channels - remaining
        for channel in disappeared:
            await self.publish(channel, self._presence(conn.user_id, channel, False), exclude_user=conn.user_id)

    # ---------- подписки (вступил в группу, вышел, группу удалили) ----------
    async def subscribe(self, user_id: uuid.UUID, channel: str) -> None:
        with self._lock:
            conns = list(self._by_user.get(user_id, ()))
            was_present = any(channel in c.channels for c in conns)
            for conn in conns:
                conn.channels.add(channel)
        if conns and not was_present:
            await self.publish(channel, self._presence(user_id, channel, True), exclude_user=user_id)

    async def unsubscribe(self, user_id: uuid.UUID, channel: str) -> None:
        with self._lock:
            conns = list(self._by_user.get(user_id, ()))
            was_present = any(channel in c.channels for c in conns)
            for conn in conns:
                conn.channels.discard(channel)
        if was_present:
            await self.publish(channel, self._presence(user_id, channel, False), exclude_user=user_id)

    async def close_channel(self, channel: str) -> None:
        with self._lock:
            for conns in self._by_user.values():
                for conn in conns:
                    conn.channels.discard(channel)

    async def kick_user(self, user_id: uuid.UUID, code: int = 4403, reason: str = "blocked") -> None:
        with self._lock:
            targets = list(self._by_user.get(user_id, ()))
        for conn in targets:
            try:
                await conn.websocket.close(code=code, reason=reason)
            except Exception:  # noqa: BLE001 — соединение уже могло закрыться
                pass

    # ---------- отправка ----------
    async def publish(
        self,
        channel: str,
        event: dict,
        exclude_user: uuid.UUID | None = None,
        exclude_conn: Connection | None = None,
    ) -> None:
        # список получателей фиксируем сразу, до первого await
        with self._lock:
            targets = [
                conn
                for conns in self._by_user.values()
                for conn in conns
                if channel in conn.channels and conn.user_id != exclude_user and conn is not exclude_conn
            ]
        await self._send_many(targets, event)

    async def send_to_user(self, user_id: uuid.UUID, event: dict) -> None:
        with self._lock:
            targets = list(self._by_user.get(user_id, ()))
        await self._send_many(targets, event)

    async def send(self, conn: Connection, event: dict) -> None:
        await self._send_many([conn], event)

    async def _send_many(self, targets: list[Connection], event: dict) -> None:
        if not targets:
            return
        text = json.dumps(event, ensure_ascii=False, default=str)
        await asyncio.gather(*(self._send_text(conn, text) for conn in targets))

    @staticmethod
    async def _send_text(conn: Connection, text: str) -> None:
        try:
            async with conn.send_lock:
                await conn.websocket.send_text(text)
        except Exception as exc:  # noqa: BLE001 — клиент отключился во время отправки
            logger.debug("Не удалось отправить в соединение %s: %s", conn.id, exc)

    # ---------- вызов из синхронного кода ----------
    def schedule(self, coro: Coroutine) -> None:
        """Поставить корутину в цикл событий из любого потока (не дожидаясь её)."""
        loop = self._loop
        if loop is None or loop.is_closed():
            coro.close()
            logger.debug("Realtime: событие пропущено — цикл событий не запущен")
            return
        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        if running is loop:
            loop.create_task(coro)
        else:
            asyncio.run_coroutine_threadsafe(coro, loop)
