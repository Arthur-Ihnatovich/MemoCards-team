"""Соревнования в группе (use case 2.7): комната по REST, игра по WebSocket, итоги и рейтинг."""
import pytest

from tests.integration.conftest import create_deck, register
from tests.integration.test_api_groups import receive_until

pytestmark = pytest.mark.integration


def right_option(question: dict) -> int:
    """Карточки из create_deck: «Вопрос 3: $x^3$» → «Ответ 3». Ищем этот ответ среди вариантов."""
    number = question["prompt"].split(":")[0].removeprefix("Вопрос ")
    return question["options"].index(f"Ответ {number}")


def make_group(client, host, *members) -> dict:
    group = client.post("/api/groups", json={"name": "Матан", "subject": ""}, headers=host.h).json()
    for person in members:
        joined = client.post("/api/groups/join", json={"code": group["invite_code"]}, headers=person.h)
        assert joined.status_code == 200, joined.text
    return group


def test_contest_over_websocket(client):
    host = register(client, "host@example.com", "Марьяна")
    guest = register(client, "guest@example.com", "Кирилл")
    stranger = register(client, "stranger@example.com", "Гость")
    group = make_group(client, host, guest)
    deck = create_deck(client, host, cards=5)

    created = client.post(
        f"/api/groups/{group['id']}/rooms",
        json={"deck_id": deck["id"], "question_count": 3, "seconds_per_question": 5},
        headers=host.h,
    )
    assert created.status_code == 201, created.text
    room = created.json()
    channel = f"room:{room['id']}"
    assert client.get(f"/api/rooms/{room['id']}", headers=stranger.h).status_code == 404

    # одному начать нельзя; ошибка приходит на языке интерфейса
    alone = client.post(f"/api/rooms/{room['id']}/start", headers={**host.h, "Accept-Language": "en"})
    assert alone.status_code == 409
    error = alone.json()["error"]
    assert (error["code"], error["message"]) == ("not_enough_players", "At least 2 players are needed")

    with client.websocket_connect(f"/ws?token={host.token}") as ws_host:
        assert channel in ws_host.receive_json()["payload"]["channels"]  # организатор уже в комнате
        assert client.post(f"/api/rooms/{room['id']}/join", headers=guest.h).status_code == 200
        assert len(receive_until(ws_host, "room_updated")["payload"]["room"]["players"]) == 2

        with client.websocket_connect(f"/ws?token={guest.token}") as ws_guest, \
                client.websocket_connect(f"/ws?token={stranger.token}") as ws_stranger:
            assert channel in ws_guest.receive_json()["payload"]["channels"]
            ws_stranger.receive_json()
            ws_stranger.send_json({"type": "room_answer", "channel": channel, "payload": {"round": 0, "option": 0}})
            assert ws_stranger.receive_json()["payload"]["code"] == "forbidden"

            ws_guest.send_json({"type": "room_sync", "channel": channel})
            assert receive_until(ws_guest, "room_state")["payload"] == {"phase": "idle"}

            assert client.post(f"/api/rooms/{room['id']}/start", headers=guest.h).status_code == 403
            started = client.post(f"/api/rooms/{room['id']}/start", headers=host.h)
            assert started.status_code == 200 and started.json()["status"] == "running"
            assert client.post(f"/api/rooms/{room['id']}/join", headers=stranger.h).status_code == 404

            for index in range(3):
                question = receive_until(ws_host, "room_question")["payload"]
                assert receive_until(ws_guest, "room_question")["payload"] == question
                assert question["round"] == index and "correct_index" not in question
                right = right_option(question)
                ws_host.send_json({"type": "room_answer", "channel": channel, "payload": {"round": index, "option": right}})
                wrong = (right + 1) % 4
                ws_guest.send_json({"type": "room_answer", "channel": channel, "payload": {"round": index, "option": wrong}})
                result = receive_until(ws_guest, "room_round_result")["payload"]
                assert result["correct_index"] == right and result["gained"][guest.id] == 0
                assert result["gained"][host.id] >= 500
                receive_until(ws_host, "room_round_result")

            finished = receive_until(ws_host, "room_finished", limit=20)["payload"]["room"]
            assert finished["status"] == "finished"
            assert [(p["user"]["display_name"], p["place"], p["correct_count"]) for p in finished["players"]] == [
                ("Марьяна", 1, 3),
                ("Кирилл", 2, 0),
            ]

    board = client.get(f"/api/groups/{group['id']}/leaderboard", headers=guest.h).json()
    assert [(row["user"]["display_name"], row["wins"], row["games"]) for row in board] == [("Марьяна", 1, 1), ("Кирилл", 0, 1)]
    rooms = client.get(f"/api/groups/{group['id']}/rooms", headers=guest.h).json()
    assert rooms[0]["status"] == "finished"

    chat = client.get(f"/api/groups/{group['id']}/messages", headers=guest.h).json()["items"]
    events = [m["attachment"]["event"] for m in chat if m["kind"] == "system" and m["attachment"]]
    assert "room_opened" in events and "room_finished" in events


def test_room_lobby_rules(client):
    host = register(client, "host@example.com", "Марьяна")
    guest = register(client, "guest@example.com", "Кирилл")
    group = make_group(client, host, guest)
    small = create_deck(client, host, title="Мало", cards=3)
    deck = create_deck(client, host, cards=4)

    too_small = client.post(f"/api/groups/{group['id']}/rooms", json={"deck_id": small["id"]}, headers=host.h)
    assert too_small.status_code == 409 and too_small.json()["error"]["code"] == "not_enough_cards"
    bad = client.post(
        f"/api/groups/{group['id']}/rooms", json={"deck_id": deck["id"], "seconds_per_question": 1}, headers=host.h
    )
    assert bad.status_code == 422

    room = client.post(f"/api/groups/{group['id']}/rooms", json={"deck_id": deck["id"]}, headers=host.h).json()
    assert client.post(f"/api/rooms/{room['id']}/join", headers=guest.h).status_code == 200
    assert client.post(f"/api/rooms/{room['id']}/leave", headers=guest.h).status_code == 204
    assert client.post(f"/api/rooms/{room['id']}/leave", headers=guest.h).status_code == 404
    assert client.post(f"/api/rooms/{room['id']}/leave", headers=host.h).status_code == 204
    assert client.get(f"/api/rooms/{room['id']}", headers=guest.h).json()["status"] == "cancelled"
    # закрытая комната не показывается среди открытых
    assert client.get(f"/api/groups/{group['id']}/rooms", headers=guest.h).json() == []
