import uuid
from datetime import datetime

from pydantic import BaseModel

from app.models import Upload, UploadKind


def upload_url(upload_id: uuid.UUID) -> str:
    """Относительный адрес файла; клиент добавляет к нему адрес сервера."""
    return f"/api/uploads/{upload_id}"


class UploadOut(BaseModel):
    id: uuid.UUID
    kind: UploadKind
    mime: str
    size: int
    name: str
    url: str
    created_at: datetime

    @classmethod
    def build(cls, upload: Upload) -> "UploadOut":
        return cls(
            id=upload.id,
            kind=upload.kind,
            mime=upload.mime,
            size=upload.size_bytes,
            name=upload.original_name,
            url=upload_url(upload.id),
            created_at=upload.created_at,
        )
