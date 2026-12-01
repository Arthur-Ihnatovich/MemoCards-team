"""Интеграционные тесты: настоящий HTTP через TestClient, настоящая PostgreSQL.

База — TEST_DATABASE_URL (в её имени обязательно должно быть «test»).
Перед запуском схема пересоздаётся миграциями Alembic (заодно проверяем их),
а перед каждым тестом все таблицы очищаются.
"""
import re
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text, update

from tests.conftest import TEST_DATABASE_URL

ROOT = Path(__file__).resolve().parents[2]
PASSWORD = "correct-horse-1"


@pytest.fixture(scope="session")
def database():
    if not TEST_DATABASE_URL:
        pytest.skip("TEST_DATABASE_URL не задан — интеграционные тесты пропущены")
    if "test" not in TEST_DATABASE_URL.rsplit("/", 1)[-1]:
        pytest.skip("Имя тестовой базы должно содержать «test» (защита рабочих данных)")

    from app.db.session import engine

    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"Тестовая база недоступна: {exc}")

    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))

    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "alembic"))
    config.attributes["database_url"] = TEST_DATABASE_URL
    config.attributes["configure_logger"] = False
    command.upgrade(config, "head")
    yield engine


@pytest.fixture(autouse=True)
def clean_tables(database):
    from app.db.base import Base
    from app.infra.mailer import mailer
    from app.services import client_log_service
    from app.services.auth_service import login_limiter
    from app.services.chat_service import default_limiter

    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with database.begin() as connection:
        connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    default_limiter.clear()
    login_limiter.clear()
    client_log_service.default_limiter.clear()
    mailer.sent.clear()
    yield


@pytest.fixture
def client(database):
    from app.main import app

    with TestClient(app) as test_client:  # with — чтобы выполнился lifespan (запуск хаба WebSocket)
        yield test_client


class Account:
    def __init__(self, data: dict) -> None:
        self.user = data["user"]
        self.id = data["user"]["id"]
        self.token = data["tokens"]["access_token"]
        self.refresh = data["tokens"]["refresh_token"]

    @property
    def h(self) -> dict:
        return {"Authorization": f"Bearer {self.token}"}


def last_code(email: str) -> str:
    """Шестизначный код из последнего письма на этот адрес (письма в тестах хранятся в памяти)."""
    from app.infra.mailer import mailer

    letter = mailer.last_to(email)
    assert letter is not None, f"письмо на {email} не отправлено"
    return re.search(r"\b(\d{6})\b", letter.text).group(1)


def last_link_token(email: str) -> str:
    from app.infra.mailer import mailer

    return re.search(r"verify-email\?token=([\w-]+)", mailer.last_to(email).text).group(1)


def register(
    client, email: str, name: str = "Анна", password: str = PASSWORD, verify: bool = True
) -> Account:
    """Регистрация через API. verify=True — сразу вводим код из письма, как сделал бы человек."""
    response = client.post("/api/auth/register", json={"email": email, "password": password, "display_name": name})
    assert response.status_code == 201, response.text
    account = Account(response.json())
    if verify:
        confirmed = client.post("/api/auth/verify-email", json={"code": last_code(email)}, headers=account.h)
        assert confirmed.status_code == 200, confirmed.text
        account.user = confirmed.json()
    return account


def make_admin(email: str) -> None:
    from app.db.session import SessionLocal
    from app.models import User, UserRole

    with SessionLocal() as db:
        db.execute(update(User).where(User.email == email).values(role=UserRole.ADMIN))
        db.commit()


def create_deck(client, account: Account, title: str = "Матанализ", cards: int = 0, **extra) -> dict:
    response = client.post("/api/decks", json={"title": title, **extra}, headers=account.h)
    assert response.status_code == 201, response.text
    deck = response.json()
    for i in range(cards):
        r = client.post(
            f"/api/decks/{deck['id']}/cards",
            json={"front": f"Вопрос {i}: $x^{i}$", "back": f"Ответ {i}"},
            headers=account.h,
        )
        assert r.status_code == 201, r.text
    return deck
