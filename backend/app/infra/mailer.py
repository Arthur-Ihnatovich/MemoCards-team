"""Отправка писем: реализации интерфейса Mailer (app/services/mailer.py).

Какая используется, задаёт настройка MAIL_BACKEND:
- console — для разработки: письмо сохраняется файлом .eml в MAIL_OUTBOX_DIR (его открывает
  любой почтовый клиент, например Outlook или Thunderbird), а тема письма с кодом пишется в журнал;
- smtp — настоящая отправка (Gmail, Яндекс, корпоративная почта или Mailpit в Docker);
- memory — письма в списке в памяти (тесты).
"""
import logging
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from pathlib import Path

from app.core.clock import utcnow
from app.core.config import Settings, get_settings
from app.services.mailer import Mailer, MemoryMailer, OutgoingEmail

logger = logging.getLogger(__name__)


def mask_email(address: str) -> str:
    """a***@example.com — в журнал не пишем адреса целиком (персональные данные)."""
    name, _, domain = address.partition("@")
    return f"{name[:1]}***@{domain}" if domain else "***"


def build_message(email: OutgoingEmail, sender: str) -> EmailMessage:
    message = EmailMessage()
    message["From"] = sender
    message["To"] = email.to
    message["Subject"] = email.subject
    message["Date"] = formatdate(localtime=True)
    message["Message-ID"] = make_msgid(domain="memocards.local")
    message.set_content(email.text)
    message.add_alternative(email.html, subtype="html")
    return message


class OutboxMailer:
    """Письма для разработки: не уходят в интернет, а складываются в папку."""

    def __init__(self, outbox_dir: Path, sender: str) -> None:
        self.outbox_dir = outbox_dir
        self.sender = sender

    def send(self, email: OutgoingEmail) -> None:
        self.outbox_dir.mkdir(parents=True, exist_ok=True)
        stamp = utcnow().strftime("%Y%m%d-%H%M%S-%f")
        path = self.outbox_dir / f"{stamp}.eml"
        path.write_bytes(build_message(email, self.sender).as_bytes())
        logger.info("Письмо для %s сохранено в %s: «%s»", mask_email(email.to), path.name, email.subject)


class SmtpMailer:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def send(self, email: OutgoingEmail) -> None:
        s = self.settings
        message = build_message(email, s.mail_from)
        context = ssl.create_default_context()
        if s.smtp_security == "ssl":
            server: smtplib.SMTP = smtplib.SMTP_SSL(s.smtp_host, s.smtp_port, timeout=10, context=context)
        else:
            server = smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=10)
        with server:
            if s.smtp_security == "starttls":
                server.starttls(context=context)
            if s.smtp_user:
                server.login(s.smtp_user, s.smtp_password)
            server.send_message(message)
        logger.info("Письмо отправлено на %s: «%s»", mask_email(email.to), email.subject.split(":")[0])


def build_mailer(settings: Settings | None = None) -> Mailer:
    settings = settings or get_settings()
    if settings.mail_backend == "smtp":
        return SmtpMailer(settings)
    if settings.mail_backend == "memory":
        return MemoryMailer()
    return OutboxMailer(settings.mail_outbox_dir, settings.mail_from)


# Один на всё приложение (как notifier в app/realtime/hub.py)
mailer = build_mailer()
