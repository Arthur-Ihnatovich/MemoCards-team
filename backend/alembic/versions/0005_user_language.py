"""Язык интерфейса пользователя (задание 7/2): ru, be или en.

От него зависят язык писем (код подтверждения почты) и язык интерфейса на других устройствах.
Ограничение language_choice Alembic сам не замечает (CHECK на существующей таблице),
поэтому оно добавлено в миграцию вручную.

Revision ID: 0005
Revises: 0004
Create Date: 2026-11-17
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0005'
down_revision: str | None = '0004'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('users', sa.Column('language', sa.String(length=2), server_default='ru', nullable=False))
    op.create_check_constraint('language_choice', 'users', "language IN ('ru', 'be', 'en')")


def downgrade() -> None:
    op.drop_constraint('language_choice', 'users', type_='check')
    op.drop_column('users', 'language')
