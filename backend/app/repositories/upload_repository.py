import logging
import uuid

from sqlalchemy.orm import Session

from app.models import Upload

logger = logging.getLogger(__name__)


class UploadRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, upload: Upload) -> Upload:
        self.session.add(upload)
        self.session.flush()
        logger.debug("INSERT upload id=%s kind=%s", upload.id, upload.kind)
        return upload

    def get(self, upload_id: uuid.UUID) -> Upload | None:
        return self.session.get(Upload, upload_id)

    def delete(self, upload: Upload) -> None:
        self.session.delete(upload)
        self.session.flush()
        logger.debug("DELETE upload id=%s", upload.id)
