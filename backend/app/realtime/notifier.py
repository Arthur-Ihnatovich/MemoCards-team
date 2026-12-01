import uuid

from app.realtime.manager import ConnectionManager, make_event


class RealtimeNotifier:
    """Реализация интерфейса Notifier (app/services/notifier.py) поверх WebSocket.

    Методы синхронные: их вызывают сервисы из обычного кода. Сама отправка
    ставится в очередь цикла событий и выполняется асинхронно.
    """

    def __init__(self, manager: ConnectionManager) -> None:
        self.manager = manager

    def publish(self, channel: str, event_type: str, payload: dict) -> None:
        self.manager.schedule(self.manager.publish(channel, make_event(event_type, channel, payload)))

    def send_to_user(self, user_id: uuid.UUID, event_type: str, payload: dict) -> None:
        self.manager.schedule(self.manager.send_to_user(user_id, make_event(event_type, None, payload)))

    def subscribe(self, user_id: uuid.UUID, channel: str) -> None:
        self.manager.schedule(self.manager.subscribe(user_id, channel))

    def unsubscribe(self, user_id: uuid.UUID, channel: str) -> None:
        self.manager.schedule(self.manager.unsubscribe(user_id, channel))

    def close_channel(self, channel: str) -> None:
        self.manager.schedule(self.manager.close_channel(channel))

    def kick_user(self, user_id: uuid.UUID) -> None:
        self.manager.schedule(self.manager.kick_user(user_id))

    def online_user_ids(self, channel: str) -> set[uuid.UUID]:
        return self.manager.online_user_ids(channel)

    def is_online(self, user_id: uuid.UUID) -> bool:
        return self.manager.is_online(user_id)

    def stats(self) -> dict[str, int]:
        return self.manager.stats()
