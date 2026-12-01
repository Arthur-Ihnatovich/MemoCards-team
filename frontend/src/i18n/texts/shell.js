// Каркас приложения: шапка, меню слева, быстрый поиск, страница 404, сбой отрисовки.
export default {
  'shell.skipLink': { ru: 'К содержимому', be: 'Да зместу', en: 'Skip to content' },
  'shell.home': { ru: 'MemoCards, на главную', be: 'MemoCards, на галоўную', en: 'MemoCards, home page' },
  'shell.menu': { ru: 'Меню', be: 'Меню', en: 'Menu' },
  'shell.menuUnread': {
    ru: 'Меню, есть непрочитанные сообщения',
    be: 'Меню, ёсць непрачытаныя паведамленні',
    en: 'Menu, you have unread messages',
  },
  'shell.closeMenu': { ru: 'Закрыть меню', be: 'Закрыць меню', en: 'Close menu' },
  'shell.searchButton': { ru: 'Поиск (Ctrl+K)', be: 'Пошук (Ctrl+K)', en: 'Search (Ctrl+K)' },
  'shell.searchPlaceholder': { ru: 'Поиск колод и карточек…', be: 'Пошук калод і картак…', en: 'Search decks and cards…' },
  'shell.userMenu': { ru: 'Меню пользователя', be: 'Меню карыстальніка', en: 'User menu' },
  'shell.logout': { ru: 'Выйти', be: 'Выйсці', en: 'Sign out' },
  'shell.login': { ru: 'Войти', be: 'Увайсці', en: 'Sign in' },
  'shell.register': { ru: 'Регистрация', be: 'Рэгістрацыя', en: 'Sign up' },
  'shell.finish': { ru: 'Закончить', be: 'Скончыць', en: 'Finish' },
  'shell.theme.light': {
    ru: 'Светлая тема (нажмите, чтобы сменить)',
    be: 'Светлая тэма (націсніце, каб змяніць)',
    en: 'Light theme (click to change)',
  },
  'shell.theme.dark': {
    ru: 'Тёмная тема (нажмите, чтобы сменить)',
    be: 'Цёмная тэма (націсніце, каб змяніць)',
    en: 'Dark theme (click to change)',
  },
  'shell.theme.system': {
    ru: 'Тема как в системе (нажмите, чтобы сменить)',
    be: 'Тэма як у сістэме (націсніце, каб змяніць)',
    en: 'System theme (click to change)',
  },
  'shell.language': { ru: 'Язык интерфейса', be: 'Мова інтэрфейсу', en: 'Interface language' },
  'shell.connection.online': {
    ru: 'Соединение с сервером установлено',
    be: 'Злучэнне з серверам усталявана',
    en: 'Connected to the server',
  },
  'shell.connection.connecting': {
    ru: 'Подключаемся к серверу…',
    be: 'Падключаемся да сервера…',
    en: 'Connecting to the server…',
  },
  'shell.connection.offline': {
    ru: 'Нет соединения с сервером',
    be: 'Няма злучэння з серверам',
    en: 'No connection to the server',
  },

  // меню слева
  'nav.sections': { ru: 'Разделы', be: 'Раздзелы', en: 'Sections' },
  'nav.today': { ru: 'Сегодня', be: 'Сёння', en: 'Today' },
  'nav.explore': { ru: 'Каталог', be: 'Каталог', en: 'Catalog' },
  'nav.messages': { ru: 'Сообщения', be: 'Паведамленні', en: 'Messages' },
  'nav.profile': { ru: 'Профиль', be: 'Профіль', en: 'Profile' },
  'nav.admin': { ru: 'Администрирование', be: 'Адміністраванне', en: 'Administration' },
  'nav.decks': { ru: 'Колоды', be: 'Калоды', en: 'Decks' },
  'nav.groups': { ru: 'Группы', be: 'Групы', en: 'Groups' },
  'nav.newDeck': { ru: 'Новая колода', be: 'Новая калода', en: 'New deck' },
  'nav.newGroup': { ru: 'Новая группа', be: 'Новая група', en: 'New group' },
  'nav.noDecks': { ru: 'Колод пока нет', be: 'Калод пакуль няма', en: 'No decks yet' },
  'nav.noGroups': { ru: 'Вы пока не в группе', be: 'Вы пакуль не ў групе', en: "You're not in a group yet" },
  'nav.waitingToday': { ru: 'Ждут сегодня', be: 'Чакаюць сёння', en: 'Due today' },
  'nav.waitingCount': { ru: 'ждут сегодня: {n}', be: 'чакаюць сёння: {n}', en: 'due today: {n}' },
  'nav.unreadCount': { ru: 'непрочитанных: {n}', be: 'непрачытаных: {n}', en: 'unread: {n}' },

  // быстрый поиск (Ctrl+K)
  'quick.title': { ru: 'Поиск', be: 'Пошук', en: 'Search' },
  'quick.placeholder': {
    ru: 'Колода, группа или текст карточки…',
    be: 'Калода, група або тэкст карткі…',
    en: 'Deck, group or card text…',
  },
  'quick.results': { ru: 'Результаты', be: 'Вынікі', en: 'Results' },
  'quick.start': { ru: 'Начните вводить название', be: 'Пачніце ўводзіць назву', en: 'Start typing a name' },
  'quick.decks': { ru: 'Колоды', be: 'Калоды', en: 'Decks' },
  'quick.groups': { ru: 'Группы', be: 'Групы', en: 'Groups' },
  'quick.everywhere': { ru: 'Поиск везде', be: 'Пошук усюды', en: 'Search everywhere' },
  'quick.searchFor': {
    ru: 'Искать «{q}» в колодах, карточках и сообщениях',
    be: 'Шукаць «{q}» у калодах, картках і паведамленнях',
    en: 'Search “{q}” in decks, cards and messages',
  },

  // 404 и сбой
  'notFound.title': { ru: 'Страница не найдена', be: 'Старонка не знойдзена', en: 'Page not found' },
  'notFound.text': {
    ru: 'Возможно, ссылка устарела или в адресе опечатка.',
    be: 'Магчыма, спасылка састарэла або ў адрасе памылка.',
    en: 'The link may be out of date, or there is a typo in the address.',
  },
  'crash.title': { ru: 'Что-то пошло не так', be: 'Нешта пайшло не так', en: 'Something went wrong' },
  'crash.text': {
    ru: 'Страница не смогла отобразиться. Обычно помогает обновить её. Мы уже получили отчёт об ошибке.',
    be: 'Старонка не змагла адлюстравацца. Звычайна дапамагае абнавіць яе. Мы ўжо атрымалі справаздачу пра памылку.',
    en: "The page couldn't be displayed. Refreshing it usually helps. We've already received an error report.",
  },
  'crash.reload': { ru: 'Обновить страницу', be: 'Абнавіць старонку', en: 'Reload the page' },
};
