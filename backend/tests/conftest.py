"""Общие настройки тестов. Выполняются ДО импорта приложения.

- журнал в файл во время тестов не пишем;
- приложение подключается к ТЕСТОВОЙ базе (TEST_DATABASE_URL), чтобы
  интеграционные тесты никогда не трогали рабочие данные;
- письма складываются в память (тест читает из них код подтверждения),
  а загруженные файлы — во временную папку.
"""
import os
import tempfile
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
_env_file = dotenv_values(ROOT / ".env")

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL") or _env_file.get("TEST_DATABASE_URL")
if TEST_DATABASE_URL:
    os.environ["DATABASE_URL"] = TEST_DATABASE_URL

os.environ["LOG_TO_FILE"] = "false"
os.environ["MAIL_BACKEND"] = "memory"
# соревнования в тестах — без долгих пауз между раундами
os.environ["CONTEST_COUNTDOWN_SECONDS"] = "0.05"
os.environ["CONTEST_PAUSE_SECONDS"] = "0.05"
os.environ["MEDIA_DIR"] = tempfile.mkdtemp(prefix="memocards-test-media-")
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("LOG_LEVEL", "WARNING")
