// Языки интерфейса (задание 7/2): русский, белорусский, английский.
//
// Все надписи лежат в src/i18n/texts/*.js — по файлу на раздел, и у каждой строки сразу три языка:
//   'study.showAnswer': { ru: 'Показать ответ', be: 'Паказаць адказ', en: 'Show answer' }
// Так перевод невозможно забыть: тест i18n.test.js проверяет, что у каждого ключа есть все три языка.
//
// Этот файл — без React: его используют и компоненты (через useI18n), и обычный код
// (client.js отправляет язык серверу в заголовке Accept-Language, format.js пишет даты).
import admin from './texts/admin';
import auth from './texts/auth';
import chat from './texts/chat';
import common from './texts/common';
import decks from './texts/decks';
import groups from './texts/groups';
import landing from './texts/landing';
import messages from './texts/messages';
import profile from './texts/profile';
import quiz from './texts/quiz';
import rooms from './texts/rooms';
import search from './texts/search';
import shell from './texts/shell';
import study from './texts/study';

export const LANGUAGES = [
  { code: 'ru', label: 'Русский' },
  { code: 'be', label: 'Беларуская' },
  { code: 'en', label: 'English' },
];
export const CODES = LANGUAGES.map((l) => l.code);
export const DEFAULT_LANGUAGE = 'ru';

/** Все тексты одним словарём: ключ → { ru, be, en }. */
export const TEXTS = Object.assign(
  {},
  common,
  shell,
  auth,
  profile,
  chat,
  messages,
  study,
  decks,
  groups,
  quiz,
  rooms,
  search,
  admin,
  landing,
);

const STORAGE_KEY = 'memocards.lang';
const COOKIE_NAME = 'lang';

let current = DEFAULT_LANGUAGE;

/** Текущий язык — для кода вне React (заголовок запросов, даты). */
export const getLanguage = () => current;

/**
 * Перевести ключ на язык lang. params подставляются в {фигурные скобки}.
 * Если у строки есть формы числа ({ one, few, many, other }), форма выбирается по params.count
 * правилами языка: по-русски 1 карточка, 2 карточки, 5 карточек; по-английски 1 card, 2 cards.
 */
export function translate(lang, key, params) {
  const entry = TEXTS[key];
  if (!entry) {
    if (import.meta.env.DEV) console.warn(`i18n: нет текста для ключа «${key}»`);
    return key;
  }
  let text = entry[lang] ?? entry[DEFAULT_LANGUAGE];
  if (text && typeof text === 'object') {
    const form = new Intl.PluralRules(lang).select(Number(params?.count ?? 0));
    text = text[form] ?? text.other ?? text.many;
  }
  if (!params) return text;
  return text.replace(/\{(\w+)\}/g, (match, name) => (params[name] === undefined ? match : String(params[name])));
}

/** Перевод на текущий язык — для кода вне компонентов. В компонентах — useI18n().t */
export const t = (key, params) => translate(current, key, params);

function readCookie(name) {
  const part = document.cookie.split('; ').find((item) => item.startsWith(`${name}=`));
  return part ? decodeURIComponent(part.slice(name.length + 1)) : null;
}

function readStored() {
  try {
    return localStorage.getItem(STORAGE_KEY);
  } catch {
    return null; // приватный режим браузера
  }
}

/**
 * Язык при открытии сайта: cookie lang (её ставит сервер, когда человек выбрал язык),
 * затем сохранённый в этом браузере выбор, затем язык браузера, иначе русский.
 */
export function detectLanguage() {
  const saved = readCookie(COOKIE_NAME) || readStored();
  if (CODES.includes(saved)) return saved;
  const browser = navigator.languages?.length ? navigator.languages : [navigator.language];
  for (const tag of browser) {
    const code = String(tag || '')
      .slice(0, 2)
      .toLowerCase();
    if (CODES.includes(code)) return code;
  }
  return DEFAULT_LANGUAGE;
}

/** Выбирал ли человек язык в этом браузере сам (а не язык угадан по браузеру). */
export function hasSavedLanguage() {
  return CODES.includes(readCookie(COOKIE_NAME)) || CODES.includes(readStored());
}

/**
 * Включить язык: поставить <html lang> (по нему экранный диктор выбирает произношение)
 * и, если это выбор человека (remember), запомнить его в браузере.
 */
export function applyLanguage(lang, { remember = true } = {}) {
  if (!CODES.includes(lang)) return;
  current = lang;
  document.documentElement.lang = lang;
  if (!remember) return;
  try {
    localStorage.setItem(STORAGE_KEY, lang);
  } catch {
    /* не сохранилось — выбор действует до перезагрузки, а cookie с сервера всё равно останется */
  }
}
