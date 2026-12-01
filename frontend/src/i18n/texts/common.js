// Общие слова и сообщения: кнопки, загрузка, ошибки, время, числа с окончаниями.
// Формат строки: ключ → { ru, be, en }. Формы числа: { one, few, many, other } (по-английски хватает one и other).
export default {
  'common.save': { ru: 'Сохранить', be: 'Захаваць', en: 'Save' },
  'common.cancel': { ru: 'Отмена', be: 'Скасаваць', en: 'Cancel' },
  'common.close': { ru: 'Закрыть', be: 'Закрыць', en: 'Close' },
  'common.delete': { ru: 'Удалить', be: 'Выдаліць', en: 'Delete' },
  'common.edit': { ru: 'Изменить', be: 'Змяніць', en: 'Edit' },
  'common.retry': { ru: 'Повторить', be: 'Паўтарыць', en: 'Try again' },
  'common.confirm': { ru: 'Подтвердить', be: 'Пацвердзіць', en: 'Confirm' },
  'common.confirmTitle': { ru: 'Подтвердите действие', be: 'Пацвердзіце дзеянне', en: 'Please confirm' },
  'common.loading': { ru: 'Загрузка…', be: 'Загрузка…', en: 'Loading…' },
  'common.hint': { ru: 'Подсказка', be: 'Падказка', en: 'Hint' },
  'common.hide': { ru: 'Скрыть', be: 'Схаваць', en: 'Hide' },
  'common.show': { ru: 'Показать', be: 'Паказаць', en: 'Show' },
  'common.more': { ru: 'Ещё', be: 'Яшчэ', en: 'More' },
  'common.back': { ru: 'Назад', be: 'Назад', en: 'Back' },
  'common.next': { ru: 'Дальше', be: 'Далей', en: 'Next' },
  'common.toHome': { ru: 'На главную', be: 'На галоўную', en: 'Go to home page' },
  'common.notFound': { ru: 'Не найдено', be: 'Не знойдзена', en: 'Not found' },
  'common.loadFailed': { ru: 'Не удалось загрузить данные', be: 'Не атрымалася загрузіць даныя', en: "Couldn't load the data" },
  'common.tryAgain': { ru: 'Попробуйте ещё раз.', be: 'Паспрабуйце яшчэ раз.', en: 'Please try again.' },
  'common.pageOf': { ru: 'Страница {page} из {pages}', be: 'Старонка {page} з {pages}', en: 'Page {page} of {pages}' },
  'common.pages': { ru: 'Страницы', be: 'Старонкі', en: 'Pages' },
  'common.onThisPage': { ru: 'На этой странице', be: 'На гэтай старонцы', en: 'On this page' },
  'common.closeNotice': { ru: 'Закрыть уведомление', be: 'Закрыць апавяшчэнне', en: 'Close notification' },
  'common.question': { ru: 'Вопрос', be: 'Пытанне', en: 'Question' },
  'common.answer': { ru: 'Ответ', be: 'Адказ', en: 'Answer' },
  'common.empty': { ru: 'Пусто', be: 'Пуста', en: 'Empty' },
  'common.you': { ru: 'вы', be: 'вы', en: 'you' },
  'common.or': { ru: 'или', be: 'або', en: 'or' },
  'common.actions': { ru: 'Действия', be: 'Дзеянні', en: 'Actions' },
  // в коротких превью сообщений формула и код заменяются словом в скобках: «Ответ: [формула]»
  'common.formulaWord': { ru: 'формула', be: 'формула', en: 'formula' },
  'common.codeWord': { ru: 'код', be: 'код', en: 'code' },
  'common.networkError': {
    ru: 'Нет связи с сервером. Проверьте подключение и что backend запущен.',
    be: 'Няма сувязі з серверам. Праверце падключэнне і ці запушчаны backend.',
    en: "Can't reach the server. Check your connection and that the backend is running.",
  },
  'common.signInRequired': { ru: 'Требуется вход', be: 'Трэба ўвайсці', en: 'Please sign in' },
  'common.sessionExpired': { ru: 'Сессия истекла', be: 'Сесія скончылася', en: 'Your session has expired' },
  'common.httpError': { ru: 'Ошибка {status}', be: 'Памылка {status}', en: 'Error {status}' },
  'common.minChars': { ru: 'Минимум {n} символа', be: 'Мінімум {n} сімвалы', en: 'At least {n} characters' },
  'common.emailHint': {
    ru: 'Введите адрес почты, например name@mail.ru',
    be: 'Увядзіце адрас пошты, напрыклад name@mail.ru',
    en: 'Enter an email address, for example name@mail.com',
  },

  // --- время ---
  'time.today': { ru: 'Сегодня', be: 'Сёння', en: 'Today' },
  'time.yesterday': { ru: 'Вчера', be: 'Учора', en: 'Yesterday' },
  'time.justNow': { ru: 'только что', be: 'толькі што', en: 'just now' },
  'time.minutesAgo': { ru: '{n} мин назад', be: '{n} хв таму', en: '{n} min ago' },

  // --- числа с окончаниями ---
  'n.cards': {
    ru: { one: '{count} карточка', few: '{count} карточки', many: '{count} карточек', other: '{count} карточки' },
    be: { one: '{count} картка', few: '{count} карткі', many: '{count} картак', other: '{count} карткі' },
    en: { one: '{count} card', other: '{count} cards' },
  },
  'n.days': {
    ru: { one: '{count} день', few: '{count} дня', many: '{count} дней', other: '{count} дня' },
    be: { one: '{count} дзень', few: '{count} дні', many: '{count} дзён', other: '{count} дня' },
    en: { one: '{count} day', other: '{count} days' },
  },
  'n.members': {
    ru: { one: '{count} участник', few: '{count} участника', many: '{count} участников', other: '{count} участника' },
    be: { one: '{count} удзельнік', few: '{count} удзельнікі', many: '{count} удзельнікаў', other: '{count} удзельніка' },
    en: { one: '{count} member', other: '{count} members' },
  },
  'n.answers': {
    ru: { one: '{count} ответ', few: '{count} ответа', many: '{count} ответов', other: '{count} ответа' },
    be: { one: '{count} адказ', few: '{count} адказы', many: '{count} адказаў', other: '{count} адказу' },
    en: { one: '{count} answer', other: '{count} answers' },
  },
  'n.messages': {
    ru: { one: '{count} сообщение', few: '{count} сообщения', many: '{count} сообщений', other: '{count} сообщения' },
    be: {
      one: '{count} паведамленне',
      few: '{count} паведамленні',
      many: '{count} паведамленняў',
      other: '{count} паведамлення',
    },
    en: { one: '{count} message', other: '{count} messages' },
  },
  'n.new': {
    ru: { one: '{count} новая', few: '{count} новые', many: '{count} новых', other: '{count} новой' },
    be: { one: '{count} новая', few: '{count} новыя', many: '{count} новых', other: '{count} новай' },
    en: { one: '{count} new', other: '{count} new' },
  },
};
