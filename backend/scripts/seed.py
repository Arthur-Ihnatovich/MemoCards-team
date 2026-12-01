"""Демо-данные для показа и разработки.

    python -m scripts.seed           — заполнить пустую базу
    python -m scripts.seed --reset   — ОЧИСТИТЬ все таблицы и заполнить заново

Создаёт администратора и четырёх студентов (пароль — SEED_PASSWORD из .env,
по умолчанию memocards2026; почта у всех уже подтверждена), колоды с формулами,
две учебные группы с перепиской, личные сообщения (в том числе с «Поддержкой»)
и полгода истории повторений у Артура (для тепловой карты).
Данные создаются через сервисы, поэтому проходят те же проверки, что и в API.
"""
import argparse
import os
import random
import sys
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

os.environ.setdefault("LOG_TO_FILE", "false")

from sqlalchemy import func, select, text  # noqa: E402

from app.core.clock import utcnow  # noqa: E402
from app.core.rate_limit import SlidingWindowLimiter  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models import DeckVisibility, User, UserRole  # noqa: E402
from app.repositories.chat_repository import ChatRepository  # noqa: E402
from app.repositories.deck_repository import CardRepository, DeckRepository  # noqa: E402
from app.repositories.group_repository import GroupRepository  # noqa: E402
from app.repositories.quiz_repository import QuizRepository  # noqa: E402
from app.repositories.study_repository import StudyRepository  # noqa: E402
from app.repositories.upload_repository import UploadRepository  # noqa: E402
from app.repositories.user_repository import UserRepository  # noqa: E402
from app.schemas.chat import AttachmentIn, MessageIn  # noqa: E402
from app.schemas.deck import CardIn, DeckCreate  # noqa: E402
from app.schemas.group import GroupCreate  # noqa: E402
from app.schemas.quiz import QuizAnswerIn  # noqa: E402
from app.schemas.user import RegisterIn  # noqa: E402
from app.services.attachments import AttachmentBuilder  # noqa: E402
from app.services.chat_service import ChatService  # noqa: E402
from app.services.deck_service import CardService, DeckService  # noqa: E402
from app.services.direct_service import DirectChatService  # noqa: E402
from app.services.group_service import GroupService  # noqa: E402
from app.services.notifier import NullNotifier  # noqa: E402
from app.services.quiz_service import QuizService  # noqa: E402
from app.services.study_service import StudyService  # noqa: E402
from app.services.user_service import UserService  # noqa: E402

MINSK = ZoneInfo("Europe/Minsk")
PASSWORD = os.environ.get("SEED_PASSWORD", "memocards2026")

USERS = [
    ("admin@example.com", "Администратор", True),
    ("artur@example.com", "Артур", False),
    ("maryana@example.com", "Марьяна", False),
    ("kirill@example.com", "Кирилл", False),
    ("artem@example.com", "Артём", False),
]

CALCULUS = [
    ("Первый замечательный предел", r"$$\lim_{x\to 0}\frac{\sin x}{x} = 1$$"),
    ("Второй замечательный предел", r"$$\lim_{x\to\infty}\left(1+\frac{1}{x}\right)^x = e$$"),
    (r"$(x^n)'$", r"$n\,x^{n-1}$"),
    (r"$(\sin x)'$", r"$\cos x$"),
    (r"$(\cos x)'$", r"$-\sin x$"),
    (r"$(e^x)'$", r"$e^x$"),
    (r"$(\ln x)'$", r"$\dfrac{1}{x}$"),
    (r"$(\operatorname{tg} x)'$", r"$\dfrac{1}{\cos^2 x}$"),
    (r"$(\arcsin x)'$", r"$\dfrac{1}{\sqrt{1-x^2}}$"),
    (r"Производная произведения $(uv)'$", r"$u'v + uv'$"),
    (r"Производная частного $\left(\dfrac{u}{v}\right)'$", r"$\dfrac{u'v - uv'}{v^2}$"),
    (r"Производная сложной функции $\big(f(g(x))\big)'$", r"$f'(g(x))\cdot g'(x)$"),
    (
        "Правило Лопиталя",
        r"Если $\lim f = \lim g = 0$ (или $\infty$), то $\lim\dfrac{f}{g} = \lim\dfrac{f'}{g'}$, если последний предел существует",
    ),
    (r"$\displaystyle\lim_{x\to 0}\frac{e^x-1}{x}$", r"$1$"),
    (r"$\displaystyle\lim_{x\to 0}\frac{\ln(1+x)}{x}$", r"$1$ (то же, что и предел выше — замена $t = e^x - 1$)"),
    (r"Касательная к $y=f(x)$ в точке $x_0$", r"$y = f(x_0) + f'(x_0)\,(x - x_0)$"),
]

