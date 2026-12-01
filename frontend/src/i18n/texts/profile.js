// Профиль: имя и обучение, аватарка, почта, оформление, пароль.
export default {
  'profile.title': { ru: 'Профиль', be: 'Профіль', en: 'Profile' },
  'profile.adminTag': { ru: 'администратор', be: 'адміністратар', en: 'administrator' },
  'profile.since': { ru: 'с нами с {date}', be: 'з намі з {date}', en: 'with us since {date}' },
  'profile.toc.photo': { ru: 'Фото', be: 'Фота', en: 'Photo' },
  'profile.toc.study': { ru: 'Имя и обучение', be: 'Імя і навучанне', en: 'Name and study' },
  'profile.toc.email': { ru: 'Почта', be: 'Пошта', en: 'Email' },
  'profile.toc.look': { ru: 'Оформление', be: 'Афармленне', en: 'Appearance' },
  'profile.toc.password': { ru: 'Пароль', be: 'Пароль', en: 'Password' },

  // аватарка (задание 6/3)
  'profile.photo.upload': { ru: 'Загрузить фото', be: 'Загрузіць фота', en: 'Upload photo' },
  'profile.photo.change': { ru: 'Сменить фото', be: 'Змяніць фота', en: 'Change photo' },
  'profile.photo.remove': { ru: 'Убрать фото', be: 'Прыбраць фота', en: 'Remove photo' },
  'profile.photo.hint': {
    ru: 'PNG, JPEG или WebP. Фото обрежется до квадрата, его увидят участники ваших групп.',
    be: 'PNG, JPEG або WebP. Фота абрэжацца да квадрата, яго ўбачаць удзельнікі вашых груп.',
    en: 'PNG, JPEG or WebP. The photo is cropped to a square; members of your groups will see it.',
  },
  'profile.photo.saved': { ru: 'Фото обновлено', be: 'Фота абноўлена', en: 'Photo updated' },
  'profile.photo.removed': { ru: 'Фото убрано', be: 'Фота прыбрана', en: 'Photo removed' },
  'profile.photo.notImage': {
    ru: 'Это не картинка. Выберите PNG, JPEG или WebP.',
    be: 'Гэта не выява. Выберыце PNG, JPEG або WebP.',
    en: "That's not an image. Choose a PNG, JPEG or WebP file.",
  },

  // имя и обучение
  'profile.name': { ru: 'Имя', be: 'Імя', en: 'Name' },
  'profile.newPerDay': { ru: 'Новых карточек в день', be: 'Новых картак у дзень', en: 'New cards per day' },
  'profile.newPerDayHint': {
    ru: 'Сколько карточек, которые вы ещё не видели, добавлять в повторение каждый день.',
    be: 'Колькі картак, якіх вы яшчэ не бачылі, дадаваць у паўтарэнне кожны дзень.',
    en: "How many cards you haven't seen yet to add to your reviews each day.",
  },
  'profile.reviewsPerDay': { ru: 'Повторений в день', be: 'Паўтарэнняў у дзень', en: 'Reviews per day' },
  'profile.reviewsPerDayHint': {
    ru: 'Сколько знакомых карточек показывать за день. Если их больше, остальные перейдут на завтра.',
    be: 'Колькі знаёмых картак паказваць за дзень. Калі іх больш, астатнія пяройдуць на заўтра.',
    en: 'How many familiar cards to show per day. If there are more, the rest move to tomorrow.',
  },
  'profile.range500': { ru: 'Целое число от 0 до 500', be: 'Цэлы лік ад 0 да 500', en: 'A whole number from 0 to 500' },
  'profile.range5000': { ru: 'Целое число от 0 до 5000', be: 'Цэлы лік ад 0 да 5000', en: 'A whole number from 0 to 5000' },
  'profile.buttons': { ru: 'Кнопки при повторении', be: 'Кнопкі пры паўтарэнні', en: 'Review buttons' },
  'profile.buttonsHint': {
    ru: 'Двух кнопок «Не помню» и «Помню» достаточно. С четырьмя («Снова», «Трудно», «Хорошо», «Легко») можно ответить точнее.',
    be: 'Дзвюх кнопак «Не памятаю» і «Памятаю» дастаткова. З чатырма («Зноў», «Цяжка», «Добра», «Лёгка») можна адказаць дакладней.',
    en: 'Two buttons, “Forgot” and “Remembered”, are enough. With four (“Again”, “Hard”, “Good”, “Easy”) you can answer more precisely.',
  },
  'profile.two': { ru: 'Две', be: 'Дзве', en: 'Two' },
  'profile.four': { ru: 'Четыре', be: 'Чатыры', en: 'Four' },
  'profile.timezone': { ru: 'Часовой пояс', be: 'Часавы пояс', en: 'Time zone' },
  'profile.timezoneHint': {
    ru: 'По нему приложение понимает, когда у вас начинается новый день.',
    be: 'Па ім праграма разумее, калі ў вас пачынаецца новы дзень.',
    en: 'It tells the app when your new day begins.',
  },
  'profile.popularZones': { ru: 'Часто выбирают', be: 'Часта выбіраюць', en: 'Popular' },
  'profile.allZones': { ru: 'Все', be: 'Усе', en: 'All' },
  'profile.saved': { ru: 'Настройки сохранены', be: 'Налады захаваны', en: 'Settings saved' },

  // почта
  'profile.email.current': { ru: 'Сейчас: {email}', be: 'Цяпер: {email}', en: 'Current: {email}' },
  'profile.email.verified': { ru: 'подтверждена', be: 'пацверджана', en: 'confirmed' },
  'profile.email.change': { ru: 'Сменить почту', be: 'Змяніць пошту', en: 'Change email' },
  'profile.email.step1': {
    ru: 'На новый адрес придёт код. Почта сменится, когда вы его введёте.',
    be: 'На новы адрас прыйдзе код. Пошта зменіцца, калі вы яго ўвядзеце.',
    en: 'A code will be sent to the new address. The email changes once you enter it.',
  },
  'profile.email.step2': {
    ru: 'Код отправлен на {email}. Введите его, чтобы сменить почту.',
    be: 'Код адпраўлены на {email}. Увядзіце яго, каб змяніць пошту.',
    en: 'The code was sent to {email}. Enter it to change your email.',
  },
  'profile.email.changed': {
    ru: 'Почта изменена. Входите с новым адресом.',
    be: 'Пошта зменена. Уваходзьце з новым адрасам.',
    en: 'Email changed. Sign in with the new address from now on.',
  },

  // оформление
  'profile.theme': { ru: 'Тема', be: 'Тэма', en: 'Theme' },
  'profile.theme.light': { ru: 'Светлая', be: 'Светлая', en: 'Light' },
  'profile.theme.dark': { ru: 'Тёмная', be: 'Цёмная', en: 'Dark' },
  'profile.theme.system': { ru: 'Как в системе', be: 'Як у сістэме', en: 'System' },
  'profile.color': { ru: 'Цвет', be: 'Колер', en: 'Color' },
  'profile.color.blue': { ru: 'Синий', be: 'Сіні', en: 'Blue' },
  'profile.color.cherry': { ru: 'Вишнёвый', be: 'Вішнёвы', en: 'Cherry' },

  // пароль
  'profile.currentPassword': { ru: 'Текущий пароль', be: 'Цяперашні пароль', en: 'Current password' },
  'profile.newPassword': { ru: 'Новый пароль', be: 'Новы пароль', en: 'New password' },
  'profile.newPasswordHint': {
    ru: 'Не меньше 8 символов. Нужны и буквы, и цифры.',
    be: 'Не менш за 8 сімвалаў. Патрэбны і літары, і лічбы.',
    en: 'At least 8 characters, with both letters and digits.',
  },
  'profile.repeatPassword': { ru: 'Новый пароль ещё раз', be: 'Новы пароль яшчэ раз', en: 'New password again' },
  'profile.passwordsDiffer': { ru: 'Пароли не совпадают', be: 'Паролі не супадаюць', en: "The passwords don't match" },
  'profile.minEight': { ru: 'Минимум 8 символов', be: 'Мінімум 8 сімвалаў', en: 'At least 8 characters' },
  'profile.changePassword': { ru: 'Сменить пароль', be: 'Змяніць пароль', en: 'Change password' },
  'profile.passwordChanged': {
    ru: 'Пароль изменён. На других устройствах нужно войти заново.',
    be: 'Пароль зменены. На іншых прыладах трэба ўвайсці зноў.',
    en: 'Password changed. You will need to sign in again on other devices.',
  },
};
