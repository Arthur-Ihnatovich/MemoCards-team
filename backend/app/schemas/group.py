import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models import GroupRole
from app.schemas.chat import MessageOut
from app.schemas.common import ApiModel, Stripped, UserBrief
from app.schemas.deck import DeckOut


class GroupCreate(BaseModel):
    name: Stripped = Field(min_length=2, max_length=80)
    description: Stripped = Field(default="", max_length=1000)
    subject: Stripped = Field(default="", max_length=60)


class GroupUpdate(BaseModel):
    name: Stripped | None = Field(default=None, min_length=2, max_length=80)
    description: Stripped | None = Field(default=None, max_length=1000)
    subject: Stripped | None = Field(default=None, max_length=60)


class GroupMemberOut(ApiModel):
    user: UserBrief
    role: GroupRole
    joined_at: datetime
    online: bool = False


class GroupDeckOut(DeckOut):
    added_by: uuid.UUID | None
    added_at: datetime


class GroupSummary(BaseModel):
    id: uuid.UUID
    name: str
    subject: str
    description: str
    my_role: GroupRole
    member_count: int
    online_count: int
    unread_count: int
    last_message: MessageOut | None
    created_at: datetime


class GroupDetail(BaseModel):
    id: uuid.UUID
    name: str
    subject: str
    description: str
    owner: UserBrief
    invite_code: str
    my_role: GroupRole | None  # None — администратор сайта, не состоящий в группе
    members: list[GroupMemberOut]
    decks: list[GroupDeckOut]
    created_at: datetime


class GroupPreview(BaseModel):
    id: uuid.UUID
    name: str
    subject: str
    description: str
    owner: UserBrief
    member_count: int
    is_member: bool


class JoinIn(BaseModel):
    code: str = Field(min_length=4, max_length=20)


class ShareDeckIn(BaseModel):
    deck_id: uuid.UUID


class InviteCodeOut(BaseModel):
    invite_code: str
