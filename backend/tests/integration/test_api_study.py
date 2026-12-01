"""Повторение через HTTP на настоящей базе: шаги обучения, лимиты, отмена ответа, история."""
from datetime import timedelta

import pytest
from sqlalchemy import update

from app.core.clock import utcnow
from tests.integration.conftest import create_deck, make_admin, register

pytestmark = pytest.mark.integration

AGAIN, GOOD, EASY = 1, 4, 5


def card_ids(client, account, deck) -> list[str]:
    return [c["id"] for c in client.get(f"/api/decks/{deck['id']}/cards", headers=account.h).json()]


def answer(client, account, card_id: str, quality: int) -> dict:
    response = client.post("/api/study/reviews", json={"card_id": card_id, "quality": quality}, headers=account.h)
    assert response.status_code == 200, response.text
    return response.json()


def set_progress(user_id: str, card_id: str, **values) -> None:
    """Сразу перевести карточку в нужное состояние (как будто её учили раньше)."""
    from app.db.session import SessionLocal
    from app.models import CardProgress

    with SessionLocal() as db:
        db.execute(update(CardProgress).where(CardProgress.user_id == user_id, CardProgress.card_id == card_id).values(**values))
        db.commit()


def make_learned(client, account, card_id: str, **values) -> None:
    """Ответить «Легко» (карточка выучена), а потом поправить её состояние."""
    answer(client, account, card_id, EASY)
    set_progress(account.id, card_id, **values)


def test_review_flow_summary_activity_and_stats(client):
    anna = register(client, "anna@example.com")
    deck = create_deck(client, anna, cards=5)

    queue = client.get(f"/api/study/decks/{deck['id']}/queue", headers=anna.h).json()
    assert [c["state"] for c in queue["cards"]] == ["new"] * 5
    assert queue["cards"][0]["previews"] == {"again": "1 мин", "hard": "6 мин", "good": "10 мин", "easy": "4 д"}

    # «Помню» на новой карточке — шаг обучения: вернётся через 10 минут в этой же сессии
    for item in queue["cards"]:
        first = answer(client, anna, item["card"]["id"], GOOD)
        assert first["state"] == "learning" and first["due_in_seconds"] == 600
        assert first["again"]["card"]["id"] == item["card"]["id"]

    # изучаемые карточки очередь отдаёт заранее (на 20 минут вперёд)
    queue = client.get(f"/api/study/decks/{deck['id']}/queue", headers=anna.h).json()
    assert [c["state"] for c in queue["cards"]] == ["learning"] * 5 and queue["learning_count"] == 5

    # второе «Помню» — карточка выучена, следующий показ через день
    for item in queue["cards"]:
        second = answer(client, anna, item["card"]["id"], GOOD)
        assert (second["state"], second["interval_days"], second["due_in_seconds"]) == ("review", 1, None)

    assert client.get(f"/api/study/decks/{deck['id']}/queue", headers=anna.h).json()["cards"] == []

    summary = client.get("/api/study/summary", headers=anna.h).json()
    assert summary["reviewed_today"] == 10
    assert summary["streak"] == 1
    assert summary["accuracy_30d"] == 1.0

    activity = client.get("/api/study/activity", params={"days": 30}, headers=anna.h).json()
    assert len(activity["days"]) == 30
    assert activity["days"][-1]["count"] == 10 and activity["total"] == 10

    stats = client.get(f"/api/decks/{deck['id']}/stats", headers=anna.h).json()
    assert (stats["new"], stats["learning"], stats["mastered"]) == (0, 0, 5)
    assert stats["forecast"][1]["count"] == 5  # завтра
    assert len(stats["forecast"]) == 7


def test_easy_graduates_in_four_days(client):
    anna = register(client, "anna@example.com")
    deck = create_deck(client, anna, cards=1)
    result = answer(client, anna, card_ids(client, anna, deck)[0], EASY)
    assert (result["state"], result["interval_days"]) == ("review", 4)


def test_lapse_halves_interval_and_relearns(client):
    anna = register(client, "anna@example.com")
    deck = create_deck(client, anna, cards=1)
    card = card_ids(client, anna, deck)[0]
    make_learned(client, anna, card, interval_days=10, ease=2.5, due_at=utcnow())

    result = answer(client, anna, card, AGAIN)

    assert (result["state"], result["interval_days"], result["ease"], result["lapses"]) == ("relearning", 5, 2.3, 1)
    assert result["due_in_seconds"] == 600


