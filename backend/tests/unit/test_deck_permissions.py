"""Правила доступа к колодам собраны в DeckService.can_view / can_edit."""
import pytest

from app.models import DeckVisibility, UserRole
from app.services.deck_service import DeckService
from tests.unit.fakes import make_deck, make_user

OWNER = make_user("owner@example.com", "Автор")
STRANGER = make_user("stranger@example.com", "Гость")
ADMIN = make_user("admin@example.com", "Админ", role=UserRole.ADMIN)

PRIVATE, PUBLIC = DeckVisibility.PRIVATE, DeckVisibility.PUBLIC


@pytest.mark.parametrize(
    "user, visibility, hidden, shared, expected",
    [
        (OWNER, PRIVATE, False, False, True),     # автор видит свою приватную колоду
        (STRANGER, PRIVATE, False, False, False),  # чужую приватную — нет
        (STRANGER, PRIVATE, False, True, True),    # …если ей не поделились в общей группе
        (STRANGER, PUBLIC, False, False, True),    # публичную видят все
        (STRANGER, PUBLIC, True, False, False),    # скрытую модератором — нет
        (STRANGER, PUBLIC, True, True, False),     # даже через группу
        (OWNER, PUBLIC, True, False, True),        # автор видит свою скрытую
        (ADMIN, PRIVATE, True, False, True),       # администратор видит всё
    ],
)
def test_can_view(user, visibility, hidden, shared, expected):
    deck = make_deck(OWNER, visibility, hidden)
    assert DeckService.can_view(user, deck, shared_with_user=shared) is expected


@pytest.mark.parametrize("user, expected", [(OWNER, True), (STRANGER, False), (ADMIN, False)])
def test_only_owner_can_edit(user, expected):
    assert DeckService.can_edit(user, make_deck(OWNER, PUBLIC)) is expected
