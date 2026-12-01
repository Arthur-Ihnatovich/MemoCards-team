"""Модульные тесты UserService (задание 4/1): без базы данных, на фейках."""
import pytest

from app.core.errors import Conflict, ValidationFailed
from app.core.security import verify_password
from app.schemas.user import ProfileUpdate, RegisterIn
from app.services.user_service import UserService, display_name_problem, password_problem
from tests.unit.fakes import FakeClock, FakeUow, FakeUserRepository, make_user


@pytest.fixture
def uow():
    return FakeUow()


@pytest.fixture
def repo():
    return FakeUserRepository()


@pytest.fixture
def service(uow, repo):
    return UserService(uow, repo, clock=FakeClock())


def register_data(email="Anna@Example.com", password="correct-horse-1", name="  Анна  "):
    return RegisterIn(email=email, password=password, display_name=name)


class TestRegister:
    def test_creates_user_with_normalized_fields(self, service, repo, uow):
        user = service.register(register_data())

        assert user.email == "anna@example.com"  # почта приводится к нижнему регистру
        assert user.display_name == "Анна"        # пробелы по краям обрезаны
        assert repo.get_by_email("anna@example.com") is user
        assert uow.commits == 1

    def test_password_is_hashed(self, service):
        user = service.register(register_data(password="correct-horse-1"))

        assert user.password_hash != "correct-horse-1"
        assert verify_password("correct-horse-1", user.password_hash)

    @pytest.mark.parametrize("existing", ["anna@example.com", "ANNA@example.com".lower()])
    def test_duplicate_email_is_rejected_case_insensitive(self, service, repo, existing):
        repo.add(make_user(email=existing))

        with pytest.raises(Conflict) as error:
            service.register(register_data(email="ANNA@EXAMPLE.COM"))

        assert error.value.code == "email_taken"
        assert "email" in error.value.fields

    @pytest.mark.parametrize(
        "password, expected",
        [
            ("onlyletters", "букву и одну цифру"),
            ("1234567890", "букву и одну цифру"),
            ("password1", "Слишком простой"),
            ("anna2026x", None),
        ],
    )
    def test_password_rules(self, service, password, expected):
        if expected is None:
            assert service.register(register_data(password=password)).id is not None
            return
        with pytest.raises(ValidationFailed) as error:
            service.register(register_data(password=password))
        assert expected in error.value.fields["password"]

    @pytest.mark.parametrize("name", ["12345", "!!!", "-_-"])
    def test_display_name_must_contain_letters(self, service, name):
        with pytest.raises(ValidationFailed) as error:
            service.register(register_data(name=name))
        assert "display_name" in error.value.fields

    def test_nothing_saved_when_invalid(self, service, repo, uow):
        with pytest.raises(ValidationFailed):
            service.register(register_data(password="onlyletters"))
        assert repo.items == {}
        assert uow.commits == 0


@pytest.mark.parametrize(
    "password, email, problem",
    [
        ("short1", None, "Минимум 8"),
        ("abcdefgh", None, "цифру"),
        ("12345678", None, "букву"),
        ("qwerty123", None, "простой"),
        ("ivan2026", "ivan2026@example.com", "почты"),
        ("Ivan2026!", "ivan@example.com", None),
    ],
)
def test_password_problem(password, email, problem):
    result = password_problem(password, email)
    if problem is None:
        assert result is None
    else:
        assert problem in result


@pytest.mark.parametrize(
    "name, ok",
    [("Анна", True), ("Jo", True), ("A", False), ("x" * 61, False), ("2024", False), ("Мария-Анна", True)],
)
def test_display_name_problem(name, ok):
    assert (display_name_problem(name) is None) is ok


class TestUpdateProfile:
    def test_updates_only_given_fields(self, service, uow):
        user = make_user()
        service.update_profile(user, ProfileUpdate(daily_new_limit=5))

        assert user.daily_new_limit == 5
        assert user.display_name == "Анна"
        assert uow.commits == 1

    def test_rejects_name_without_letters(self, service):
        user = make_user()
        with pytest.raises(ValidationFailed):
            service.update_profile(user, ProfileUpdate(display_name="12345"))
        assert user.display_name == "Анна"
