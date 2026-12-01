"""Журналирование (задание 4/1).

Аналог Log4j2 с Rolling file для Python: `RotatingFileHandler` пишет в
`logs/log.txt`. Когда файл дорастает до `LOG_MAX_BYTES`, он переименовывается
в `log.txt.1` (старый `.1` становится `.2` и т.д.), а запись продолжается в
новый `log.txt`. Хранится не больше `LOG_BACKUP_COUNT` старых файлов.

Как используются уровни:
- DEBUG    — слой доступа к данным (repositories): какие запросы выполняются;
- INFO     — сервисы и HTTP: успешные бизнес-операции, каждый запрос;
- WARNING  — бизнес-отказы: неверный пароль, нет прав, дубль email;
- ERROR    — непредвиденные исключения (500);
- CRITICAL — приложение не может работать (недоступна база при старте).
  В Python уровень FATAL — это синоним CRITICAL.
"""
import logging
import logging.config

from app.core.config import get_settings

CONSOLE_FORMAT = "%(asctime)s %(levelname)-8s %(name)s: %(message)s"
FILE_FORMAT = "%(asctime)s %(levelname)-8s [%(name)s:%(lineno)d] %(message)s"
CLIENT_FORMAT = "%(asctime)s %(levelname)-8s %(message)s"


def setup_logging() -> None:
    settings = get_settings()

    handlers: dict[str, dict] = {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "console",
            "level": settings.log_level,
        }
    }
    # журнал браузера (задание 6/1) — отдельным файлом client.txt, чтобы не смешивать с записями сервера
    client_handlers = ["console"]
    if settings.log_to_file:
        settings.log_dir.mkdir(parents=True, exist_ok=True)
        handlers["file"] = {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": str(settings.log_dir / "log.txt"),
            "maxBytes": settings.log_max_bytes,
            "backupCount": settings.log_backup_count,
            "encoding": "utf-8",
            "formatter": "file",
            "level": "DEBUG",
        }
        handlers["client_file"] = {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": str(settings.log_dir / "client.txt"),
            "maxBytes": settings.log_max_bytes,
            "backupCount": settings.log_backup_count,
            "encoding": "utf-8",
            "formatter": "client",
            "level": "DEBUG",
        }
        client_handlers.append("client_file")

    logging.config.dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "console": {"format": CONSOLE_FORMAT},
                "file": {"format": FILE_FORMAT},
                "client": {"format": CLIENT_FORMAT},
            },
            "handlers": handlers,
            "root": {"level": settings.log_level, "handlers": [h for h in handlers if h != "client_file"]},
            "loggers": {
                # записи браузера: в консоль и в logs/client.txt, но не в log.txt сервера
                "client": {"level": "INFO", "handlers": client_handlers, "propagate": False},
                # подробности о запросах к БД нужны только в файле
                "app.repositories": {"level": "DEBUG"},
                # каждый запрос логирует наш middleware, стандартный лог uvicorn не дублируем
                "uvicorn.access": {"level": "WARNING"},
                "sqlalchemy.engine": {"level": "WARNING"},
            },
        }
    )
