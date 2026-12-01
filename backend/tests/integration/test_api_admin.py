import pytest

from tests.integration.conftest import PASSWORD, create_deck, make_admin, register

pytestmark = pytest.mark.integration


def test_admin_blocks_user_and_moderates_deck(client):
    admin = register(client, "admin@example.com", "Админ")
    make_admin("admin@example.com")
    user = register(client, "user@example.com", "Борис")
    deck = create_deck(client, user, title="Спам-колода", cards=1, visibility="public")

    assert client.get("/api/admin/stats", headers=user.h).status_code == 403

    stats = client.get("/api/admin/stats", headers=admin.h).json()
    assert stats["users_total"] == 2 and stats["decks_public"] == 1

    found = client.get("/api/admin/users", params={"q": "бор"}, headers=admin.h).json()
    assert found["total"] == 1

    hidden = client.patch(
        f"/api/admin/decks/{deck['id']}", json={"is_hidden": True, "reason": "реклама"}, headers=admin.h
    )
    assert hidden.json()["is_hidden"] is True
    assert client.get("/api/decks/catalog", headers=admin.h).json()["total"] == 0

    blocked = client.patch(f"/api/admin/users/{user.id}", json={"status": "blocked"}, headers=admin.h)
    assert blocked.json()["status"] == "blocked"
    assert client.get("/api/auth/me", headers=user.h).json()["error"]["code"] == "account_blocked"
    relogin = client.post("/api/auth/login", json={"email": "user@example.com", "password": PASSWORD})
    assert relogin.status_code == 403

    self_block = client.patch(f"/api/admin/users/{admin.id}", json={"status": "blocked"}, headers=admin.h)
    assert self_block.status_code == 409

    journal = client.get("/api/admin/actions", headers=admin.h).json()
    assert [a["action"] for a in journal["items"]] == ["block_user", "hide_deck"]
    assert journal["total"] == 2
    second_page = client.get("/api/admin/actions", params={"page": 2, "size": 1}, headers=admin.h).json()
    assert [a["action"] for a in second_page["items"]] == ["hide_deck"]
