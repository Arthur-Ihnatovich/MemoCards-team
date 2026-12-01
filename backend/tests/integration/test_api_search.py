"""Полнотекстовый поиск (задание 7/3) на настоящей PostgreSQL."""
import pytest

from tests.integration.conftest import create_deck, register

pytestmark = pytest.mark.integration

START, END = "\x02", "\x03"


def search(client, account, **params) -> dict:
    response = client.get("/api/search", params=params, headers=account.h)
    assert response.status_code == 200, response.text
    return response.json()


@pytest.fixture
def world(client):
    anna = register(client, "anna@example.com", "Анна")
    kirill = register(client, "kirill@example.com", "Кирилл")
    stranger = register(client, "stranger@example.com", "Незнакомец")

    calculus = create_deck(client, anna, "Пределы и производные", description="Таблица производных", visibility="public", tags=["матан"])
    client.post(
        f"/api/decks/{calculus['id']}/cards",
        json={"front": "Производная синуса", "back": r"$\cos x$"},
        headers=anna.h,
    )
    secret = create_deck(client, kirill, "Секретные производные")  # личная колода Кирилла
    client.post(f"/api/decks/{secret['id']}/cards", json={"front": "Производная тайны", "back": "42"}, headers=kirill.h)

    group = client.post("/api/groups", json={"name": "ИН-3", "subject": "Матан"}, headers=anna.h).json()
    client.post("/api/groups/join", json={"code": group["invite_code"]}, headers=kirill.h)
    client.post(f"/api/groups/{group['id']}/messages", json={"body": "Повторяем производные к зачёту"}, headers=kirill.h)
    client.post(f"/api/dialogs/{anna.id}/messages", json={"body": "Скинь производные, пожалуйста"}, headers=kirill.h)
    return {"anna": anna, "kirill": kirill, "stranger": stranger, "calculus": calculus, "group": group}


def test_finds_word_forms_and_highlights_them(client, world):
    page = search(client, world["anna"], q="производная")
    # «производная» нашла и «производные», и «производных» (словарь russian приводит слова к основе)
    assert page["counts"] == {"deck": 1, "card": 1, "message": 2}
    deck = next(item for item in page["items"] if item["kind"] == "deck")
    assert deck["title"] == "Пределы и производные"
    assert f"{START}производные{END}" in deck["snippet"]
    # слово ищется и по началу
    assert search(client, world["anna"], q="произв")["total"] == 4


def test_only_what_you_can_open(client, world):
    # чужая личная колода и чужая переписка не находятся
    stranger = search(client, world["stranger"], q="производные")
    assert stranger["counts"] == {"deck": 1, "card": 1, "message": 0}  # только публичная колода Анны
    kirill = search(client, world["kirill"], q="тайны")
    assert kirill["counts"]["card"] == 1  # свою личную колоду автор находит
    assert search(client, world["anna"], q="тайны")["total"] == 0


def test_filters_and_sorting(client, world):
    anna = world["anna"]
    only_messages = search(client, anna, q="производные", kind="message")
    assert {item["kind"] for item in only_messages["items"]} == {"message"} and only_messages["total"] == 2
    # счётчики вкладок — по всем типам, даже когда показан один тип
    assert only_messages["counts"] == {"deck": 1, "card": 1, "message": 2}
    dm = next(item for item in only_messages["items"] if item["peer_id"])
    assert dm["peer_id"] == world["kirill"].id and dm["title"] == "Кирилл"

    by_author = search(client, anna, q="производные", author="кир")
    assert {item["author"]["display_name"] for item in by_author["items"]} == {"Кирилл"}

    by_tag = search(client, anna, q="производные", tag="матан")
    assert by_tag["counts"] == {"deck": 1, "card": 1, "message": 0}  # у сообщений тегов нет

    future = search(client, anna, q="производные", date_from="2099-01-01")
    assert future["total"] == 0

    titles = [item["title"] for item in search(client, anna, q="производные", sort="title")["items"]]
    assert titles == sorted(titles)


def test_bad_queries(client, world):
    short = client.get("/api/search", params={"q": "x"}, headers=world["anna"].h)
    assert short.status_code == 422 and short.json()["error"]["fields"]["q"] == "Минимум 2 символа"
    dates = client.get(
        "/api/search", params={"q": "производные", "date_from": "2026-12-01", "date_to": "2026-11-01"}, headers=world["anna"].h
    )
    assert dates.status_code == 422 and "date_to" in dates.json()["error"]["fields"]
    # спецсимволы tsquery не ломают запрос
    assert search(client, world["anna"], q="производные & | ! ( ) :*")["counts"]["deck"] == 1
