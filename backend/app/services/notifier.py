"""Интерфейс для событий реального времени.

Сервис не знает, как именно события доставляются (WebSocket, очередь…):
он просто вызывает методы Notifier. Реализация для WebSocket лежит в
`app/realtime/notifier.py`, а в тестах используется запоминающий фейк.
"""
import uuid
from typing import Protocol


def group_channel(group_id: uuid.UUID) -> str:
    return f"group:{group_id}"


def room_channel(room_id: uuid.UUID) -> str:
    """Соревновательная комната: вопросы, ответы, счёт (только для её игроков)."""
    return f"room:{room_id}"


def direct_channel(peer_id: uuid.UUID) -> str:
    """Личная переписка с человеком peer_id. «Печатает…» в ней приходит с каналом dm:<id того, кто печатает>."""
    return f"dm:{peer_id}"


class Notifier(Protocol):
    def publish(self, channel: str, event_type: str, payload: dict) -> None: ...

    def send_to_user(self, user_id: uuid.UUID, event_type: str, payload: dict) -> None: ...

    def subscribe(self, user_id: uuid.UUID, channel: str) -> None: ...

    def unsubscribe(self, user_id: uuid.UUID, channel: str) -> None: ...

    def close_channel(self, channel: str) -> None: ...

    def kick_user(self, user_id: uuid.UUID) -> None: ...

    def online_user_ids(self, channel: str) -> set[uuid.UUID]: ...

    def is_online(self, user_id: uuid.UUID) -> bool: ...

    def stats(self) -> dict[str, int]: ...


class NullNotifier:
    """Ничего не отправляет. Нужен для скриптов (seed) и простых тестов."""

    def publish(self, channel: str, event_type: str, payload: dict) -> None:
        pass

    def send_to_user(self, user_id: uuid.UUID, event_type: str, payload: dict) -> None:
        pass

    def subscribe(self, user_id: uuid.UUID, channel: str) -> None:
        pass

    def unsubscribe(self, user_id: uuid.UUID, channel: str) -> None:
        pass

    def close_channel(self, channel: str) -> None:
        pass

    def kick_user(self, user_id: uuid.UUID) -> None:
        pass

    def online_user_ids(self, channel: str) -> set[uuid.UUID]:
        return set()

    def is_online(self, user_id: uuid.UUID) -> bool:
        return False

    def stats(self) -> dict[str, int]:
        return {"connections": 0, "users": 0}