TAYLOR = [
    (r"Ряд Тейлора функции $f$ в точке $a$", r"$$f(x)=\sum_{n=0}^{\infty}\frac{f^{(n)}(a)}{n!}(x-a)^n$$"),
    (r"$e^x$ (ряд Маклорена)", r"$$\sum_{n=0}^{\infty}\frac{x^n}{n!} = 1 + x + \frac{x^2}{2!} + \dots$$"),
    (r"$\sin x$", r"$$\sum_{n=0}^{\infty}\frac{(-1)^n x^{2n+1}}{(2n+1)!} = x - \frac{x^3}{3!} + \dots$$"),
    (r"$\cos x$", r"$$\sum_{n=0}^{\infty}\frac{(-1)^n x^{2n}}{(2n)!} = 1 - \frac{x^2}{2!} + \dots$$"),
    (r"$\ln(1+x)$, $|x|<1$", r"$$\sum_{n=1}^{\infty}\frac{(-1)^{n+1}x^n}{n} = x - \frac{x^2}{2} + \dots$$"),
    (r"$\dfrac{1}{1-x}$, $|x|<1$", r"$$\sum_{n=0}^{\infty}x^n = 1 + x + x^2 + \dots$$"),
    (r"$(1+x)^\alpha$", r"$$1 + \alpha x + \frac{\alpha(\alpha-1)}{2!}x^2 + \dots$$"),
    (r"$\operatorname{arctg} x$, $|x|\le 1$", r"$$\sum_{n=0}^{\infty}\frac{(-1)^n x^{2n+1}}{2n+1}$$"),
]

LINEAR = [
    (r"Определитель матрицы $2\times 2$", r"$$\begin{vmatrix} a & b \\ c & d \end{vmatrix} = ad - bc$$"),
    (r"Обратная матрица $2\times 2$", r"$$A^{-1} = \frac{1}{ad-bc}\begin{pmatrix} d & -b \\ -c & a \end{pmatrix}$$"),
    (r"Когда существует $A^{-1}$?", r"Когда $\det A \neq 0$"),
    (r"$(AB)^T$", r"$B^T A^T$"),
    (r"$(AB)^{-1}$", r"$B^{-1}A^{-1}$"),
    (r"$\det(AB)$", r"$\det A \cdot \det B$"),
    ("Собственный вектор и собственное значение", r"$Av = \lambda v$, где $v \neq 0$"),
    ("Характеристическое уравнение", r"$\det(A - \lambda E) = 0$"),
    (r"Скалярное произведение в $\mathbb{R}^n$", r"$(x, y) = \sum_{i=1}^{n} x_i y_i$"),
    ("Ранг матрицы", "Максимальное число линейно независимых строк (или столбцов)"),
    ("Теорема Кронекера–Капелли", r"Система $Ax=b$ совместна $\iff \operatorname{rank} A = \operatorname{rank}(A\,|\,b)$"),
    (r"След матрицы $\operatorname{tr} A$", "Сумма элементов главной диагонали; равен сумме собственных значений"),
]

