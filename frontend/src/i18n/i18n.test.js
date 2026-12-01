// Проверки словаря переводов (задание 7/2): ни одна надпись не останется без перевода.
import { describe, expect, it } from 'vitest';
import { CODES, TEXTS, detectLanguage, translate } from './core';

// подстановки вида {name} в строке
const placeholders = (text) => [...String(text).matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort();

// у формы числа может не быть {count} (например, «новая» без числа), поэтому сравниваем по форме «other»/«many»
const sample = (value) => (typeof value === 'object' ? (value.other ?? value.many ?? Object.values(value)[0]) : value);

describe('словарь переводов', () => {
  const keys = Object.keys(TEXTS);

  it('у каждой строки есть все три языка', () => {
    const missing = keys.flatMap((key) => CODES.filter((lang) => !TEXTS[key][lang]).map((lang) => `${key} (${lang})`));
    expect(missing).toEqual([]);
  });

  it('во всех языках одни и те же подстановки', () => {
    const broken = keys.filter((key) => {
      const ru = placeholders(sample(TEXTS[key].ru));
      return CODES.some((lang) => placeholders(sample(TEXTS[key][lang])).join() !== ru.join());
    });
    expect(broken).toEqual([]);
  });

  it('у форм числа есть все нужные формы языка', () => {
    const needs = { ru: ['one', 'few', 'many'], be: ['one', 'few', 'many'], en: ['one', 'other'] };
    const broken = keys.filter((key) =>
      CODES.some((lang) => {
        const value = TEXTS[key][lang];
        return typeof value === 'object' && needs[lang].some((form) => !value[form]);
      }),
    );
    expect(broken).toEqual([]);
  });

  it('подставляет значения и не теряет неизвестные', () => {
    expect(translate('en', 'today.studyDeck', { title: 'Calculus' })).toBe('Study “Calculus”');
    expect(translate('be', 'auth.welcome', {})).toBe('Сардэчна запрашаем, {name}!');
    expect(translate('ru', 'no.such.key')).toBe('no.such.key');
  });
});

describe('язык при открытии сайта', () => {
  it('сохранённый выбор главнее языка браузера', () => {
    localStorage.setItem('memocards.lang', 'be');
    expect(detectLanguage()).toBe('be');
  });

  it('без выбора — язык браузера, иначе русский', () => {
    // в тестах браузер «английский» (jsdom): navigator.language = en-US
    expect(detectLanguage()).toBe('en');
  });
});
