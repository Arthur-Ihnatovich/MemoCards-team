"""Слой HTTP: принять запрос, вызвать сервис, вернуть ответ. Логики здесь нет."""
from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm

from app.api.deps import AuthServiceDep, CurrentUser, EmailServiceDep, UserServiceDep
from app.api.routes import errors
from app.core.i18n import current_language
from app.schemas.user import (
    AuthOut,
    CodeSentOut,
    LoginIn,
    OAuthTokenOut,
    RefreshIn,
    RegisterIn,
    TokensOut,
    UserOut,
    VerifyCodeIn,
    VerifyLinkIn,
    VerifyLinkOut,
)

router = APIRouter(prefix="/api/auth", tags=["Авторизация"])


@router.post(
    "/register",
    response_model=AuthOut,
    status_code=status.HTTP_201_CREATED,
    summary="Регистрация",
    responses=errors(409, 422),
)
def register(data: RegisterIn, users: UserServiceDep, auth: AuthServiceDep, emails: EmailServiceDep) -> AuthOut:
    """Создаёт аккаунт, сразу выполняет вход и отправляет на почту код подтверждения.

    Пока почта не подтверждена (`user.email_verified = false`), доступны только профиль,
    выход и эндпоинты подтверждения; остальные отвечают 403 `email_not_verified`."""
    # письмо с кодом придёт на том языке, на котором открыт сайт
    user = users.register(data, language=current_language.get())
    emails.send_verification(user, first=True)
    return AuthOut(user=UserOut.model_validate(user), tokens=auth.issue_tokens(user))


@router.post("/login", response_model=AuthOut, summary="Вход", responses=errors(401, 403, 422, 429))
def login(data: LoginIn, auth: AuthServiceDep) -> AuthOut:
    """429 `too_many_attempts` — с этим email было слишком много неудачных попыток, вход на время закрыт."""
    user, tokens = auth.login(data.email, data.password)
    return AuthOut(user=UserOut.model_validate(user), tokens=tokens)


@router.post(
    "/token",
    response_model=OAuthTokenOut,
    summary="Вход через форму OAuth2 (для кнопки Authorize в Swagger)",
    responses=errors(401, 403, 422, 429),
)
def token(form: Annotated[OAuth2PasswordRequestForm, Depends()], auth: AuthServiceDep) -> OAuthTokenOut:
    """В поле username укажите email."""
    _, tokens = auth.login(form.username, form.password)
    return OAuthTokenOut(access_token=tokens.access_token)


@router.post("/refresh", response_model=TokensOut, summary="Обновить пару токенов", responses=errors(401, 403, 422))
def refresh(data: RefreshIn, auth: AuthServiceDep) -> TokensOut:
    """Старый refresh-токен отзывается, выдаётся новая пара (ротация)."""
    return auth.refresh(data.refresh_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, summary="Выход", responses=errors(422))
def logout(data: RefreshIn, auth: AuthServiceDep) -> None:
    """Отзывает refresh-токен. Повторный выход с тем же токеном — тоже 204."""
    auth.logout(data.refresh_token)


@router.get("/me", response_model=UserOut, summary="Текущий пользователь", responses=errors(401))
def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)


@router.post(
    "/verify-email",
    response_model=UserOut,
    summary="Подтвердить почту кодом из письма",
    responses=errors(401, 422),
)
def verify_email(data: VerifyCodeIn, user: CurrentUser, emails: EmailServiceDep) -> UserOut:
    """422 `invalid_code` — неверный код (в `fields.code` — сколько попыток осталось),
    `code_expired` — код устарел, нужен новый."""
    return UserOut.model_validate(emails.verify_code(user, data.code))


@router.post(
    "/verify-email/resend",
    response_model=CodeSentOut,
    summary="Отправить код ещё раз",
    responses=errors(401, 409, 429, 503),
)
def resend_code(user: CurrentUser, emails: EmailServiceDep) -> CodeSentOut:
    """Не чаще раза в минуту (429 `resend_too_soon`). Старые коды после этого не действуют."""
    return emails.send_verification(user)


@router.post(
    "/verify-email/link",
    response_model=VerifyLinkOut,
    summary="Подтвердить почту по ссылке из письма",
    responses=errors(422),
)
def verify_link(data: VerifyLinkIn, emails: EmailServiceDep) -> VerifyLinkOut:
    """Ссылка из письма ведёт на страницу сайта `/verify-email?token=…`, а она вызывает этот эндпоинт.
    Вход не нужен: письмо часто открывают на другом устройстве. Подходит и для регистрации,
    и для смены почты (`purpose` в ответе)."""
    return emails.confirm_link(data.token)
