"""Спринт 6 через настоящий HTTP и WebSocket: подтверждение почты, аватарка, файлы,
личные сообщения (в том числе тем, кто был офлайн) и журнал браузера."""
import json

import pytest
from starlette.websockets import WebSocketDisconnect

from tests.integration.conftest import last_code, last_link_token, make_admin, register

pytestmark = pytest.mark.integration

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 128


def receive_until(ws, event_type: str, limit: int = 10) -> dict:
    for _ in range(limit):
        event = ws.receive_json()
        if event["type"] == event_type:
            return event
    raise AssertionError(f"Событие {event_type} не пришло")


def group_of(client, owner, member) -> dict:
    group = client.post("/api/groups", json={"name": "ИН-3", "subject": "Математика"}, headers=owner.h).json()
    assert client.post("/api/groups/join", json={"code": group["invite_code"]}, headers=member.h).status_code == 200
    return group


# ---------- подтверждение почты (6/3) ----------
def test_account_is_locked_until_email_is_confirmed(client):
    anna = register(client, "anna@example.com", verify=False)
    assert anna.user["email_verified"] is False

    # всё, кроме профиля и подтверждения, закрыто
    locked = client.get("/api/decks", headers=anna.h)
    assert locked.status_code == 403 and locked.json()["error"]["code"] == "email_not_verified"
    assert client.get("/api/auth/me", headers=anna.h).status_code == 200

    # WebSocket тоже не пускает: код закрытия 4409, клиент не переподключается
    with client.websocket_connect(f"/ws?token={anna.token}") as ws:
        assert ws.receive_json()["payload"]["code"] == "email_not_verified"
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()
    assert closed.value.code == 4409

    wrong = client.post("/api/auth/verify-email", json={"code": "000000"}, headers=anna.h)
    if last_code("anna@example.com") != "000000":
        assert wrong.status_code == 422 and wrong.json()["error"]["fields"]["code"].startswith("Неверный код")

    too_soon = client.post("/api/auth/verify-email/resend", headers=anna.h)
    assert too_soon.status_code == 429 and too_soon.json()["error"]["code"] == "resend_too_soon"

    ok = client.post("/api/auth/verify-email", json={"code": last_code("anna@example.com")}, headers=anna.h)
    assert ok.status_code == 200 and ok.json()["email_verified"] is True
    assert client.get("/api/decks", headers=anna.h).status_code == 200


def test_link_from_email_confirms_without_login(client):
    register(client, "anna@example.com", verify=False)
    token = last_link_token("anna@example.com")
    result = client.post("/api/auth/verify-email/link", json={"token": token})
    assert result.status_code == 200 and result.json() == {"purpose": "verify", "email": "anna@example.com"}
    again = client.post("/api/auth/verify-email/link", json={"token": token})
    assert again.status_code == 422 and again.json()["error"]["code"] == "link_expired"


def test_change_email_in_profile(client):
    anna = register(client, "anna@example.com")
    register(client, "kirill@example.com", "Кирилл")

    taken = client.post(
        "/api/users/me/email", json={"new_email": "kirill@example.com", "password": "correct-horse-1"}, headers=anna.h
    )
    assert taken.status_code == 409 and "new_email" in taken.json()["error"]["fields"]

    sent = client.post(
        "/api/users/me/email", json={"new_email": "anna.new@example.com", "password": "correct-horse-1"}, headers=anna.h
    )
    assert sent.status_code == 200 and sent.json()["email"] == "anna.new@example.com"
    confirmed = client.post(
        "/api/users/me/email/confirm", json={"code": last_code("anna.new@example.com")}, headers=anna.h
    )
    assert confirmed.status_code == 200 and confirmed.json()["email"] == "anna.new@example.com"
    # войти теперь можно только с новой почтой
    assert client.post("/api/auth/login", json={"email": "anna@example.com", "password": "correct-horse-1"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "anna.new@example.com", "password": "correct-horse-1"}).status_code == 200


# ---------- аватарка (6/3) и файлы ----------
def test_avatar_upload_and_download(client):
    anna = register(client, "anna@example.com")
    files = {"file": ("me.png", PNG, "image/png")}
    updated = client.put("/api/users/me/avatar", files=files, headers=anna.h)
    assert updated.status_code == 200
    url = updated.json()["avatar_url"]
    assert url.startswith("/api/uploads/")

    picture = client.get(url)  # картинку браузер грузит тегом <img> — без токена
    assert picture.status_code == 200 and picture.content == PNG
    assert picture.headers["content-type"] == "image/png"
    assert picture.headers["x-content-type-options"] == "nosniff"

    fake = client.put("/api/users/me/avatar", files={"file": ("cat.png", b"<script>alert(1)</script>", "image/png")}, headers=anna.h)
    assert fake.status_code == 422 and fake.json()["error"]["code"] == "file_type_not_allowed"

    removed = client.delete("/api/users/me/avatar", headers=anna.h)
    assert removed.json()["avatar_url"] is None
    assert client.get(url).status_code == 404  # старый файл удалён


