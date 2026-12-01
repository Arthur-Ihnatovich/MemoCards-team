import pytest

from tests.integration.conftest import PASSWORD, register

pytestmark = pytest.mark.integration


def test_register_login_refresh_logout(client):
    created = client.post(
        "/api/auth/register",
        json={"email": "Anna@Example.com", "password": PASSWORD, "display_name": " Анна "},
    )
    assert created.status_code == 201
    assert created.json()["user"]["email"] == "anna@example.com"
    assert created.json()["user"]["display_name"] == "Анна"

    login = client.post("/api/auth/login", json={"email": "anna@example.com", "password": PASSWORD})
    assert login.status_code == 200
    tokens = login.json()["tokens"]

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert me.json()["display_name"] == "Анна"

    rotated = client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert rotated.status_code == 200
    new_refresh = rotated.json()["refresh_token"]

    assert client.post("/api/auth/logout", json={"refresh_token": new_refresh}).status_code == 204
    after_logout = client.post("/api/auth/refresh", json={"refresh_token": new_refresh})
    assert after_logout.status_code == 401


def test_errors_are_reported_per_field(client):
    register(client, "anna@example.com")

    duplicate = client.post(
        "/api/auth/register", json={"email": "ANNA@example.com", "password": PASSWORD, "display_name": "Анна"}
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["fields"]["email"] == "Этот email уже зарегистрирован"

    weak = client.post(
        "/api/auth/register", json={"email": "boris@example.com", "password": "onlyletters", "display_name": "Борис"}
    )
    assert weak.status_code == 422
    assert "цифру" in weak.json()["error"]["fields"]["password"]

    broken = client.post("/api/auth/register", json={"email": "not-an-email", "password": "x", "display_name": ""})
    fields = broken.json()["error"]["fields"]
    assert broken.status_code == 422
    assert fields["email"] == "Некорректный адрес электронной почты"
    assert fields["password"] == "Минимум 8 символов"
    assert "display_name" in fields


def test_wrong_password(client):
    register(client, "anna@example.com")
    response = client.post("/api/auth/login", json={"email": "anna@example.com", "password": "wrong-pass-1"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_credentials"


def test_protected_endpoints_require_token(client):
    response = client.get("/api/decks")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"

    garbage = client.get("/api/decks", headers={"Authorization": "Bearer garbage"})
    assert garbage.json()["error"]["code"] == "invalid_token"


def test_swagger_form_login(client):
    register(client, "anna@example.com")
    response = client.post("/api/auth/token", data={"username": "anna@example.com", "password": PASSWORD})
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"


def test_profile_update_and_password_change(client):
    anna = register(client, "anna@example.com")
    updated = client.patch("/api/users/me", json={"display_name": "Анна К.", "daily_new_limit": 5}, headers=anna.h)
    assert updated.json()["daily_new_limit"] == 5

    bad_tz = client.patch("/api/users/me", json={"timezone": "Mars/Olympus"}, headers=anna.h)
    assert bad_tz.status_code == 422

    # кнопок ответа при повторении: 2 (по умолчанию) или 4
    assert anna.user["answer_buttons"] == 2
    assert client.patch("/api/users/me", json={"answer_buttons": 4}, headers=anna.h).json()["answer_buttons"] == 4
    assert client.patch("/api/users/me", json={"answer_buttons": 3}, headers=anna.h).status_code == 422

    changed = client.post(
        "/api/users/me/password", json={"current_password": PASSWORD, "new_password": "new-secret-2"}, headers=anna.h
    )
    assert changed.status_code == 200
    assert client.post("/api/auth/login", json={"email": "anna@example.com", "password": "new-secret-2"}).status_code == 200


def test_register_takes_browser_timezone(client):
    def register_with(email: str, timezone: str | None) -> dict:
        body = {"email": email, "password": PASSWORD, "display_name": "Анна", "timezone": timezone}
        response = client.post("/api/auth/register", json=body)
        assert response.status_code == 201, response.text
        return response.json()["user"]

    assert register_with("tokyo@example.com", "Asia/Tokyo")["timezone"] == "Asia/Tokyo"
    # неизвестный пояс не мешает регистрации — берётся пояс по умолчанию
    assert register_with("mars@example.com", "Mars/Olympus")["timezone"] == "Europe/Minsk"
    assert register_with("none@example.com", None)["timezone"] == "Europe/Minsk"


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["database"] == "ok"


def test_unknown_route_has_unified_error(client):
    response = client.get("/api/nothing-here")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_unauthorized_response_says_how_to_log_in(client):
    response = client.get("/api/auth/me")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert response.headers["x-request-id"]


def test_login_is_closed_after_many_failed_attempts(client):
    register(client, "anna@example.com")
    for _ in range(10):
        wrong = client.post("/api/auth/login", json={"email": "anna@example.com", "password": "wrong-pass-1"})
        assert wrong.status_code == 401
    closed = client.post("/api/auth/login", json={"email": "anna@example.com", "password": PASSWORD})
    assert closed.status_code == 429
    assert closed.json()["error"]["code"] == "too_many_attempts"


def test_openapi_describes_422_in_our_error_format(client):
    schema = client.get("/openapi.json").json()
    assert "HTTPValidationError" not in schema["components"]["schemas"]
    review = schema["paths"]["/api/study/reviews"]["post"]["responses"]["422"]
    assert review["content"]["application/json"]["schema"] == {"$ref": "#/components/schemas/ErrorResponse"}
