"""Спринт 6: подтверждение email, загруженные файлы, прочтение личных сообщений.

- `users.email_verified_at` — когда человек подтвердил почту (задание 6/3). Аккаунты, которые
  уже были в базе до этой миграции, считаются подтверждёнными: иначе после обновления
  все старые пользователи оказались бы заблокированы до ввода кода.
- `email_codes` — коды и токены подтверждения почты (хранятся только их хеши).
- `uploads` — сведения о загруженных файлах: аватарки и вложения чата (сами файлы — на диске).
- `chat_messages.read_at` — когда получатель прочитал личное сообщение (задание 6/4) и частичный
  индекс по непрочитанным личным сообщениям для счётчиков.

Сгенерирована `alembic revision --autogenerate` и вычитана вручную.

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-17
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0004'
down_revision: str | None = '0003'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('email_codes',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('purpose', sa.Enum('verify', 'change', name='email_code_purpose', native_enum=False, create_constraint=True, length=16), nullable=False),
    sa.Column('email', sa.String(length=255), nullable=False),
    sa.Column('code_hash', sa.String(length=64), nullable=False),
    sa.Column('token_hash', sa.String(length=64), nullable=False),
    sa.Column('attempts', sa.SmallInteger(), server_default='0', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('used_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_email_codes_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_email_codes')),
    sa.UniqueConstraint('token_hash', name=op.f('uq_email_codes_token_hash'))
    )
    op.create_index(op.f('ix_email_codes_user_id'), 'email_codes', ['user_id'], unique=False)
    op.create_table('uploads',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('owner_id', sa.Uuid(), nullable=True),
    sa.Column('kind', sa.Enum('image', 'file', 'avatar', name='upload_kind', native_enum=False, create_constraint=True, length=16), nullable=False),
    sa.Column('mime', sa.String(length=100), nullable=False),
    sa.Column('size_bytes', sa.Integer(), nullable=False),
    sa.Column('original_name', sa.String(length=255), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['owner_id'], ['users.id'], name=op.f('fk_uploads_owner_id_users'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_uploads'))
    )
    op.create_index(op.f('ix_uploads_owner_id'), 'uploads', ['owner_id'], unique=False)
    op.add_column('chat_messages', sa.Column('read_at', sa.DateTime(timezone=True), nullable=True))
    op.create_index('ix_chat_messages_unread_direct', 'chat_messages', ['recipient_id', 'sender_id'], unique=False, postgresql_where=sa.text('read_at IS NULL AND recipient_id IS NOT NULL'))
    op.add_column('users', sa.Column('email_verified_at', sa.DateTime(timezone=True), nullable=True))
    # перенос данных: у существующих аккаунтов почта считается подтверждённой с момента регистрации
    op.execute("UPDATE users SET email_verified_at = created_at")


def downgrade() -> None:
    op.drop_column('users', 'email_verified_at')
    op.drop_index('ix_chat_messages_unread_direct', table_name='chat_messages', postgresql_where=sa.text('read_at IS NULL AND recipient_id IS NOT NULL'))
    op.drop_column('chat_messages', 'read_at')
    op.drop_index(op.f('ix_uploads_owner_id'), table_name='uploads')
    op.drop_table('uploads')
    op.drop_index(op.f('ix_email_codes_user_id'), table_name='email_codes')
    op.drop_table('email_codes')
