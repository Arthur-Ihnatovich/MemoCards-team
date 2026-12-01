from typing import Annotated

from fastapi import APIRouter, File, UploadFile

from app.api.deps import AuthServiceDep, CurrentUser, EmailServiceDep, UploadServiceDep, UserServiceDep, VerifiedUser
from app.api.routes import errors, read_upload
from app.schemas.user import CodeSentOut, EmailChangeIn, PasswordChange, ProfileUpdate, TokensOut, UserOut, VerifyCodeIn

router = APIRouter(prefix="/api/users", tags=["Профиль"])


@router.get("/me", response_model=UserOut, summary="Мой профиль", responses=errors(401))
def get_profile(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)


@router.patch("/me", response_model=UserOut, summary="Изменить профиль и настройки", responses=errors(401, 403, 422))
def update_profile(data: ProfileUpdate, user: VerifiedUser, users: UserServiceDep) -> UserOut:
    return UserOut.model_validate(users.update_profile(user, data))


@router.post(
    "/me/password", response_model=TokensOut, summary="Сменить пароль", responses=errors(401, 403, 422)
)
def change_password(data: PasswordChange, user: VerifiedUser, auth: AuthServiceDep) -> TokensOut:
    """Все остальные сессии завершаются, текущая получает новую пару токенов."""
    return auth.change_password(user, data.current_password, data.new_password)


@router.post(
    "/me/email",
    response_model=CodeSentOut,
    summary="Сменить почту: отправить код на новый адрес",
    responses=errors(401, 409, 422, 429, 503),
)
def request_email_change(data: EmailChangeIn, user: CurrentUser, emails: EmailServiceDep) -> CodeSentOut:
    """Почта меняется только после ввода кода (`POST /api/users/me/email/confirm`) или перехода по ссылке.
    Работает и до подтверждения почты: так можно исправить опечатку в адресе."""
    return emails.request_email_change(user, data.new_email, data.password)


@router.post(
    "/me/email/confirm",
    response_model=UserOut,
    summary="Сменить почту: ввести код из письма",
    responses=errors(401, 409, 422),
)
def confirm_email_change(data: VerifyCodeIn, user: CurrentUser, emails: EmailServiceDep) -> UserOut:
    return UserOut.model_validate(emails.confirm_email_change(user, data.code))


@router.put(
    "/me/avatar",
    response_model=UserOut,
    summary="Загрузить аватарку",
    responses=errors(401, 403, 422),
)
def upload_avatar(
    user: VerifiedUser,
    uploads: UploadServiceDep,
    file: Annotated[UploadFile, File(description="PNG, JPEG или WebP до 2 МБ")],
) -> UserOut:
    """Сайт сам обрезает картинку до квадрата 256×256 перед отправкой. Старая аватарка удаляется."""
    data = read_upload(file, uploads.settings.max_avatar_mb)
    return UserOut.model_validate(uploads.set_avatar(user, file.filename or "avatar", data))


@router.delete("/me/avatar", response_model=UserOut, summary="Удалить аватарку", responses=errors(401, 403))
def delete_avatar(user: VerifiedUser, uploads: UploadServiceDep) -> UserOut:
    return UserOut.model_validate(uploads.remove_avatar(user))
