"""StudyService без базы: очередь, дневные лимиты, шаги обучения, отмена ответа."""
from datetime import timedelta

import pytest

from app.core.errors import Conflict
from app.core.sm2 import CardState
from app.services.study_service import StudyService
from tests.unit.fakes import (
    T0,
    FakeCardRepository,
    FakeClock,
    FakeDeckService,
    FakeStudyRepository,
    FakeUow,
    make_card,
    make_deck,
    make_user,
)

AGAIN, GOOD = 1, 4


@pytest.fixture
def env():
    """Пользователь, колода из трёх карточек и сервис с фейковыми хранилищами."""
    user = make_user()
    deck = make_deck(user)
    cards = [make_card(deck, i) for i in range(3)]
    study = FakeStudyRepository(*cards)
    clock = FakeClock()
    service = StudyService(
        FakeUow(), FakeDeckService(deck), None, FakeCardRepository(*cards), study, clock=clock, fuzz=False
    )
    return user, deck, cards, study, clock, service


def test_queue_order_learning_then_review_then_new(env):
    user, deck, cards, study, clock, service = env
    study.put(user.id, cards[0], state=CardState.REVIEW, interval_days=5, due_at=T0 - timedelta(days=1))
    study.put(user.id, cards[1], state=CardState.LEARNING, step=1, due_at=T0 + timedelta(minutes=5))

    queue = service.queue(user, deck.id)

    assert [item.state for item in queue.cards] == ["learning", "review", "new"]
    assert [item.card.id for item in queue.cards] == [cards[1].id, cards[0].id, cards[2].id]
    assert queue.learning_count == 1


def test_new_card_previews(env):
    user, deck, _, _, _, service = env
    previews = service.queue(user, deck.id).cards[0].previews
    assert previews.model_dump() == {"again": "1 мин", "hard": "6 мин", "good": "10 мин", "easy": "4 д"}


def test_good_on_new_card_brings_it_back_in_ten_minutes(env):
    user, _, cards, _, clock, service = env

    first = service.review(user, cards[0].id, GOOD)
    assert first.state == "learning"
    assert first.due_in_seconds == 600
    assert first.again is not None and first.again.previews.good == "1 д"

    clock.advance(minutes=10)
    second = service.review(user, cards[0].id, GOOD)
    assert second.state == "review"
    assert second.interval_days == 1
    assert second.due_in_seconds is None and second.again is None


def test_learning_cards_ignore_review_limit(env):
    user, deck, cards, study, _, service = env
    user.daily_review_limit = 0
    user.daily_new_limit = 0
    study.put(user.id, cards[0], state=CardState.LEARNING, due_at=T0)
    study.put(user.id, cards[1], state=CardState.REVIEW, interval_days=3, due_at=T0 - timedelta(hours=1))

    queue = service.queue(user, deck.id)

    assert [item.card.id for item in queue.cards] == [cards[0].id]  # повторение и новые — под лимитом


def test_only_review_answers_use_the_daily_limit(env):
    user, deck, cards, study, _, service = env
    user.daily_review_limit = 1
    service.review(user, cards[0].id, AGAIN)  # новая карточка — шаг обучения
    service.review(user, cards[0].id, AGAIN)
    assert service.queue(user, deck.id).reviews_left_today == 1

    study.put(user.id, cards[1], state=CardState.REVIEW, interval_days=3, due_at=T0)
    service.review(user, cards[1].id, GOOD)
    assert service.queue(user, deck.id).reviews_left_today == 0


def test_undo_makes_new_card_new_again(env):
    user, deck, cards, study, _, service = env
    service.review(user, cards[0].id, GOOD)

    restored = service.undo_last(user)

    assert restored.state == "new"
    assert study.get_progress(user.id, cards[0].id) is None
    assert study.logs == []
    assert service.queue(user, deck.id).new_left_today == user.daily_new_limit
    with pytest.raises(Conflict):
        service.undo_last(user)


def test_undo_restores_review_card(env):
    user, _, cards, study, _, service = env
    reviewed_at = T0 - timedelta(days=8)
    study.put(
        user.id, cards[0], state=CardState.REVIEW, interval_days=8, ease=2.5, repetitions=3,
        due_at=T0, last_reviewed_at=reviewed_at,
    )
    forgotten = service.review(user, cards[0].id, AGAIN)
    assert forgotten.state == "relearning" and forgotten.interval_days == 4

    restored = service.undo_last(user)

    progress = study.get_progress(user.id, cards[0].id)
    assert restored.state == "review"
    assert (progress.interval_days, progress.ease, progress.lapses, progress.repetitions) == (8, 2.5, 0, 3)
    assert progress.last_reviewed_at == reviewed_at
