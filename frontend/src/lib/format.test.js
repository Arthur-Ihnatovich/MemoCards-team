import { afterEach, describe, expect, it } from 'vitest';
import { applyLanguage, translate } from '../i18n/core';
import { formatDay, formatSize, initials, percent, relativeTime } from './format';

describe('числа с окончаниями на трёх языках', () => {
  it.each([
    [1, '1 карточка'],
    [2, '2 карточки'],
    [5, '5 карточек'],
    [11, '11 карточек'],
    [21, '21 карточка'],
    [104, '104 карточки'],
    [112, '112 карточек'],
  ])('по-русски %i → %s', (n, text) => {
    expect(translate('ru', 'n.cards', { count: n })).toBe(text);
  });

  it.each([
    [1, '1 картка'],
    [3, '3 карткі'],
    [5, '5 картак'],
    [22, '22 карткі'],
  ])('па-беларуску %i → %s', (n, text) => {
    expect(translate('be', 'n.cards', { count: n })).toBe(text);
  });

  it('по-английски только две формы', () => {
    expect(translate('en', 'n.cards', { count: 1 })).toBe('1 card');
    expect(translate('en', 'n.cards', { count: 21 })).toBe('21 cards');
  });
});

describe('прочее форматирование', () => {
  afterEach(() => applyLanguage('ru', { remember: false }));

  it('relativeTime: только что и минуты назад', () => {
    expect(relativeTime(new Date())).toBe('только что');
    expect(relativeTime(new Date(Date.now() - 5 * 60_000))).toBe('5 мин назад');
  });

  it('даты и время на языке интерфейса', () => {
    applyLanguage('en', { remember: false });
    expect(relativeTime(new Date(Date.now() - 5 * 60_000))).toBe('5 min ago');
    expect(formatDay(new Date())).toBe('Today');
    applyLanguage('be', { remember: false });
    expect(formatDay(new Date())).toBe('Сёння');
  });

  it('размер файла', () => {
    expect(formatSize(512)).toBe('512 Б');
    expect(formatSize(1536)).toBe('1,5 КБ');
    applyLanguage('en', { remember: false });
    expect(formatSize(1536)).toBe('1.5 KB');
  });

  it('percent: доля → проценты, нет данных → тире', () => {
    expect(percent(0.874)).toBe('87%');
    expect(percent(null)).toBe('—');
  });

  it('initials: две буквы из имени', () => {
    expect(initials('Анна Котова')).toBe('АК');
    expect(initials('')).toBe('?');
  });
});