def test_due_today_is_the_same_everywhere(client):
    anna = register(client, "anna@example.com")
    deck = create_deck(client, anna, cards=1)
    card = card_ids(client, anna, deck)[0]
    # срок наступит позже сегодня — карточка уже считается «к повторению сегодня»
    make_learned(client, anna, card, interval_days=3, due_at=utcnow() + timedelta(seconds=30))

    summary = client.get("/api/study/summary", headers=anna.h).json()
    mine = client.get("/api/decks", headers=anna.h).json()
    stats = client.get(f"/api/decks/{deck['id']}/stats", headers=anna.h).json()
    queue = client.get(f"/api/study/decks/{deck['id']}/queue", headers=anna.h).json()

    assert summary["decks"][0]["due_count"] == 1
    assert mine[0]["due_count"] == 1
    assert stats["due_today"] == 1
    assert queue["due_count"] == 1 and [c["state"] for c in queue["cards"]] == ["review"]


def test_learning_cards_are_not_limited(client):
    anna = register(client, "anna@example.com")
    deck = create_deck(client, anna, cards=2)
    first, second = card_ids(client, anna, deck)
    answer(client, anna, first, GOOD)  # шаг обучения
    make_learned(client, anna, second, interval_days=3, due_at=utcnow() - timedelta(hours=1))
    client.patch("/api/users/me", json={"daily_review_limit": 0}, headers=anna.h)

    queue = client.get(f"/api/study/decks/{deck['id']}/queue", headers=anna.h).json()

    assert [c["card"]["id"] for c in queue["cards"]] == [first]


def test_history_survives_card_and_deck_delete(client):
    anna = register(client, "anna@example.com")
    boris = register(client, "boris@example.com", "Борис")
    deck = create_deck(client, anna, cards=2, visibility="public")
    first, second = card_ids(client, anna, deck)
    answer(client, boris, first, GOOD)
    answer(client, boris, second, GOOD)

    # автор удаляет карточку, потом всю колоду — история Бориса остаётся
    assert client.delete(f"/api/cards/{first}", headers=anna.h).status_code == 204
    assert client.delete(f"/api/decks/{deck['id']}", headers=anna.h).status_code == 204

    activity = client.get("/api/study/activity", params={"days": 7}, headers=boris.h).json()
    assert activity["total"] == 2
    assert client.get("/api/study/summary", headers=boris.h).json()["reviewed_today"] == 2
    # отменять ответ на удалённую карточку нечего
    assert client.post("/api/study/reviews/undo", headers=boris.h).status_code == 409


def test_undo_last_review(client):
    anna = register(client, "anna@example.com")
    deck = create_deck(client, anna, cards=1)
    card = card_ids(client, anna, deck)[0]
    answer(client, anna, card, AGAIN)

    undone = client.post("/api/study/reviews/undo", headers=anna.h)

    assert undone.status_code == 200
    assert undone.json()["state"] == "new" and undone.json()["card"]["id"] == card
    assert client.get("/api/study/summary", headers=anna.h).json()["reviewed_today"] == 0
    queue = client.get(f"/api/study/decks/{deck['id']}/queue", headers=anna.h).json()
    assert queue["new_count"] == 1 and queue["new_left_today"] == 20

    again = client.post("/api/study/reviews/undo", headers=anna.h)
    assert again.status_code == 409 and again.json()["error"]["code"] == "nothing_to_undo"


def test_undo_from_two_tabs_restores_only_requested_review(client):
    user = register(client, "tabs@example.com")
    first = card_ids(client, user, create_deck(client, user, cards=1))[0]
    second = card_ids(client, user, create_deck(client, user, title="Вторая колода", cards=1))[0]
    first_review = answer(client, user, first, GOOD)["review_id"]
    second_review = answer(client, user, second, GOOD)["review_id"]
    undo = "/api/study/reviews/undo"

    other = register(client, "other@example.com")
    assert client.post(undo, params={"review_id": first_review}, headers=other.h).status_code == 409
    restored = client.post(undo, params={"review_id": first_review}, headers=user.h)
    assert restored.status_code == 200 and restored.json()["card"]["id"] == first
    assert client.post(undo, params={"review_id": first_review}, headers=user.h).status_code == 409
    assert client.get("/api/study/summary", headers=user.h).json()["reviewed_today"] == 1

    # После ещё одного ответа на ту же карточку старый снимок перезаписал бы её новый интервал.
    latest = answer(client, user, second, GOOD)["review_id"]
    conflict = client.post(undo, params={"review_id": second_review}, headers=user.h)
    assert conflict.status_code == 409 and conflict.json()["error"]["code"] == "review_changed"
    assert client.post(undo, params={"review_id": latest}, headers=user.h).json()["state"] == "learning"
    assert client.post(undo, params={"review_id": second_review}, headers=user.h).json()["state"] == "new"


