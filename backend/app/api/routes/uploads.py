import uuid
from typing import Annotated

from fastapi import APIRouter, File, UploadFile, status
from fastapi.responses import FileResponse

from app.api.deps import UploadServiceDep, VerifiedUser
from app.api.routes import errors, read_upload
from app.schemas.upload import UploadOut

router = APIRouter(prefix="/api/uploads", tags=["Файлы"])


@router.post(
    "",
    response_model=UploadOut,
    status_code=status.HTTP_201_CREATED,
    summary="Загрузить файл для чата",
    responses=errors(401, 403, 422),
)
def upload_file(
    user: VerifiedUser,
    uploads: UploadServiceDep,
    file: Annotated[UploadFile, File(description="Картинка, PDF, текст, документ Office или ZIP, до 10 МБ")],
) -> UploadOut:
    """Сначала файл загружается сюда, потом его `id` передаётся в сообщении:
    `"attachment": {"type": "file", "upload_id": "…"}`. Тип файла сервер определяет по содержимому:
    переименованный в .png HTML-файл не пройдёт."""
    data = read_upload(file, uploads.settings.max_upload_mb)
    return UploadOut.build(uploads.save_attachment(user, file.filename or "file", data))


@router.get(
    "/{upload_id}",
    response_class=FileResponse,
    summary="Скачать файл",
    responses={**errors(404), 200: {"content": {"application/octet-stream": {}}, "description": "Файл"}},
)
def download_file(upload_id: uuid.UUID, uploads: UploadServiceDep) -> FileResponse:
    """Без входа: адрес картинки вставляется в тег `<img>`, а он не умеет передавать токен.
    Угадать адрес нельзя: в нём случайный UUID (122 случайных бита).

    Картинки и PDF открываются в браузере, остальное скачивается с исходным именем файла.
    `X-Content-Type-Options: nosniff` запрещает браузеру «угадывать» тип и запускать файл как страницу."""
    upload, path = uploads.open(upload_id)
    inline = upload.mime.startswith("image/") or upload.mime == "application/pdf"
    return FileResponse(
        path,
        media_type=upload.mime,
        filename=upload.original_name,
        content_disposition_type="inline" if inline else "attachment",
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, max-age=31536000, immutable"},
    )