ALGORITHMS = [
    ("Сложность бинарного поиска", r"$O(\log n)$"),
    ("Сортировка слиянием: время и память", r"$O(n \log n)$ всегда, дополнительная память $O(n)$"),
    ("Быстрая сортировка: в среднем и в худшем", r"В среднем $O(n\log n)$, в худшем $O(n^2)$"),
    ("Поиск в хеш-таблице", r"В среднем $O(1)$, в худшем $O(n)$"),
    ("Вставка в сбалансированное дерево поиска", r"$O(\log n)$"),
    ("Алгоритм Дейкстры с двоичной кучей", r"$O((V + E)\log V)$; не работает с отрицательными весами"),
    ("Чем BFS отличается от DFS?", "BFS идёт по уровням (очередь) и находит кратчайший путь по числу рёбер; DFS идёт вглубь (стек или рекурсия)"),
    ("Стек и очередь", "Стек — LIFO (последним пришёл — первым ушёл), очередь — FIFO"),
    (r"Мастер-теорема: $T(n)=2T(n/2)+O(n)$", r"$O(n\log n)$"),
    (
        "Бинарный поиск — реализация",
        "```python\ndef search(a, x):\n    lo, hi = 0, len(a) - 1\n    while lo <= hi:\n        mid = (lo + hi) // 2\n"
        "        if a[mid] == x:\n            return mid\n        if a[mid] < x:\n            lo = mid + 1\n"
        "        else:\n            hi = mid - 1\n    return -1\n```",
    ),
    ("Что такое динамическое программирование?", "Решение задачи через перекрывающиеся подзадачи с сохранением их ответов (мемоизация или таблица)"),
    ("Двоичная куча: извлечь минимум", r"$O(\log n)$; посмотреть минимум — $O(1)$"),
]

PROBABILITY = [
    ("Классическое определение вероятности", r"$P(A) = \dfrac{m}{n}$ — доля благоприятных исходов"),
    ("Формула сложения", r"$P(A \cup B) = P(A) + P(B) - P(AB)$"),
    ("Условная вероятность", r"$P(A\,|\,B) = \dfrac{P(AB)}{P(B)}$"),
    ("Формула полной вероятности", r"$P(A) = \sum_i P(H_i)\,P(A\,|\,H_i)$"),
    ("Формула Байеса", r"$P(H_k\,|\,A) = \dfrac{P(H_k)\,P(A\,|\,H_k)}{\sum_i P(H_i)\,P(A\,|\,H_i)}$"),
    ("Формула Бернулли", r"$P_n(k) = C_n^k\, p^k (1-p)^{n-k}$"),
    ("Математическое ожидание дискретной величины", r"$MX = \sum_i x_i p_i$"),
    ("Дисперсия через моменты", r"$DX = M(X^2) - (MX)^2$"),
    ("Плотность нормального распределения", r"$$f(x) = \frac{1}{\sigma\sqrt{2\pi}}\, e^{-\frac{(x-a)^2}{2\sigma^2}}$$"),
    ("Правило трёх сигм", r"$P(|X - a| < 3\sigma) \approx 0.997$"),
]

ENGLISH = [
    ("give up", "бросить, сдаться"),
    ("look forward to", "с нетерпением ждать"),
    ("put off", "откладывать"),
    ("come up with", "придумать (идею, решение)"),
    ("run out of", "закончиться (о запасах)"),
    ("get over", "оправиться, пережить"),
    ("turn down", "отклонить (предложение)"),
    ("figure out", "разобраться, понять"),
    ("carry on", "продолжать"),
    ("bring up", "поднять (тему); воспитывать"),
    ("break down", "сломаться; не выдержать"),
    ("set up", "основать; настроить"),
    ("look into", "изучить, расследовать"),
    ("point out", "указать (на что-то)"),
]


