"""Интерфейс отправки писем.

Сервис не знает, как письмо доставляется (SMTP, файл, память): он просто вызывает `send`.
Реализации — в `app/infra/mailer.py`: настоящая отправка через SMTP и «почтовый ящик»
в папке для разработки. Так же устроен Notifier для WebSocket.
"""
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class OutgoingEmail:
    to: str
    subject: str
    text: str
    html: str


class Mailer(Protocol):
    def send(self, email: OutgoingEmail) -> None: ...


class MemoryMailer:
    """Складывает письма в список. Нужен для тестов: тест читает из письма код подтверждения."""

    def __init__(self) -> None:
        self.sent: list[OutgoingEmail] = []

    def send(self, email: OutgoingEmail) -> None:
        self.sent.append(email)

    def last_to(self, address: str) -> OutgoingEmail | None:
        return next((e for e in reversed(self.sent) if e.to == address), None)
