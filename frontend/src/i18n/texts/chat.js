// Чат: лента сообщений, поле ввода, вложения (общие для групп и личных сообщений).
export default {
  'chat.messages': { ru: 'Сообщения', be: 'Паведамленні', en: 'Messages' },
  'chat.loadEarlier': {
    ru: 'Показать более ранние сообщения',
    be: 'Паказаць больш раннія паведамленні',
    en: 'Show earlier messages',
  },
  'chat.empty.title': { ru: 'Здесь пока тихо', be: 'Тут пакуль ціха', en: "It's quiet here for now" },
  // после этого текста на странице показан пример формулы
  'chat.empty.text': {
    ru: 'Напишите первое сообщение. Формулы пишутся в долларах:',
    be: 'Напішыце першае паведамленне. Формулы пішуцца ў доларах:',
    en: 'Write the first message. Formulas go between dollar signs:',
  },
  'chat.deleted': { ru: 'Сообщение удалено', be: 'Паведамленне выдалена', en: 'Message deleted' },
  'chat.deletedUser': { ru: 'Удалённый пользователь', be: 'Выдалены карыстальнік', en: 'Deleted user' },
  'chat.sending': { ru: 'отправляется…', be: 'адпраўляецца…', en: 'sending…' },
  'chat.notSent': { ru: 'Не отправлено: {reason}.', be: 'Не адпраўлена: {reason}.', en: 'Not sent: {reason}.' },
  'chat.retry': { ru: 'Повторить', be: 'Паўтарыць', en: 'Retry' },
  'chat.delete': { ru: 'Удалить', be: 'Выдаліць', en: 'Delete' },
  'chat.deleteMessage': { ru: 'Удалить сообщение', be: 'Выдаліць паведамленне', en: 'Delete message' },
  'chat.deleteConfirm': { ru: 'Удалить сообщение?', be: 'Выдаліць паведамленне?', en: 'Delete this message?' },
  'chat.deleteGroupText': {
    ru: 'У всех участников вместо него появится «Сообщение удалено».',
    be: 'У ўсіх удзельнікаў замест яго з’явіцца «Паведамленне выдалена».',
    en: 'Everyone will see “Message deleted” instead.',
  },
  'chat.deleteDirectText': {
    ru: 'У собеседника вместо него появится «Сообщение удалено».',
    be: 'У суразмоўцы замест яго з’явіцца «Паведамленне выдалена».',
    en: 'The other person will see “Message deleted” instead.',
  },
  'chat.sent': { ru: 'Отправлено', be: 'Адпраўлена', en: 'Sent' },
  'chat.read': { ru: 'Прочитано', be: 'Прачытана', en: 'Read' },

  // вложения
  'chat.cardFrom': { ru: 'Карточка · {deck}', be: 'Картка · {deck}', en: 'Card · {deck}' },
  'chat.openDeck': { ru: 'Открыть колоду', be: 'Адкрыць калоду', en: 'Open deck' },
  'chat.openImage': { ru: 'Открыть картинку {name}', be: 'Адкрыць выяву {name}', en: 'Open image {name}' },
  'chat.download': { ru: 'Скачать {name}', be: 'Спампаваць {name}', en: 'Download {name}' },
  'chat.attach': { ru: 'Прикрепить', be: 'Прымацаваць', en: 'Attach' },
  'chat.attachFile': { ru: 'Файл или картинку', be: 'Файл або выяву', en: 'File or image' },
  'chat.attachCard': { ru: 'Карточку из колоды', be: 'Картку з калоды', en: 'Card from a deck' },
  'chat.removeAttachment': { ru: 'Убрать вложение', be: 'Прыбраць укладанне', en: 'Remove attachment' },
  'chat.uploading': { ru: 'Загружается…', be: 'Загружаецца…', en: 'Uploading…' },
  'chat.shareCard': { ru: 'Поделиться карточкой', be: 'Падзяліцца карткай', en: 'Share a card' },
  'chat.otherDeck': { ru: 'Другая колода', be: 'Іншая калода', en: 'Another deck' },
  'chat.noDecks.title': { ru: 'Колод пока нет', be: 'Калод пакуль няма', en: 'No decks yet' },
  'chat.noDecks.text': {
    ru: 'Создайте колоду или поделитесь своей с группой, и карточку можно будет отправить в чат.',
    be: 'Стварыце калоду або падзяліцеся сваёй з групай, і картку можна будзе адправіць у чат.',
    en: 'Create a deck or share one with the group, and you will be able to send a card to the chat.',
  },
  'chat.deckEmpty': { ru: 'В колоде пока нет карточек', be: 'У калодзе пакуль няма картак', en: 'This deck has no cards yet' },

  // поле ввода
  'chat.placeholder': { ru: 'Сообщение… Формулы: $x^2$', be: 'Паведамленне… Формулы: $x^2$', en: 'Message… Formulas: $x^2$' },
  'chat.input': { ru: 'Сообщение', be: 'Паведамленне', en: 'Message' },
  'chat.send': { ru: 'Отправить', be: 'Адправіць', en: 'Send' },
  'chat.enterHint': {
    ru: 'отправляет сообщение,',
    be: 'адпраўляе паведамленне,',
    en: 'sends the message,',
  },
  'chat.shiftEnterHint': { ru: 'переносит строку', be: 'пераносіць радок', en: 'adds a new line' },
  'chat.pasteHint': {
    ru: 'Картинку можно вставить из буфера обмена (Ctrl+V).',
    be: 'Выяву можна ўставіць з буфера абмену (Ctrl+V).',
    en: 'You can paste an image from the clipboard (Ctrl+V).',
  },
  'chat.typingOne': { ru: '{names} печатает…', be: '{names} піша…', en: '{names} is typing…' },
  'chat.typingMany': { ru: '{names} печатают…', be: '{names} пішуць…', en: '{names} are typing…' },
  'chat.connecting': { ru: 'Подключаемся…', be: 'Падключаемся…', en: 'Connecting…' },
  'chat.offline': {
    ru: 'Нет соединения, переподключаемся. Сообщения уйдут обычным запросом.',
    be: 'Няма злучэння, перападключаемся. Паведамленні пойдуць звычайным запытам.',
    en: 'No connection, reconnecting. Messages will be sent with a regular request.',
  },

  // системные события группы (сервер присылает событие, а фразу пишет клиент на языке интерфейса)
  'chat.event.group_created': {
    ru: '{name} создал(а) группу «{group}»',
    be: '{name} стварыў(-ла) групу «{group}»',
    en: '{name} created the group “{group}”',
  },
  'chat.event.member_joined': {
    ru: '{name} вступил(а) в группу',
    be: '{name} уступіў(-ла) у групу',
    en: '{name} joined the group',
  },
  'chat.event.member_left': { ru: '{name} покинул(а) группу', be: '{name} пакінуў(-ла) групу', en: '{name} left the group' },
  'chat.event.member_removed': {
    ru: '{name} исключён(а) из группы',
    be: '{name} выключаны(-ая) з групы',
    en: '{name} was removed from the group',
  },
  'chat.event.deck_shared': {
    ru: '{name} добавил(а) колоду «{deck}»',
    be: '{name} дадаў(-ла) калоду «{deck}»',
    en: '{name} added the deck “{deck}”',
  },
  'chat.event.deck_unshared': {
    ru: '{name} убрал(а) колоду «{deck}»',
    be: '{name} прыбраў(-ла) калоду «{deck}»',
    en: '{name} removed the deck “{deck}”',
  },
  'chat.event.room_opened': {
    ru: '{name} открыл(а) соревнование по колоде «{deck}»',
    be: '{name} адкрыў(-ла) спаборніцтва па калодзе «{deck}»',
    en: '{name} opened a contest on “{deck}”',
  },
  'chat.event.room_finished': {
    ru: {
      one: 'Соревнование по колоде «{deck}» закончилось. Победил(а) {name}: {count} очко',
      few: 'Соревнование по колоде «{deck}» закончилось. Победил(а) {name}: {count} очка',
      many: 'Соревнование по колоде «{deck}» закончилось. Победил(а) {name}: {count} очков',
      other: 'Соревнование по колоде «{deck}» закончилось. Победил(а) {name}: {count} очка',
    },
    be: {
      one: 'Спаборніцтва па калодзе «{deck}» скончылася. Перамог(-ла) {name}: {count} ачко',
      few: 'Спаборніцтва па калодзе «{deck}» скончылася. Перамог(-ла) {name}: {count} ачкі',
      many: 'Спаборніцтва па калодзе «{deck}» скончылася. Перамог(-ла) {name}: {count} ачкоў',
      other: 'Спаборніцтва па калодзе «{deck}» скончылася. Перамог(-ла) {name}: {count} ачка',
    },
    en: {
      one: 'The contest on “{deck}” is over. {name} won with {count} point',
      other: 'The contest on “{deck}” is over. {name} won with {count} points',
    },
  },
  'chat.event.room_no_winner': {
    ru: 'Соревнование по колоде «{deck}» закончилось. Верных ответов не было',
    be: 'Спаборніцтва па калодзе «{deck}» скончылася. Правільных адказаў не было',
    en: 'The contest on “{deck}” is over. Nobody answered correctly',
  },
  'chat.roomOpen': { ru: 'Войти в комнату', be: 'Увайсці ў пакой', en: 'Join the room' },
  'chat.roomResults': { ru: 'Итоги', be: 'Вынікі', en: 'Results' },
};