def test_leech_after_eight_lapses(client):
    anna = register(client, "anna@example.com")
    deck = create_deck(client, anna, cards=1)
    card = card_ids(client, anna, deck)[0]
    make_learned(client, anna, card, interval_days=4, lapses=7, due_at=utcnow())

    result = answer(client, anna, card, AGAIN)

    assert result["is_leech"] is True and result["again"]["is_leech"] is True


def test_daily_new_limit(client):
    anna = register(client, "anna@example.com")
    client.patch("/api/users/me", json={"daily_new_limit": 2}, headers=anna.h)
    deck = create_deck(client, anna, cards=5)

    queue = client.get(f"/api/study/decks/{deck['id']}/queue", headers=anna.h).json()
    assert len(queue["cards"]) == 2
    assert queue["new_left_today"] == 2


def test_summary_lists_own_decks_and_respects_limits(client):
    anna = register(client, "anna@example.com")
    client.patch("/api/users/me", json={"daily_new_limit": 2}, headers=anna.h)
    big = create_deck(client, anna, title="Алгебра", cards=5)
    empty = create_deck(client, anna, title="Пустая")

    summary = client.get("/api/study/summary", headers=anna.h).json()
    rows = {row["deck"]["id"]: row for row in summary["decks"]}
    # как в Anki: в строке колоды не больше новых, чем разрешает дневной лимит
    assert rows[big["id"]]["new_count"] == 2
    assert summary["new_today"] == 2
    # своя колода видна, даже когда учить в ней нечего
    assert (rows[empty["id"]]["new_count"], rows[empty["id"]]["due_count"]) == (0, 0)
    # колода, где есть что учить, стоит первой
    assert summary["decks"][0]["deck"]["id"] == big["id"]


def test_quality_is_validated(client):
    anna = register(client, "anna@example.com")
    deck = create_deck(client, anna, cards=1)
    card_id = card_ids(client, anna, deck)[0]
    response = client.post("/api/study/reviews", json={"card_id": card_id, "quality": 9}, headers=anna.h)
    assert response.status_code == 422
    assert response.json()["error"]["fields"]["quality"] == "Не больше 5"


def test_admin_card_delete_keeps_learner_history(client):
    anna = register(client, "anna@example.com")
    admin = register(client, "admin@example.com", "Админ")
    make_admin("admin@example.com")
    deck = create_deck(client, anna, cards=1)
    card = card_ids(client, anna, deck)[0]
    answer(client, anna, card, GOOD)

    assert client.delete(f"/api/admin/cards/{card}", headers=admin.h).status_code == 204
    assert client.get("/api/study/summary", headers=anna.h).json()["reviewed_today"] == 1


def test_quiz_flow(client):
    anna = register(client, "anna@example.com")
    deck = create_deck(client, anna, cards=3)

    too_small = client.post("/api/quizzes", json={"deck_id": deck["id"]}, headers=anna.h)
    assert too_small.status_code == 409
    assert too_small.json()["error"]["code"] == "not_enough_cards"

    for i in (3, 4):
        client.post(f"/api/decks/{deck['id']}/cards", json={"front": f"Вопрос {i}", "back": f"Ответ {i}"}, headers=anna.h)

    quiz = client.post("/api/quizzes", json={"deck_id": deck["id"], "size": 10}, headers=anna.h).json()
    assert quiz["total"] == 5
    assert all(len(item["options"]) == 4 and item["correct_index"] is None for item in quiz["items"])

    answers = [{"item_id": item["id"], "chosen_index": 0} for item in quiz["items"]]
    result = client.post(f"/api/quizzes/{quiz['id']}/submit", json={"answers": answers}, headers=anna.h).json()
    assert result["finished_at"] is not None
    assert result["score"] == sum(1 for item in result["items"] if item["correct_index"] == 0)

    again = client.post(f"/api/quizzes/{quiz['id']}/submit", json={"answers": answers}, headers=anna.h)
    assert again.status_code == 409

    history = client.get("/api/quizzes", headers=anna.h).json()
    assert history[0]["id"] == quiz["id"]
