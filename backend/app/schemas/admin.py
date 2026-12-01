import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import UserBrief


class AdminStats(BaseModel):
    users_total: int
    users_active: int
    users_blocked: int
    users_new_7d: int
    decks_total: int
    decks_public: int
    decks_hidden: int
    cards_total: int
    groups_total: int
    messages_total: int
    messages_24h: int
    reviews_24h: int
    online_users: int
    ws_connections: int


class DeckModerationIn(BaseModel):
    is_hidden: bool
    reason: str = Field(default="", max_length=500)


class ModerationActionOut(BaseModel):
    id: uuid.UUID
    action: str
    admin: UserBrief | None
    target_label: str
    reason: str
    created_at: datetime
