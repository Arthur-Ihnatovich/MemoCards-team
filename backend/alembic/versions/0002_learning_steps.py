"""Шаги обучения как в Anki, история ответов не стирается, число кнопок ответа.

1. card_progress: состояние карточки (new / learning / review / relearning), номер шага
   обучения и пометка «пиявка» (карточку забыли 8 раз).
   Старые записи: интервал 0 → learning (шаг 0); забытые (серия 0 при lapses > 0) → relearning;
   остальные → review.
2. review_log: история принадлежит пользователю. Раньше удаление карточки или колоды
   (ON DELETE CASCADE) стирало чужую историю ответов — менялись календарь активности и серия.
   Теперь card_id / deck_id становятся NULL (ON DELETE SET NULL), а запись остаётся.
   Новые поля: состояние до ответа, интервал до ответа, лёгкость после, время на ответ,
   снимок для «Отменить ответ». Индекс по card_id — чтобы удаление карточки не сканировало журнал.
3. users.answer_buttons — 2 («Не помню / Помню») или 4 кнопки при повторении.

Alembic autogenerate не замечает смену ondelete у внешнего ключа, поэтому ключи
пересозданы здесь вручную.

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-17
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = '0002'
down_revision: str | None = '0001'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

STATES = "state IN ('new', 'learning', 'review', 'relearning')"


def upgrade() -> None:
    # --- 1. card_progress ---
    op.add_column('card_progress', sa.Column('state', sa.String(length=16), server_default='review', nullable=False))
    op.create_check_constraint(op.f('ck_card_progress_card_state'), 'card_progress', STATES)
    op.add_column('card_progress', sa.Column('step', sa.SmallInteger(), server_default='0', nullable=False))
    op.add_column('card_progress', sa.Column('is_leech', sa.Boolean(), server_default=sa.false(), nullable=False))
    op.execute("UPDATE card_progress SET state = 'learning' WHERE interval_days = 0")
    op.execute("UPDATE card_progress SET state = 'relearning' WHERE interval_days > 0 AND repetitions = 0 AND lapses > 0")
    op.execute("UPDATE card_progress SET is_leech = true WHERE lapses >= 8")
    # дальше новые записи по умолчанию — «новая карточка»
    op.alter_column('card_progress', 'state', server_default='new')

    # --- 2. review_log ---
    op.drop_constraint('fk_review_log_card_id_cards', 'review_log', type_='foreignkey')
    op.drop_constraint('fk_review_log_deck_id_decks', 'review_log', type_='foreignkey')
    op.alter_column('review_log', 'card_id', existing_type=sa.Uuid(), nullable=True)
    op.alter_column('review_log', 'deck_id', existing_type=sa.Uuid(), nullable=True)
    op.create_foreign_key(
        op.f('fk_review_log_card_id_cards'), 'review_log', 'cards', ['card_id'], ['id'], ondelete='SET NULL'
    )
    op.create_foreign_key(
        op.f('fk_review_log_deck_id_decks'), 'review_log', 'decks', ['deck_id'], ['id'], ondelete='SET NULL'
    )
    op.create_index(op.f('ix_review_log_card_id'), 'review_log', ['card_id'], unique=False)

    op.add_column('review_log', sa.Column('state', sa.String(length=16), server_default='review', nullable=False))
    op.create_check_constraint(op.f('ck_review_log_card_state'), 'review_log', STATES)
    op.add_column('review_log', sa.Column('interval_before_days', sa.Integer(), server_default='0', nullable=False))
    op.add_column('review_log', sa.Column('ease', sa.Float(), server_default='2.5', nullable=False))
    op.add_column('review_log', sa.Column('elapsed_ms', sa.Integer(), nullable=True))
    op.create_check_constraint(op.f('ck_review_log_elapsed_ms_range'), 'review_log', 'elapsed_ms >= 0')
    op.add_column(
        'review_log',
        sa.Column('before', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=True),
    )

    # --- 3. users ---
    op.add_column('users', sa.Column('answer_buttons', sa.SmallInteger(), server_default='2', nullable=False))
    op.create_check_constraint(op.f('ck_users_answer_buttons_choice'), 'users', 'answer_buttons IN (2, 4)')


def downgrade() -> None:
    op.drop_constraint(op.f('ck_users_answer_buttons_choice'), 'users', type_='check')
    op.drop_column('users', 'answer_buttons')

    op.drop_column('review_log', 'before')
    op.drop_constraint(op.f('ck_review_log_elapsed_ms_range'), 'review_log', type_='check')
    op.drop_column('review_log', 'elapsed_ms')
    op.drop_column('review_log', 'ease')
    op.drop_column('review_log', 'interval_before_days')
    op.drop_constraint(op.f('ck_review_log_card_state'), 'review_log', type_='check')
    op.drop_column('review_log', 'state')
    op.drop_index(op.f('ix_review_log_card_id'), table_name='review_log')
    op.drop_constraint('fk_review_log_card_id_cards', 'review_log', type_='foreignkey')
    op.drop_constraint('fk_review_log_deck_id_decks', 'review_log', type_='foreignkey')
    # в старой схеме ссылки обязательны: записи без карточки или колоды удаляем
    op.execute("DELETE FROM review_log WHERE card_id IS NULL OR deck_id IS NULL")
    op.alter_column('review_log', 'card_id', existing_type=sa.Uuid(), nullable=False)
    op.alter_column('review_log', 'deck_id', existing_type=sa.Uuid(), nullable=False)
    op.create_foreign_key(
        op.f('fk_review_log_card_id_cards'), 'review_log', 'cards', ['card_id'], ['id'], ondelete='CASCADE'
    )
    op.create_foreign_key(
        op.f('fk_review_log_deck_id_decks'), 'review_log', 'decks', ['deck_id'], ['id'], ondelete='CASCADE'
    )

    op.drop_column('card_progress', 'is_leech')
    op.drop_column('card_progress', 'step')
    op.drop_constraint(op.f('ck_card_progress_card_state'), 'card_progress', type_='check')
    op.drop_column('card_progress', 'state')
