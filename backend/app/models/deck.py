import uuid
from enum import StrEnum

from sqlalchemy import Column, Computed, ForeignKey, Index, String, Table, Text, false, text
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CreatedAtMixin, TimestampMixin, str_enum
from app.models.user import User


class DeckVisibility(StrEnum):
    PRIVATE = "private"
    PUBLIC = "public"


deck_tags = Table(
    "deck_tags",
    Base.metadata,
    Column("deck_id", ForeignKey("decks.id", ondelete="CASCADE"), primary_key=True),
    Column("tag_id", ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True, index=True),
)


class Tag(Base):
    __tablename__ = "tags"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(40), unique=True)


class Deck(TimestampMixin, Base):
    __tablename__ = "decks"
    __table_args__ = (
        # триграммный индекс ускоряет поиск по названию (ILIKE '%…%') в каталоге
        Index("ix_decks_title_trgm", "title", postgresql_using="gin", postgresql_ops={"title": "gin_trgm_ops"}),
        # каталог показывает только публичные и не скрытые колоды, свежие первыми —
        # частичный индекс хранит только такие строки, уже упорядоченные по дате
        Index(
            "ix_decks_catalog",
            "updated_at",
            postgresql_where=text("visibility = 'public' AND NOT is_hidden"),
        ),
        # полнотекстовый поиск (задание 7/3): GIN-индекс по «словам» колоды
        Index("ix_decks_search", "search_vector", postgresql_using="gin"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    visibility: Mapped[DeckVisibility] = mapped_column(
        str_enum(DeckVisibility, "deck_visibility"),
        default=DeckVisibility.PRIVATE,
        server_default=DeckVisibility.PRIVATE.value,
    )
    # колоду скрыл модератор: в каталоге и группах её не видно
    is_hidden: Mapped[bool] = mapped_column(default=False, server_default=false())
    # если колода скопирована из каталога — откуда
    source_deck_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("decks.id", ondelete="SET NULL"), index=True)
    # Слова колоды для полнотекстового поиска. Столбец вычисляет сама PostgreSQL (GENERATED ... STORED):
    # to_tsvector('russian', …) приводит слова к основе («производные» → «производн»), название весит
    # больше описания (A и B). deferred — обычные запросы этот столбец не читают.
    search_vector: Mapped[str | None] = mapped_column(
        TSVECTOR,
        Computed(
            "setweight(to_tsvector('russian'::regconfig, coalesce(title, '')), 'A') || "
            "setweight(to_tsvector('russian'::regconfig, coalesce(description, '')), 'B')",
            persisted=True,
        ),
        deferred=True,
    )

    owner: Mapped[User] = relationship(lazy="joined", innerjoin=True)
    tags: Mapped[list[Tag]] = relationship(secondary=deck_tags, lazy="selectin", order_by=Tag.name)
    cards: Mapped[list["Card"]] = relationship(
        back_populates="deck", cascade="all, delete-orphan", passive_deletes=True, lazy="raise"
    )

    @property
    def is_public(self) -> bool:
        return self.visibility == DeckVisibility.PUBLIC

    @property
    def tag_names(self) -> list[str]:
        return [tag.name for tag in self.tags]


class Card(TimestampMixin, Base):
    __tablename__ = "cards"
    __table_args__ = (
        Index("ix_cards_deck_position", "deck_id", "position"),
        Index("ix_cards_search", "search_vector", postgresql_using="gin"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    deck_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("decks.id", ondelete="CASCADE"))
    # Markdown с формулами: $…$ — в строке, $$…$$ — отдельной строкой.
    # Формулы рендерит браузер (KaTeX), сервер хранит исходный текст.
    front: Mapped[str] = mapped_column(Text)
    back: Mapped[str] = mapped_column(Text)
    position: Mapped[int] = mapped_column(default=0, server_default="0")
    # слова вопроса и ответа для полнотекстового поиска (вычисляет PostgreSQL)
    search_vector: Mapped[str | None] = mapped_column(
        TSVECTOR,
        Computed("to_tsvector('russian'::regconfig, coalesce(front, '') || ' ' || coalesce(back, ''))", persisted=True),
        deferred=True,
    )

    deck: Mapped[Deck] = relationship(back_populates="cards", lazy="joined", innerjoin=True)


__all__ = ["Card", "CreatedAtMixin", "Deck", "DeckVisibility", "Tag", "deck_tags"]
