from datetime import datetime, timezone


def utcnow() -> datetime:
    """Текущее время в UTC. Все даты в базе хранятся с часовым поясом."""
    return datetime.now(timezone.utc)