class Clock:
    """Управляемые часы: так история повторений «происходит» в прошлом."""

    def __init__(self) -> None:
        self.now = utcnow()

    def __call__(self) -> datetime:
        return self.now

    def at(self, day: date, hour: int, minute: int = 0) -> None:
        self.now = datetime.combine(day, time(hour, minute), tzinfo=MINSK).astimezone(timezone.utc)


def reset(db) -> None:
    tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
    db.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    db.commit()


def main() -> None:
    parser = argparse.ArgumentParser(description="Заполнить базу демо-данными MemoCards")
    parser.add_argument("--reset", action="store_true", help="очистить все таблицы перед заполнением")
    args = parser.parse_args()

    db = SessionLocal()
    if args.reset:
        reset(db)
    elif db.scalar(select(func.count(User.id))):
        sys.exit("В базе уже есть пользователи. Запустите с --reset, чтобы очистить её и заполнить заново.")

    clock = Clock()
    rng = random.Random(2026)
    notifier = NullNotifier()
    users_service = UserService(db, UserRepository(db), clock=clock)
    decks = DeckService(db, DeckRepository(db), CardRepository(db), StudyRepository(db), clock=clock)
    cards = CardService(db, decks, CardRepository(db), clock=clock)
    groups = GroupService(db, GroupRepository(db), decks, ChatRepository(db), notifier, clock=clock)
    attachments = AttachmentBuilder(decks, CardRepository(db), UploadRepository(db))
    no_limit = SlidingWindowLimiter(10**6, 1)
    chat = ChatService(
        db, ChatRepository(db), GroupRepository(db), attachments, notifier, limiter=no_limit, clock=clock,
    )
    direct = DirectChatService(
        db, ChatRepository(db), UserRepository(db), GroupRepository(db), attachments, notifier,
        limiter=no_limit, clock=clock,
    )
    study = StudyService(db, decks, DeckRepository(db), CardRepository(db), StudyRepository(db), clock=clock)
    quizzes = QuizService(db, decks, CardRepository(db), QuizRepository(db), rng=rng, clock=clock)

    today = clock.now.astimezone(MINSK).date()
    clock.at(today - timedelta(days=160), 10)

    # --- пользователи ---
    people: dict[str, User] = {}
    for email, name, is_admin in USERS:
        user = users_service.register(RegisterIn(email=email, password=PASSWORD, display_name=name))
        # у демо-аккаунтов почта уже подтверждена: письма на example.com всё равно никуда не дойдут
        user.email_verified_at = clock.now
        if is_admin:
            user.role = UserRole.ADMIN
        db.commit()
        people[name] = user
    admin = people["Администратор"]
    artur, maryana, kirill, artem = (people[n] for n in ("Артур", "Марьяна", "Кирилл", "Артём"))

    # --- колоды ---
    def make_deck(owner, title, description, items, visibility, tags):
        deck = decks.create(
            owner, DeckCreate(title=title, description=description, visibility=visibility, tags=tags)
        )
        for front, back in items:
            cards.create(owner, deck.id, CardIn(front=front, back=back))
        return deck

    calculus = make_deck(
        maryana, "Матанализ: пределы и производные",
        "Замечательные пределы, таблица производных и правила дифференцирования. К зачёту за первый семестр.",
        CALCULUS, DeckVisibility.PUBLIC, ["математика", "матанализ"],
    )
    taylor = make_deck(
        kirill, "Ряды Тейлора", "Разложения элементарных функций в ряд Маклорена.",
        TAYLOR, DeckVisibility.PRIVATE, ["математика", "ряды"],
    )
    linear = make_deck(
        artem, "Линейная алгебра", "Матрицы, определители, собственные значения, системы уравнений.",
        LINEAR, DeckVisibility.PUBLIC, ["математика", "линал"],
    )
    algorithms = make_deck(
        artur, "Алгоритмы и структуры данных", "Асимптотика, сортировки, графы и классические структуры.",
        ALGORITHMS, DeckVisibility.PUBLIC, ["программирование", "алгоритмы"],
    )
    english = make_deck(
        artur, "English B2: phrasal verbs", "Фразовые глаголы уровня B2 с переводом.",
        ENGLISH, DeckVisibility.PRIVATE, ["english"],
    )

    # --- полгода повторений у Артура: из этого строится тепловая карта ---
    reviews = 0
    for offset in range(150, 0, -1):
        day = today - timedelta(days=offset)
        chance = 1.0 if offset <= 6 else (0.72 if day.weekday() < 5 else 0.4)
        if rng.random() > chance:
            continue
        clock.at(day, rng.choice([8, 9, 13, 17, 19, 20, 21, 22]), rng.randint(0, 59))
        reviewed_that_day = 0
        studied_decks = rng.sample([calculus, algorithms, english], k=rng.randint(1, 3))
        for deck in studied_decks:
            queue = study.queue(artur, deck.id, limit=rng.randint(6, 16))
            for item in queue.cards:
                clock.now += timedelta(seconds=rng.randint(4, 30))
                quality = rng.choices([1, 3, 4, 5], weights=[12, 22, 48, 18])[0]
                study.review(artur, item.card.id, quality)
                reviewed_that_day += 1
        # как в настоящей сессии: через 10 минут карточки на шагах обучения возвращаются,
        # и их доучивают (обычно уже правильно) — до двух кругов
        for _ in range(2):
            clock.now += timedelta(minutes=11)
            for deck in studied_decks:
                for item in study.queue(artur, deck.id, limit=50).cards:
                    if item.state not in ("learning", "relearning"):
                        continue
                    clock.now += timedelta(seconds=rng.randint(4, 20))
                    study.review(artur, item.card.id, rng.choices([1, 4, 5], weights=[10, 75, 15])[0])
                    reviewed_that_day += 1
        if offset <= 6 and reviewed_that_day < 4:
            # последняя неделя — без пропусков: повторяем пару карточек досрочно, чтобы была серия
            pool = CardRepository(db).list_by_deck(calculus.id) + CardRepository(db).list_by_deck(english.id)
            for card in rng.sample(pool, k=rng.randint(4, 8)):
                clock.now += timedelta(seconds=rng.randint(4, 30))
                study.review(artur, card.id, rng.choice([3, 4, 4, 5]))
                reviewed_that_day += 1
        reviews += reviewed_that_day

    # --- пара квизов ---
    for offset, deck in ((9, calculus), (3, algorithms)):
        clock.at(today - timedelta(days=offset), 21, 10)
        quiz = quizzes.create(artur, deck.id, 10)
        attempt = quizzes._own_attempt(artur, quiz.id)
        # отвечаем правильно примерно в 80% случаев
        answers = [
            QuizAnswerIn(
                item_id=item.id,
                chosen_index=item.correct_index if rng.random() < 0.8 else (item.correct_index + 1) % 4,
            )
            for item in attempt.items
        ]
        clock.now += timedelta(minutes=4)
        quizzes.submit(artur, quiz.id, answers)

    # --- учебные группы и переписка ---
    clock.at(today - timedelta(days=3), 18, 5)
    math_group = groups.create(
        maryana,
        GroupCreate(
            name="ИН-3 · Матан к зачёту",
            subject="Математика",
            description="Готовимся к зачёту по матанализу: делимся колодами и разбираем сложные карточки.",
        ),
    )
    for person in (kirill, artem, artur):
        clock.now += timedelta(minutes=rng.randint(3, 40))
        groups.join(person, math_group.invite_code)
    clock.now += timedelta(minutes=10)
    groups.share_deck(maryana, math_group.id, calculus.id)
    clock.now += timedelta(minutes=30)
    groups.share_deck(kirill, math_group.id, taylor.id)

    lopital = next(c for c in CardRepository(db).list_by_deck(calculus.id) if c.front == "Правило Лопиталя")
    conversation = [
        (maryana, "Всем привет! Закинула колоду по пределам и производным — до зачёта две недели.", None, 1, 21),
        (kirill, r"Добавил ряды Тейлора. Кто помнит, как быстро получить ряд для $\ln(1+x)$?", None, 1, 21),
        (artem, r"Проинтегрируй $\frac{1}{1+x} = \sum_{n\ge 0} (-1)^n x^n$ почленно — получится $\sum_{n\ge 1} \frac{(-1)^{n+1}x^n}{n}$", None, 1, 22),
        (kirill, "Точно, спасибо!", None, 1, 22),
        (artur, "Вот карточка, на которой я постоянно ошибаюсь:", lopital.id, 0, 19),
        (maryana, r"Главное — сначала проверить, что неопределённость вида $\frac{0}{0}$ или $\frac{\infty}{\infty}$", None, 0, 19),
        (artem, "Предлагаю в четверг устроить квиз по колоде: кто наберёт меньше 8 из 10, приносит печенье", None, 0, 20),
    ]
    for author, body, card_id, days_ago, hour in conversation:
        clock.at(today - timedelta(days=days_ago), hour, rng.randint(0, 59))
        attachment = AttachmentIn(card_id=card_id) if card_id else None
        chat.post(author, math_group.id, MessageIn(body=body, attachment=attachment))

    clock.at(today - timedelta(days=6), 12, 0)
    english_group = groups.create(
        artur, GroupCreate(name="English Club B2", subject="Английский", description="Фразовые глаголы и разговорная практика.")
    )
    groups.join(maryana, english_group.invite_code)
    groups.share_deck(artur, english_group.id, english.id)
    clock.at(today - timedelta(days=2), 20, 15)
    chat.post(maryana, english_group.id, MessageIn(body="Can we carry on with phrasal verbs tomorrow?"))
    clock.now += timedelta(minutes=12)
    chat.post(artur, english_group.id, MessageIn(body="Sure, I'll look into the next set and set up a quiz."))

    # --- личные сообщения (задание 6/4) ---
    private = [
        (maryana, artur, "Привет! Скинешь потом свою колоду по алгоритмам? Хочу повторить сортировки", 1, 18),
        (artur, maryana, "Привет! Она в каталоге: «Алгоритмы и структуры данных», можно скопировать себе", 1, 18),
        (maryana, artur, r"Спасибо! А ты понял, почему у быстрой сортировки в среднем $O(n \log n)$?", 0, 9),
    ]
    for author, recipient, body, days_ago, hour in private:
        clock.at(today - timedelta(days=days_ago), hour, rng.randint(0, 59))
        direct.post(author, recipient.id, MessageIn(body=body))
    # Артур прочитал всё, кроме последнего сообщения: в меню будет счётчик «1»
    support = [
        (artem, admin, "Здравствуйте! Не могу найти, где поменять число новых карточек в день", 2, 11),
        (admin, artem, "Добрый день! Профиль → «Имя и обучение» → «Новых карточек в день»", 2, 12),
        (artem, admin, "Нашёл, спасибо!", 2, 12),
    ]
    for author, recipient, body, days_ago, hour in support:
        clock.at(today - timedelta(days=days_ago), hour, rng.randint(0, 59))
        direct.post(author, recipient.id, MessageIn(body=body))
    direct.mark_read(admin, artem.id)

    # свежая колода — её карточки попадут в «новые на сегодня»
    clock.now = utcnow() - timedelta(hours=2)
    make_deck(
        artur, "Теория вероятностей", "Основные формулы к коллоквиуму.",
        PROBABILITY, DeckVisibility.PRIVATE, ["математика", "тервер"],
    )

    db.close()
    print("Готово: 5 пользователей, 6 колод, 2 группы, личные сообщения, повторений у Артура:", reviews)
    print(f"Вход: artur@example.com (студент) или admin@example.com (администратор), пароль: {PASSWORD}")


if __name__ == "__main__":
    main()
