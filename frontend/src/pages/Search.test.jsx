// Подсветка найденных слов в результатах поиска (задание 7/3).
import { render } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { Highlight } from './Search';

describe('Highlight', () => {
  it('слова между \\u0002 и \\u0003 выделяются тегом <mark>', () => {
    const { container } = render(<Highlight text={'Пределы и \u0002производные\u0003 — таблица \u0002производных\u0003'} />);
    const marks = [...container.querySelectorAll('mark')].map((m) => m.textContent);
    expect(marks).toEqual(['производные', 'производных']);
    expect(container.textContent).toBe('Пределы и производные — таблица производных');
  });

  it('HTML из текста не выполняется: React выводит его как текст', () => {
    const { container } = render(<Highlight text={'<img src=x onerror=alert(1)> \u0002x\u0003'} />);
    expect(container.querySelector('img')).toBeNull();
  });
});
