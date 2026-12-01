"""Индексы для внешних ключей и частых запросов.

PostgreSQL сам не создаёт индекс на столбец с внешним ключом. Без него удаление
«родителя» (пользователя, колоды, карточки) просматривает всю дочернюю таблицу,
чтобы обнулить ссылки (ON DELETE SET NULL). Здесь индексы добавлены всем таким столбцам,
а ещё — запросам, которые выполняются постоянно:
- каталог: только публичные нескрытые колоды, свежие первыми (частичный индекс);
- журнал модерации — по дате; история квизов — по пользователю и дате завершения;
- личные сообщения (спринт 6) — по получателю и дате.

Сгенерирована `alembic revision --autogenerate` и вычитана вручную.

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-17
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0003'
down_revision: str | None = '0002'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(op.f('ix_chat_messages_deleted_by'), 'chat_messages', ['deleted_by'], unique=False)
    op.create_index('ix_chat_messages_recipient_created', 'chat_messages', ['recipient_id', 'created_at'], unique=False)
    op.create_index(op.f('ix_chat_messages_sender_id'), 'chat_messages', ['sender_id'], unique=False)
    op.create_index('ix_decks_catalog', 'decks', ['updated_at'], unique=False, postgresql_where=sa.text("visibility = 'public' AND NOT is_hidden"))
    op.create_index(op.f('ix_decks_source_deck_id'), 'decks', ['source_deck_id'], unique=False)
    op.create_index(op.f('ix_group_decks_added_by'), 'group_decks', ['added_by'], unique=False)
    op.create_index(op.f('ix_moderation_actions_admin_id'), 'moderation_actions', ['admin_id'], unique=False)
    op.create_index('ix_moderation_actions_created', 'moderation_actions', ['created_at'], unique=False)
    op.create_index(op.f('ix_moderation_actions_target_user_id'), 'moderation_actions', ['target_user_id'], unique=False)
    op.create_index('ix_quiz_attempts_user_finished', 'quiz_attempts', ['user_id', 'finished_at'], unique=False)
    op.create_index(op.f('ix_quiz_items_card_id'), 'quiz_items', ['card_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_quiz_items_card_id'), table_name='quiz_items')
    op.drop_index('ix_quiz_attempts_user_finished', table_name='quiz_attempts')
    op.drop_index(op.f('ix_moderation_actions_target_user_id'), table_name='moderation_actions')
    op.drop_index('ix_moderation_actions_created', table_name='moderation_actions')
    op.drop_index(op.f('ix_moderation_actions_admin_id'), table_name='moderation_actions')
    op.drop_index(op.f('ix_group_decks_added_by'), table_name='group_decks')
    op.drop_index(op.f('ix_decks_source_deck_id'), table_name='decks')
    op.drop_index('ix_decks_catalog', table_name='decks', postgresql_where=sa.text("visibility = 'public' AND NOT is_hidden"))
    op.drop_index(op.f('ix_chat_messages_sender_id'), table_name='chat_messages')
    op.drop_index('ix_chat_messages_recipient_created', table_name='chat_messages')
    op.drop_index(op.f('ix_chat_messages_deleted_by'), table_name='chat_messages')
