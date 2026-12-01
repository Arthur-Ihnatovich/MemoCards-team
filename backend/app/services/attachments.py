"""Вложения сообщений: карточка из колоды или загруженный файл.

Вложение сохраняется в сообщении «снимком» (JSON): если карточку потом изменят или удалят,
старое сообщение останется таким, каким его отправили. Используется и в чате группы,
и в личных сообщениях.
"""
import uuid

from app.core.errors import ValidationFailed
from app.models import UploadKind, User
from app.repositories.deck_repository import CardRepository
from app.repositories.upload_repository import UploadRepository
from app.schemas.chat import AttachmentIn
from app.schemas.upload import upload_url
from app.services.deck_service import DeckService

SNAPSHOT_SIDE_LENGTH = 600


class AttachmentBuilder:
    def __init__(self, decks: DeckService, cards: CardRepository, uploads: UploadRepository) -> None:
        self.decks = decks
        self.cards = cards
        self.uploads = uploads

    def build(self, user: User, attachment: AttachmentIn | None) -> dict | None:
        if attachment is None:
            return None
        if attachment.type == "file":
            return self._file(user, attachment.upload_id)
        return self._card(user, attachment.card_id)

    def _card(self, user: User, card_id: uuid.UUID) -> dict:
        card = self.cards.get(card_id)
        if card is None:
            raise ValidationFailed(fields={"attachment": "Карточка не найдена"})
        # поделиться можно только карточкой, которую человек сам видит
        deck = self.decks.get_viewable(user, card.deck_id)
        return {
            "type": "card",
            "card_id": str(card.id),
            "deck_id": str(deck.id),
            "deck_title": deck.title,
            "front": card.front[:SNAPSHOT_SIDE_LENGTH],
            "back": card.back[:SNAPSHOT_SIDE_LENGTH],
        }

    def _file(self, user: User, upload_id: uuid.UUID) -> dict:
        upload = self.uploads.get(upload_id)
        # чужой файл приложить нельзя: иначе можно было бы «переслать» чужое вложение по его id
        if upload is None or upload.owner_id != user.id or upload.kind == UploadKind.AVATAR:
            raise ValidationFailed(fields={"attachment": "Файл не найден. Загрузите его ещё раз"})
        return {
            "type": "file",
            "upload_id": str(upload.id),
            "kind": upload.kind.value,
            "name": upload.original_name,
            "mime": upload.mime,
            "size": upload.size_bytes,
            "url": upload_url(upload.id),
        }
