"""Соревновательные комнаты (use case 2.7).

rooms — комната внутри учебной группы: колода, настройки, статус, вопросы (появляются при старте);
room_players — кто играл и с каким итогом (очки, верные ответы, место). Из room_players
считается рейтинг группы.

Сгенерирована `alembic revision --autogenerate` и вычитана вручную.

Revision ID: 0007
Revises: 0006
Create Date: 2026-11-18
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = '0007'
down_revision: str | None = '0006'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('rooms',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('group_id', sa.Uuid(), nullable=False),
    sa.Column('deck_id', sa.Uuid(), nullable=True),
    sa.Column('deck_title', sa.String(length=120), nullable=False),
    sa.Column('host_id', sa.Uuid(), nullable=True),
    sa.Column('status', sa.Enum('waiting', 'running', 'finished', 'cancelled', name='room_status', native_enum=False, create_constraint=True, length=16), server_default='waiting', nullable=False),
    sa.Column('question_count', sa.SmallInteger(), server_default='10', nullable=False),
    sa.Column('seconds_per_question', sa.SmallInteger(), server_default='15', nullable=False),
    sa.Column('questions', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=True),
    sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('question_count BETWEEN 3 AND 20', name=op.f('ck_rooms_question_count_range')),
    sa.CheckConstraint('seconds_per_question BETWEEN 5 AND 60', name=op.f('ck_rooms_seconds_range')),
    sa.ForeignKeyConstraint(['deck_id'], ['decks.id'], name=op.f('fk_rooms_deck_id_decks'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['group_id'], ['study_groups.id'], name=op.f('fk_rooms_group_id_study_groups'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['host_id'], ['users.id'], name=op.f('fk_rooms_host_id_users'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_rooms'))
    )
    op.create_index(op.f('ix_rooms_deck_id'), 'rooms', ['deck_id'], unique=False)
    op.create_index(op.f('ix_rooms_group_id'), 'rooms', ['group_id'], unique=False)
    op.create_index(op.f('ix_rooms_host_id'), 'rooms', ['host_id'], unique=False)
    op.create_table('room_players',
    sa.Column('room_id', sa.Uuid(), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('joined_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('score', sa.Integer(), server_default='0', nullable=False),
    sa.Column('correct_count', sa.SmallInteger(), server_default='0', nullable=False),
    sa.Column('place', sa.SmallInteger(), nullable=True),
    sa.ForeignKeyConstraint(['room_id'], ['rooms.id'], name=op.f('fk_room_players_room_id_rooms'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_room_players_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('room_id', 'user_id', name=op.f('pk_room_players'))
    )
    op.create_index(op.f('ix_room_players_user_id'), 'room_players', ['user_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_room_players_user_id'), table_name='room_players')
    op.drop_table('room_players')
    op.drop_index(op.f('ix_rooms_host_id'), table_name='rooms')
    op.drop_index(op.f('ix_rooms_group_id'), table_name='rooms')
    op.drop_index(op.f('ix_rooms_deck_id'), table_name='rooms')
    op.drop_table('rooms')
