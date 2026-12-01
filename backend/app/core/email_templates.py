"""Тексты писем на трёх языках интерфейса (ru, be, en).

Чистые функции: получают данные и возвращают тему, текст и HTML письма. Ничего не отправляют,
поэтому их легко проверить тестом. В каждом письме есть обычный текст: его покажет любой
почтовый клиент, даже если он не умеет HTML.
"""
from dataclasses import dataclass
from html import escape


@dataclass(frozen=True)
class EmailContent:
    subject: str
    text: str
    html: str


TEXTS = {
    "ru": {
        "verify_subject": "Код подтверждения MemoCards: {code}",
        "change_subject": "Подтвердите новую почту в MemoCards: {code}",
        "changed_subject": "Почта в MemoCards изменена",
        "hello": "Здравствуйте, {name}!",
        "verify_intro": "Чтобы закончить регистрацию в MemoCards, введите на сайте этот код:",
        "change_intro": "Вы хотите сменить почту в MemoCards на этот адрес. Введите в профиле код:",
        "or_link": "Или просто откройте ссылку:",
        "button": "Подтвердить почту",
        "expires": "Код и ссылка действуют {minutes} минут.",
        "not_you": "Если это были не вы, просто удалите письмо.",
        "changed_text": "Почта вашего аккаунта MemoCards изменена на {email}. Если это сделали не вы, "
        "срочно смените пароль и напишите в поддержку.",
    },
    "be": {
        "verify_subject": "Код пацверджання MemoCards: {code}",
        "change_subject": "Пацвердзіце новую пошту ў MemoCards: {code}",
        "changed_subject": "Пошта ў MemoCards зменена",
        "hello": "Добры дзень, {name}!",
        "verify_intro": "Каб скончыць рэгістрацыю ў MemoCards, увядзіце на сайце гэты код:",
        "change_intro": "Вы хочаце змяніць пошту ў MemoCards на гэты адрас. Увядзіце ў профілі код:",
        "or_link": "Або проста адкрыйце спасылку:",
        "button": "Пацвердзіць пошту",
        "expires": "Код і спасылка дзейнічаюць {minutes} хвілін.",
        "not_you": "Калі гэта былі не вы, проста выдаліце ліст.",
        "changed_text": "Пошта вашага акаўнта MemoCards зменена на {email}. Калі гэта зрабілі не вы, "
        "тэрмінова змяніце пароль і напішыце ў падтрымку.",
    },
    "en": {
        "verify_subject": "Your MemoCards code: {code}",
        "change_subject": "Confirm your new email for MemoCards: {code}",
        "changed_subject": "Your MemoCards email was changed",
        "hello": "Hello, {name}!",
        "verify_intro": "To finish signing up for MemoCards, enter this code on the website:",
        "change_intro": "You asked to change your MemoCards email to this address. Enter this code in your profile:",
        "or_link": "Or just open this link:",
        "button": "Confirm email",
        "expires": "The code and the link are valid for {minutes} minutes.",
        "not_you": "If this wasn't you, just delete this email.",
        "changed_text": "The email of your MemoCards account was changed to {email}. If it wasn't you, "
        "change your password right away and contact support.",
    },
}


def _texts(lang: str) -> dict[str, str]:
    return TEXTS.get(lang, TEXTS["ru"])


def _code_email(intro_key: str, subject_key: str, name: str, code: str, link: str, minutes: int, lang: str) -> EmailContent:
    t = _texts(lang)
    hello = t["hello"].format(name=name)
    expires = t["expires"].format(minutes=minutes)
    text = (
        f"{hello}\n\n{t[intro_key]}\n\n    {code}\n\n{t['or_link']}\n{link}\n\n{expires}\n{t['not_you']}\n"
    )
    html = f"""<!doctype html>
<html><body style="font-family: Segoe UI, Arial, sans-serif; color: #1f2328; line-height: 1.5">
<p>{escape(hello)}</p>
<p>{escape(t[intro_key])}</p>
<p style="font-size: 28px; font-weight: 600; letter-spacing: 6px; margin: 16px 0">{escape(code)}</p>
<p>{escape(t["or_link"])}</p>
<p><a href="{escape(link)}" style="display: inline-block; padding: 8px 16px; background: #2b74b9; color: #ffffff;
text-decoration: none; border-radius: 6px">{escape(t["button"])}</a></p>
<p style="color: #59636e; font-size: 14px">{escape(expires)}<br>{escape(t["not_you"])}</p>
</body></html>"""
    return EmailContent(subject=t[subject_key].format(code=code), text=text, html=html)


def verification_email(name: str, code: str, link: str, minutes: int, lang: str = "ru") -> EmailContent:
    """Письмо после регистрации: код и ссылка для подтверждения почты."""
    return _code_email("verify_intro", "verify_subject", name, code, link, minutes, lang)


def email_change_email(name: str, code: str, link: str, minutes: int, lang: str = "ru") -> EmailContent:
    """Письмо на НОВЫЙ адрес при смене почты в профиле."""
    return _code_email("change_intro", "change_subject", name, code, link, minutes, lang)


def email_changed_notice(name: str, new_email: str, lang: str = "ru") -> EmailContent:
    """Уведомление на СТАРЫЙ адрес: почту сменили. Если это был не владелец, он узнает об этом сразу."""
    t = _texts(lang)
    hello = t["hello"].format(name=name)
    body = t["changed_text"].format(email=new_email)
    html = (
        '<!doctype html><html><body style="font-family: Segoe UI, Arial, sans-serif; color: #1f2328">'
        f"<p>{escape(hello)}</p><p>{escape(body)}</p></body></html>"
    )
    return EmailContent(subject=t["changed_subject"], text=f"{hello}\n\n{body}\n", html=html)
