"""Учебные группы и чат по WebSocket (задание 5/2: рассылка участникам онлайн)."""
import pytest
from starlette.websockets import WebSocketDisconnect

from tests.integration.conftest import create_deck, register

pytestmark = pytest.mark.integration


def receive_until(ws, event_type: str, limit: int = 10) -> dict:
    """Читать события, пока не придёт нужный тип (остальные пропускаем)."""
    for _ in range(limit):
        event = ws.receive_json()
        if event["type"] == event_type:
            return event
    raise AssertionError(f"Событие {event_type} не пришло")


def test_group_chat_over_websocket(client):
    owner = register(client, "owner@example.com", "Марьяна")
    member = register(client, "member@example.com", "Кирилл")
    stranger = register(client, "stranger@example.com", "Гость")

    group = client.post("/api/groups", json={"name": "ИН-3 · Матан", "subject": "Математика"}, headers=owner.h).json()
    channel = f"group:{group['id']}"

    preview = client.get(f"/api/groups/invite/{group['invite_code']}", headers=member.h).json()
    assert preview["is_member"] is False and preview["member_count"] == 1

    with client.websocket_connect(f"/ws?token={owner.token}") as ws_owner, \
            client.websocket_connect(f"/ws?token={stranger.token}") as ws_stranger:
        hello = ws_owner.receive_json()
        assert hello["type"] == "hello" and channel in hello["payload"]["channels"]
        assert ws_stranger.receive_json()["payload"]["channels"] == {}

        joined = client.post("/api/groups/join", json={"code": group["invite_code"].lower()}, headers=member.h)
        assert joined.status_code == 200
        assert receive_until(ws_owner, "member_joined")["payload"]["member"]["user"]["display_name"] == "Кирилл"
        system = receive_until(ws_owner, "message")["payload"]
        assert system["kind"] == "system" and "вступил" in system["body"]

        with client.websocket_connect(f"/ws?token={member.token}") as ws_member:
            assert channel in ws_member.receive_json()["payload"]["channels"]
            presence = receive_until(ws_owner, "presence")["payload"]
            assert presence == {"user_id": member.id, "display_name": "Кирилл", "online": True}

            ws_member.send_json({"type": "typing", "channel": channel})
            assert receive_until(ws_owner, "typing")["payload"]["display_name"] == "Кирилл"

            ws_member.send_json(
                {"type": "message", "channel": channel, "payload": {"body": r"Привет! $e^{i\pi}+1=0$", "client_id": "tmp-1"}}
            )
            to_owner = receive_until(ws_owner, "message")["payload"]
            to_member = receive_until(ws_member, "message")["payload"]
            assert to_owner["body"] == r"Привет! $e^{i\pi}+1=0$"
            assert to_member["client_id"] == "tmp-1"

            # посторонний не может писать в чужой канал
            ws_stranger.send_json({"type": "message", "channel": channel, "payload": {"body": "спам"}})
            assert ws_stranger.receive_json()["payload"]["code"] == "forbidden"

            # непрочитанное у владельца — 1, после отметки — 0
            mine = client.get("/api/groups", headers=owner.h).json()
            assert mine[0]["unread_count"] == 1 and mine[0]["online_count"] == 2
            client.post(f"/api/groups/{group['id']}/read", headers=owner.h)
            assert client.get("/api/groups", headers=owner.h).json()[0]["unread_count"] == 0

            # владелец удаляет сообщение — событие получают все
            client.delete(f"/api/messages/{to_owner['id']}", headers=owner.h)
            assert receive_until(ws_member, "message_deleted")["payload"]["id"] == to_owner["id"]

        offline = receive_until(ws_owner, "presence")["payload"]
        assert offline["online"] is False

    history = client.get(f"/api/groups/{group['id']}/messages", headers=owner.h).json()
    texts = [(m["kind"], m["deleted"]) for m in history["items"]]
    assert ("text", True) in texts  # удалённое сообщение осталось «заглушкой»


def test_websocket_rejects_bad_token(client):
    with client.websocket_connect("/ws?token=garbage") as ws:
        assert ws.receive_json()["payload"]["code"] == "unauthorized"
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()
        assert closed.value.code == 4401


def test_group_decks_and_membership_rules(client):
    owner = register(client, "owner@example.com", "Марьяна")
    member = register(client, "member@example.com", "Кирилл")
    stranger = register(client, "stranger@example.com", "Гость")
    group = client.post("/api/groups", json={"name": "Матан"}, headers=owner.h).json()
    client.post("/api/groups/join", json={"code": group["invite_code"]}, headers=member.h)

    deck = create_deck(client, member, title="Ряды Тейлора", cards=4)
    assert client.get(f"/api/decks/{deck['id']}", headers=owner.h).status_code == 404  # пока не поделились

    shared = client.post(f"/api/groups/{group['id']}/decks", json={"deck_id": deck["id"]}, headers=member.h)
    assert shared.status_code == 201
    assert client.get(f"/api/decks/{deck['id']}", headers=owner.h).status_code == 200  # теперь видна группе
    assert client.get(f"/api/decks/{deck['id']}", headers=stranger.h).status_code == 404

    queue = client.get(f"/api/study/decks/{deck['id']}/queue", headers=owner.h).json()
    assert len(queue["cards"]) == 4  # колоду группы можно учить, не копируя

    assert client.get(f"/api/groups/{group['id']}", headers=stranger.h).status_code == 404
    assert client.post(f"/api/groups/{group['id']}/leave", headers=owner.h).json()["error"]["code"] == "owner_cannot_leave"

    client.post(f"/api/groups/{group['id']}/leave", headers=member.h)
    detail = client.get(f"/api/groups/{group['id']}", headers=owner.h).json()
    assert detail["decks"] == []  # ушедший забрал свою колоду
    assert len(detail["members"]) == 1


def test_rate_limit_on_messages(client):
    owner = register(client, "owner@example.com", "Марьяна")
    group = client.post("/api/groups", json={"name": "Флуд"}, headers=owner.h).json()
    codes = [
        client.post(f"/api/groups/{group['id']}/messages", json={"body": f"сообщение {i}"}, headers=owner.h).status_code
        for i in range(7)
    ]
    assert codes[:5] == [201] * 5
    assert 429 in codes[5:]


def test_chat_history_cursor_keeps_messages_with_equal_time(client):
    from datetime import datetime, timezone

    from app.db.session import SessionLocal
    from app.models import ChatMessage

    owner = register(client, "owner@example.com", "Марьяна")
    group = client.post("/api/groups", json={"name": "Матан"}, headers=owner.h).json()
    for i in range(3):
        client.post(f"/api/groups/{group['id']}/messages", json={"body": f"сообщение {i}"}, headers=owner.h)
    # все три сообщения — в одну и ту же микросекунду (так бывает при одновременной отправке)
    same_time = datetime(2026, 11, 17, 12, 0, tzinfo=timezone.utc)
    with SessionLocal() as db:
        db.query(ChatMessage).filter(ChatMessage.group_id == group["id"]).update({"created_at": same_time})
        db.commit()

    seen = []
    page = client.get(f"/api/groups/{group['id']}/messages", params={"limit": 1}, headers=owner.h).json()
    seen += page["items"]
    while page["has_more"]:
        first = page["items"][0]
        params = {"limit": 1, "before": first["created_at"], "before_id": first["id"]}
        page = client.get(f"/api/groups/{group['id']}/messages", params=params, headers=owner.h).json()
        seen += page["items"]
    texts = sorted(m["body"] for m in seen if m["kind"] == "text")
    assert texts == ["сообщение 0", "сообщение 1", "сообщение 2"]
