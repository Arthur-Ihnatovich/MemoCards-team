// Вход, регистрация, подтверждение почты.
export default {
  'auth.login.title': { ru: 'Вход', be: 'Уваход', en: 'Sign in' },
  'auth.email': { ru: 'Email', be: 'Email', en: 'Email' },
  'auth.password': { ru: 'Пароль', be: 'Пароль', en: 'Password' },
  'auth.name': { ru: 'Имя', be: 'Імя', en: 'Name' },
  'auth.enterPassword': { ru: 'Введите пароль', be: 'Увядзіце пароль', en: 'Enter your password' },
  'auth.submitLogin': { ru: 'Войти', be: 'Увайсці', en: 'Sign in' },
  'auth.noAccount': { ru: 'Ещё нет аккаунта?', be: 'Яшчэ няма акаўнта?', en: "Don't have an account yet?" },
  'auth.toRegister': { ru: 'Зарегистрируйтесь', be: 'Зарэгіструйцеся', en: 'Sign up' },
  'auth.register.title': { ru: 'Регистрация', be: 'Рэгістрацыя', en: 'Sign up' },
  'auth.nameHint': {
    ru: 'Это имя увидят участники ваших учебных групп.',
    be: 'Гэтае імя ўбачаць удзельнікі вашых навучальных груп.',
    en: 'Members of your study groups will see this name.',
  },
  'auth.passwordRules': { ru: 'Требования к паролю', be: 'Патрабаванні да пароля', en: 'Password requirements' },
  'auth.rule.length': { ru: 'не меньше 8 символов', be: 'не менш за 8 сімвалаў', en: 'at least 8 characters' },
  'auth.rule.mix': {
    ru: 'есть хотя бы одна буква и одна цифра',
    be: 'ёсць хоць бы адна літара і адна лічба',
    en: 'at least one letter and one digit',
  },
  'auth.passwordBad': {
    ru: 'Пароль не подходит под правила ниже',
    be: 'Пароль не адпавядае правілам ніжэй',
    en: "The password doesn't meet the rules below",
  },
  'auth.submitRegister': { ru: 'Создать аккаунт', be: 'Стварыць акаўнт', en: 'Create account' },
  'auth.haveAccount': { ru: 'Уже есть аккаунт?', be: 'Ужо ёсць акаўнт?', en: 'Already have an account?' },
  'auth.toLogin': { ru: 'Войдите', be: 'Увайдзіце', en: 'Sign in' },
  'auth.welcome': { ru: 'Добро пожаловать, {name}!', be: 'Сардэчна запрашаем, {name}!', en: 'Welcome, {name}!' },

  // почему пришлось выйти
  'auth.lost.blocked': {
    ru: 'Аккаунт заблокирован администратором.',
    be: 'Акаўнт заблакаваны адміністратарам.',
    en: 'Your account was blocked by an administrator.',
  },
  'auth.lost.reused': {
    ru: 'Сессия завершена из соображений безопасности. Войдите снова.',
    be: 'Сесія завершана з меркаванняў бяспекі. Увайдзіце зноў.',
    en: 'Your session was ended for security reasons. Please sign in again.',
  },
  'auth.lost.expired': {
    ru: 'Сессия истекла. Войдите снова.',
    be: 'Сесія скончылася. Увайдзіце зноў.',
    en: 'Your session expired. Please sign in again.',
  },
  'auth.lost.other': {
    ru: 'Сессия завершена. Войдите снова.',
    be: 'Сесія завершана. Увайдзіце зноў.',
    en: 'Your session has ended. Please sign in again.',
  },

  // подтверждение почты (задание 6/3)
  'verify.title': { ru: 'Подтвердите почту', be: 'Пацвердзіце пошту', en: 'Confirm your email' },
  'verify.sent': {
    ru: 'Мы отправили код на {email}. Введите его здесь.',
    be: 'Мы адправілі код на {email}. Увядзіце яго тут.',
    en: 'We sent a code to {email}. Enter it here.',
  },
  'verify.code': { ru: 'Код из письма', be: 'Код з ліста', en: 'Code from the email' },
  'verify.codeHint': {
    ru: 'Шесть цифр. Код действует 15 минут. Письмо может попасть в «Спам».',
    be: 'Шэсць лічбаў. Код дзейнічае 15 хвілін. Ліст можа трапіць у «Спам».',
    en: 'Six digits. The code is valid for 15 minutes. Check your spam folder too.',
  },
  'verify.codeShort': { ru: 'В коде шесть цифр', be: 'У кодзе шэсць лічбаў', en: 'The code has six digits' },
  'verify.submit': { ru: 'Подтвердить', be: 'Пацвердзіць', en: 'Confirm' },
  'verify.resend': { ru: 'Отправить код ещё раз', be: 'Адправіць код яшчэ раз', en: 'Send the code again' },
  'verify.resendIn': { ru: 'Новый код через {seconds} с', be: 'Новы код праз {seconds} с', en: 'New code in {seconds} s' },
  'verify.resent': {
    ru: 'Новый код отправлен на {email}',
    be: 'Новы код адпраўлены на {email}',
    en: 'A new code was sent to {email}',
  },
  'verify.wrongEmail': { ru: 'Ошиблись в адресе?', be: 'Памыліліся ў адрасе?', en: 'Wrong address?' },
  'verify.changeEmail': { ru: 'Изменить почту', be: 'Змяніць пошту', en: 'Change email' },
  'verify.newEmail': { ru: 'Новая почта', be: 'Новая пошта', en: 'New email' },
  'verify.passwordForChange': { ru: 'Ваш пароль', be: 'Ваш пароль', en: 'Your password' },
  'verify.sendToNew': { ru: 'Отправить код', be: 'Адправіць код', en: 'Send code' },
  'verify.done': { ru: 'Почта подтверждена', be: 'Пошта пацверджана', en: 'Email confirmed' },
  'verify.changedDone': { ru: 'Новая почта подтверждена', be: 'Новая пошта пацверджана', en: 'Your new email is confirmed' },
  'verify.doneText': {
    ru: 'Аккаунт {email} активирован. Можно учиться.',
    be: 'Акаўнт {email} актываваны. Можна вучыцца.',
    en: 'The account {email} is now active. Happy studying!',
  },
  'verify.changedText': {
    ru: 'Теперь для входа используйте {email}.',
    be: 'Цяпер для ўваходу выкарыстоўвайце {email}.',
    en: 'Use {email} to sign in from now on.',
  },
  'verify.continue': { ru: 'Продолжить', be: 'Працягнуць', en: 'Continue' },
  'verify.checking': { ru: 'Проверяем ссылку…', be: 'Правяраем спасылку…', en: 'Checking the link…' },
  'verify.linkFailed': { ru: 'Ссылка не подошла', be: 'Спасылка не падышла', en: "The link didn't work" },
  'verify.enterCodeInstead': { ru: 'Ввести код', be: 'Увесці код', en: 'Enter the code' },
};
