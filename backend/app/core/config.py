"""Настройки приложения.

Значения берутся из переменных окружения, а если их нет, то из файла `.env`
в корне репозитория (шаблон лежит в `.env.example`).
"""
from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]

DEFAULT_JWT_SECRET = "dev-secret-change-me"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "MemoCards API"
    environment: str = "development"  # development | production | test

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/memocards"
    test_database_url: str | None = None

    jwt_secret: str = DEFAULT_JWT_SECRET
    jwt_algorithm: str = "HS256"
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 7

    # Адреса фронтенда, которым разрешено обращаться к API (через запятую).
    # По умолчанию — фронтенд на компьютере разработчика (npm run dev, порт 5173).
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    log_dir: Path = BASE_DIR / "logs"
    log_level: str = "INFO"
    log_to_file: bool = True
    log_max_bytes: int = 1_048_576  # 1 МБ на файл
    log_backup_count: int = 5       # log.txt.1 … log.txt.5

    # Защита чата от спама: не больше N сообщений за окно в секундах
    chat_rate_limit: int = 5
    chat_rate_window_seconds: float = 5.0

    # Защита от подбора пароля: после N неудачных попыток входа с одним email — пауза
    login_rate_limit: int = 10
    login_rate_window_seconds: float = 300.0

    # Адрес сайта (фронтенда): из него строятся ссылки в письмах, например /verify-email?token=…
    frontend_url: str = "http://127.0.0.1:5173"

    # Почта (задание 6/3). MAIL_BACKEND:
    #   console — письма не отправляются, а сохраняются файлами .eml в MAIL_OUTBOX_DIR и пишутся в журнал
    #             (удобно для разработки: код подтверждения видно сразу);
    #   smtp    — настоящая отправка через SMTP-сервер (Gmail, Яндекс, Mailpit в Docker);
    #   memory  — письма складываются в список в памяти (для тестов).
    mail_backend: str = "console"
    mail_from: str = "MemoCards <no-reply@memocards.local>"
    mail_outbox_dir: Path = BASE_DIR / "mail-outbox"
    smtp_host: str = "localhost"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_security: str = "starttls"  # starttls | ssl | none

    # Подтверждение email: сколько живёт код и как часто можно просить новый
    email_code_ttl_minutes: int = 15
    email_resend_seconds: int = 60
    email_code_max_attempts: int = 5

    # Файлы: аватарки и вложения чата лежат в MEDIA_DIR (в Docker — отдельный том)
    media_dir: Path = BASE_DIR / "media"
    max_upload_mb: int = 10
    max_avatar_mb: int = 2

    # Кому пишут в «Поддержку»: email администратора. Пусто — первый администратор в базе.
    support_email: str = ""

    # Журнал клиента (задание 6/1): не больше N пачек записей в минуту с одного адреса
    client_log_rate_limit: int = 30

    # Соревнования: отсчёт перед первым вопросом и пауза после каждого раунда (посмотреть ответ и счёт)
    contest_countdown_seconds: float = 3.0
    contest_pause_seconds: float = 4.0

    @field_validator("log_dir", "mail_outbox_dir", "media_dir")
    @classmethod
    def relative_to_backend(cls, value: Path) -> Path:
        """MEDIA_DIR=media в .env — это папка backend/media, откуда бы ни запускали сервер."""
        return value if value.is_absolute() else BASE_DIR / value

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
