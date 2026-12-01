import uuid

import pytest

from tests.integration.conftest import create_deck, register

pytestmark = pytest.mark.integration


def test_deck_and_cards_crud(client):
    anna = register(client, "anna@example.com")
    deck = create_deck(client, anna, tags=["Математика", "матанализ", "математика"])
    assert deck["tags"] == ["математика", "матанализ"]

    card = client.post(
        f"/api/decks/{deck['id']}/cards", json={"front": r"$\frac{d}{dx}x^2$", "back": "$2x$"}, headers=anna.h
    ).json()
    edited = client.patch(f"/api/cards/{card['id']}", json={"back": "$2x$ (правило степени)"}, headers=anna.h)
    assert edited.json()["back"] == "$2x$ (правило степени)"

    one = client.get(f"/api/cards/{card['id']}", headers=anna.h)
    assert one.status_code == 200 and one.json()["front"] == r"$\frac{d}{dx}x^2$"
    assert client.get(f"/api/cards/{uuid.uuid4()}", headers=anna.h).status_code == 404

    cards = client.get(f"/api/decks/{deck['id']}/cards", headers=anna.h).json()
    assert [c["id"] for c in cards] == [card["id"]]

    assert client.delete(f"/api/cards/{card['id']}", headers=anna.h).status_code == 204
    assert client.get(f"/api/decks/{deck['id']}/cards", headers=anna.h).json() == []


def test_import_preview_and_save(client):
    anna = register(client, "anna@example.com")
    deck = create_deck(client, anna)
    text = "# производные\n$x^2$ ; $2x$\n$\\sin x$ ; $\\cos x$\nбез разделителя"

    preview = client.post(f"/api/decks/{deck['id']}/import", json={"text": text}, headers=anna.h).json()
    assert preview["separator"] == "semicolon"
    assert len(preview["items"]) == 2 and preview["created"] == 0
    assert preview["errors"][0]["line"] == 4

    saved = client.post(
        f"/api/decks/{deck['id']}/import", json={"text": text, "dry_run": False}, headers=anna.h
    ).json()
    assert saved["created"] == 2

    mine = client.get("/api/decks", headers=anna.h).json()
    assert mine[0]["card_count"] == 2
    assert mine[0]["new_count"] == 2


def test_privacy_catalog_and_copy(client):
    anna = register(client, "anna@example.com")
    boris = register(client, "boris@example.com", "Борис")
    deck = create_deck(client, anna, title="Линейная алгебра", cards=3)

    assert client.get(f"/api/decks/{deck['id']}", headers=boris.h).status_code == 404  # чужая приватная

    client.patch(f"/api/decks/{deck['id']}", json={"visibility": "public"}, headers=anna.h)
    seen = client.get(f"/api/decks/{deck['id']}", headers=boris.h).json()
    assert seen["can_edit"] is False and seen["is_owner"] is False

    assert client.patch(f"/api/decks/{deck['id']}", json={"title": "Взлом"}, headers=boris.h).status_code == 403

    catalog = client.get("/api/decks/catalog", params={"q": "алгеб"}, headers=boris.h).json()
    assert catalog["total"] == 1 and catalog["items"][0]["owner"]["display_name"] == "Анна"

    copy = client.post(f"/api/decks/{deck['id']}/copy", headers=boris.h)
    assert copy.status_code == 201
    assert copy.json()["owner"]["id"] == boris.id
    assert copy.json()["card_count"] == 3
    assert copy.json()["visibility"] == "private"


def test_card_validation(client):
    anna = register(client, "anna@example.com")
    deck = create_deck(client, anna)
    response = client.post(f"/api/decks/{deck['id']}/cards", json={"front": "   ", "back": "ответ"}, headers=anna.h)
    assert response.status_code == 422
    assert response.json()["error"]["fields"]["front"] == "Поле не может быть пустым"


def test_reorder_cards(client):
    anna = register(client, "anna@example.com")
    deck = create_deck(client, anna, cards=3)
    ids = [c["id"] for c in client.get(f"/api/decks/{deck['id']}/cards", headers=anna.h).json()]

    response = client.put(f"/api/decks/{deck['id']}/cards/order", json={"card_ids": ids[::-1]}, headers=anna.h)
    assert response.status_code == 204
    assert [c["id"] for c in client.get(f"/api/decks/{deck['id']}/cards", headers=anna.h).json()] == ids[::-1]

    partial = client.put(f"/api/decks/{deck['id']}/cards/order", json={"card_ids": ids[:1]}, headers=anna.h)
    assert partial.status_code == 422
