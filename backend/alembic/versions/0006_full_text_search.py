"""Полнотекстовый поиск (задание 7/3).

В колоды, карточки и сообщения добавлен столбец search_vector типа tsvector — «слова» текста,
приведённые к основе словарём 'russian' («производные» → «производн»; английские слова
он тоже понимает). Столбец генерируемый (GENERATED ALWAYS ... STORED): PostgreSQL сам
пересчитывает его при каждом изменении строки, приложению ничего делать не нужно.
GIN-индекс по нему ищет совпадения без просмотра всей таблицы.

Существующие строки заполняются сами при добавлении столбца.

Сгенерирована `alembic revision --autogenerate` и вычитана вручную.

Revision ID: 0006
Revises: 0005
Create Date: 2026-11-17
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = '0006'
down_revision: str | None = '0005'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DECK = (
    "setweight(to_tsvector('russian'::regconfig, coalesce(title, '')), 'A') || "
    "setweight(to_tsvector('russian'::regconfig, coalesce(description, '')), 'B')"
)
CARD = "to_tsvector('russian'::regconfig, coalesce(front, '') || ' ' || coalesce(back, ''))"
MESSAGE = "to_tsvector('russian'::regconfig, coalesce(body, ''))"


def upgrade() -> None:
    op.add_column('cards', sa.Column('search_vector', postgresql.TSVECTOR(), sa.Computed(CARD, persisted=True), nullable=True))
    op.create_index('ix_cards_search', 'cards', ['search_vector'], unique=False, postgresql_using='gin')
    op.add_column('chat_messages', sa.Column('search_vector', postgresql.TSVECTOR(), sa.Computed(MESSAGE, persisted=True), nullable=True))
    op.create_index('ix_chat_messages_search', 'chat_messages', ['search_vector'], unique=False, postgresql_using='gin')
    op.add_column('decks', sa.Column('search_vector', postgresql.TSVECTOR(), sa.Computed(DECK, persisted=True), nullable=True))
    op.create_index('ix_decks_search', 'decks', ['search_vector'], unique=False, postgresql_using='gin')


def downgrade() -> None:
    op.drop_index('ix_decks_search', table_name='decks', postgresql_using='gin')
    op.drop_column('decks', 'search_vector')
    op.drop_index('ix_chat_messages_search', table_name='chat_messages', postgresql_using='gin')
    op.drop_column('chat_messages', 'search_vector')
    op.drop_index('ix_cards_search', table_name='cards', postgresql_using='gin')
    op.drop_column('cards', 'search_vector')
