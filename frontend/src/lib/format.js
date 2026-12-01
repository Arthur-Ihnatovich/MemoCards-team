// Форматирование чисел и дат на языке интерфейса (русский, белорусский, английский).
// Язык берётся из i18n/core.js; числа с окончаниями — через t('n.cards', { count }).
import { getLanguage, t } from '../i18n/core';

// языки интерфейса → настройки Intl: английский британский — 24-часовое время и «17 November»
const LOCALES = { ru: 'ru-RU', be: 'be-BY', en: 'en-GB' };

const OPTIONS = {
  date: { day: 'numeric', month: 'long' },
  dateYear: { day: 'numeric', month: 'long', year: 'numeric' },
  time: { hour: '2-digit', minute: '2-digit' },
  short: { day: '2-digit', month: '2-digit', year: '2-digit' },
  weekday: { weekday: 'short' },
  month: { month: 'short' },
};

// Intl.DateTimeFormat создаётся долго — храним готовые форматтеры для каждого языка
const cache = new Map();

function formatter(kind) {
  const lang = getLanguage();
  const key = `${lang}:${kind}`;
  if (!cache.has(key)) cache.set(key, new Intl.DateTimeFormat(LOCALES[lang] ?? LOCALES.ru, OPTIONS[kind]));
  return cache.get(key);
}

export const toDate = (value) => (value instanceof Date ? value : new Date(value));

export function isSameDay(a, b) {
  return a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate();
}

/** «Сегодня», «Вчера», «17 ноября» или «17 ноября 2025 г.» (для прошлых лет). */
export function formatDay(value) {
  const date = toDate(value);
  const today = new Date();
  const yesterday = new Date(today);
  yesterday.setDate(today.getDate() - 1);
  if (isSameDay(date, today)) return t('time.today');
  if (isSameDay(date, yesterday)) return t('time.yesterday');
  return formatter(date.getFullYear() === today.getFullYear() ? 'date' : 'dateYear').format(date);
}

export const formatTime = (value) => formatter('time').format(toDate(value));
export const formatShort = (value) => formatter('short').format(toDate(value));
export const formatDate = (value) => formatter('dateYear').format(toDate(value));
export const weekday = (value) => formatter('weekday').format(toDate(value)).replace('.', '');
export const monthShort = (value) => formatter('month').format(toDate(value)).replace('.', '');

/** «только что», «5 мин назад», «14:05», «вчера, 23:48». */
export function relativeTime(value) {
  const date = toDate(value);
  const minutes = Math.round((Date.now() - date.getTime()) / 60000);
  if (minutes < 1) return t('time.justNow');
  if (minutes < 60) return t('time.minutesAgo', { n: minutes });
  if (isSameDay(date, new Date())) return formatTime(date);
  // «вчера, 23:48» — с маленькой буквы, как «только что» и «5 мин назад»
  return `${formatDay(date).toLowerCase()}, ${formatTime(date)}`;
}

/** Размер файла: «512 Б», «1,4 МБ» (по-английски «1.4 MB»). */
export function formatSize(bytes) {
  const lang = getLanguage();
  const units = lang === 'en' ? ['B', 'KB', 'MB'] : ['Б', 'КБ', 'МБ'];
  let value = bytes;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  const number = new Intl.NumberFormat(LOCALES[lang], { maximumFractionDigits: unit ? 1 : 0 }).format(value);
  return `${number} ${units[unit]}`;
}

export function initials(name = '') {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (!parts.length) return '?';
  return (parts[0][0] + (parts[1]?.[0] ?? '')).toUpperCase();
}

export const pad2 = (n) => String(n).padStart(2, '0');

export function percent(value) {
  return value == null ? '—' : `${Math.round(value * 100)}%`;
}

// дата YYYY-MM-DD в локальном времени (как приходит с сервера)
export function isoDay(date) {
  return `${date.getFullYear()}-${pad2(date.getMonth() + 1)}-${pad2(date.getDate())}`;
}

export function parseIsoDay(value) {
  const [y, m, d] = value.split('-').map(Number);
  return new Date(y, m - 1, d);
}