# ---------- личные сообщения (6/4) ----------
def test_direct_messages_online_offline_and_read_receipts(client):
    anna = register(client, "anna@example.com", "Анна")
    kirill = register(client, "kirill@example.com", "Кирилл")
    stranger = register(client, "stranger@example.com", "Незнакомец")
    group_of(client, anna, kirill)

    # незнакомцу (нет общей группы) писать нельзя
    refused = client.post(f"/api/dialogs/{anna.id}/messages", json={"body": "Купите курс"}, headers=stranger.h)
    assert refused.status_code == 403 and refused.json()["error"]["code"] == "cannot_write"

    # Кирилл офлайн: сообщение ждёт его в базе
    sent = client.post(f"/api/dialogs/{kirill.id}/messages", json={"body": "Привет! Ты готов к зачёту?"}, headers=anna.h)
    assert sent.status_code == 201 and sent.json()["recipient_id"] == kirill.id
    dialogs = client.get("/api/dialogs", headers=kirill.h).json()
    with_anna = next(d for d in dialogs if d["peer"]["user"]["id"] == anna.id)
    assert with_anna["unread_count"] == 1 and with_anna["last_message"]["body"] == "Привет! Ты готов к зачёту?"

    with client.websocket_connect(f"/ws?token={anna.token}") as ws_anna, \
            client.websocket_connect(f"/ws?token={kirill.token}") as ws_kirill:
        ws_anna.receive_json()
        ws_kirill.receive_json()

        # Кирилл прочитал — Анна получает «прочитано»
        assert client.post(f"/api/dialogs/{anna.id}/read", headers=kirill.h).status_code == 204
        read = receive_until(ws_anna, "direct_read")["payload"]
        assert read["reader_id"] == kirill.id

        # «печатает…» и сообщение через WebSocket
        ws_kirill.send_json({"type": "typing", "channel": f"dm:{anna.id}"})
        typing = receive_until(ws_anna, "typing")
        assert typing["channel"] == f"dm:{kirill.id}" and typing["payload"]["display_name"] == "Кирилл"

        ws_kirill.send_json({"type": "message", "channel": f"dm:{anna.id}", "payload": {"body": "Почти!", "client_id": "tmp-7"}})
        to_anna = receive_until(ws_anna, "direct_message")["payload"]
        echo = receive_until(ws_kirill, "direct_message")["payload"]
        assert to_anna["body"] == "Почти!" and echo["client_id"] == "tmp-7"

        # удалить своё личное сообщение — событие у обоих
        client.delete(f"/api/messages/{to_anna['id']}", headers=kirill.h)
        assert receive_until(ws_anna, "direct_message_deleted")["payload"]["id"] == to_anna["id"]

        # посторонний не может писать в чужую переписку через WebSocket
        with client.websocket_connect(f"/ws?token={stranger.token}") as ws_stranger:
            ws_stranger.receive_json()
            ws_stranger.send_json({"type": "message", "channel": f"dm:{anna.id}", "payload": {"body": "спам"}})
            assert receive_until(ws_stranger, "error")["payload"]["code"] == "cannot_write"

    history = client.get(f"/api/dialogs/{anna.id}/messages", headers=kirill.h).json()
    assert [m["deleted"] for m in history["items"]] == [False, True]


def test_support_contact_and_file_attachment(client):
    admin = register(client, "admin@example.com", "Поддержка")
    make_admin("admin@example.com")
    user = register(client, "user@example.com", "Артём")

    dialogs = client.get("/api/dialogs", headers=user.h).json()
    assert dialogs[0]["peer"]["is_support"] is True and dialogs[0]["peer"]["user"]["id"] == admin.id

    uploaded = client.post("/api/uploads", files={"file": ("скрин.png", PNG, "image/png")}, headers=user.h)
    assert uploaded.status_code == 201 and uploaded.json()["kind"] == "image"
    upload = uploaded.json()

    message = client.post(
        f"/api/dialogs/{admin.id}/messages",
        json={"body": "Не грузится колода, вот скриншот", "attachment": {"type": "file", "upload_id": upload["id"]}},
        headers=user.h,
    ).json()
    assert message["attachment"]["name"] == "скрин.png" and message["attachment"]["url"] == upload["url"]

    # чужой файл к своему сообщению не прикрепить
    stolen = client.post(
        f"/api/dialogs/{user.id}/messages",
        json={"body": "", "attachment": {"type": "file", "upload_id": upload["id"]}},
        headers=admin.h,
    )
    assert stolen.status_code == 422

    document = client.get(upload["url"])
    assert document.status_code == 200 and document.content == PNG


# ---------- журнал браузера (6/1) ----------
def test_client_logs_accept_text_plain_beacons(client, caplog):
    body = {
        "session": "tab-42",
        "entries": [
            {"level": "error", "message": "TypeError: deck is undefined", "url": "/decks/1", "context": {"line": 10}},
            {"level": "info", "message": "WebSocket переподключился", "url": "/today"},
        ],
    }
    # так шлёт navigator.sendBeacon при закрытии вкладки: тип text/plain, вход не нужен
    with caplog.at_level("INFO", logger="client"):
        sent = client.post("/api/logs", content=json.dumps(body), headers={"Content-Type": "text/plain"})
    assert sent.status_code == 204
    messages = [r.getMessage() for r in caplog.records if r.name == "client"]
    assert any("TypeError: deck is undefined" in m and "session=tab-42" in m for m in messages)

    broken = client.post("/api/logs", content="{not json", headers={"Content-Type": "text/plain"})
    assert broken.status_code == 422 and broken.json()["error"]["code"] == "validation_error"
