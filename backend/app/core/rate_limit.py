"""Простое ограничение частоты: не больше `limit` событий за `window` секунд на ключ.

Используется для чата (сообщений от одного пользователя) и для входа
(неудачных попыток с одним email).
"""
import threading
import time
from collections import deque
from collections.abc import Callable, Hashable


class SlidingWindowLimiter:
    def __init__(self, limit: int, window: float, clock: Callable[[], float] = time.monotonic) -> None:
        self.limit = limit
        self.window = window
        self._clock = clock
        self._events: dict[Hashable, deque[float]] = {}
        self._lock = threading.Lock()

    def _recent(self, key: Hashable, now: float) -> deque[float]:
        """События ключа за последнее окно (старые выбрасываются)."""
        events = self._events.get(key, deque())
        while events and now - events[0] >= self.window:
            events.popleft()
        if events:
            self._events[key] = events
        else:
            self._events.pop(key, None)  # пустые очереди не храним — память не растёт
        return events

    def allow(self, key: Hashable) -> bool:
        """Можно ли событие сейчас; если можно — оно записывается."""
        now = self._clock()
        with self._lock:
            events = self._recent(key, now)
            if len(events) >= self.limit:
                return False
            events.append(now)
            self._events[key] = events
            return True

    def blocked(self, key: Hashable) -> bool:
        """Исчерпан ли лимит (ничего не записывает)."""
        now = self._clock()
        with self._lock:
            return len(self._recent(key, now)) >= self.limit

    def reset(self, key: Hashable) -> None:
        with self._lock:
            self._events.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._events.clear()
