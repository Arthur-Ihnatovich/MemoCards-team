import { describe, expect, it, vi } from 'vitest';
import { insertSnippet, insideMath } from './FormulaToolbar';

describe('insideMath: курсор внутри $…$?', () => {
  it.each([
    ['$x', 2, true],
    ['$x$ и ', 6, false],
    ['\\$ цена', 7, false], // экранированный доллар — не формула
  ])('%s, позиция %i → %s', (text, position, expected) => {
    expect(insideMath(text, position)).toBe(expected);
  });
});

describe('insertSnippet: вставка шаблона формулы', () => {
  const field = (value, start, end = start) => ({ selectionStart: start, selectionEnd: end, focus() {}, setSelectionRange() {} });

  it('вне формулы оборачивает в $…$, а степени даёт основание', () => {
    const onChange = vi.fn();
    insertSnippet(field('', 0), '', { insert: '^{|}', outside: 'x^{|}' }, onChange);
    expect(onChange).toHaveBeenCalledWith('$x^{}$');
  });

  it('внутри формулы вставляет как есть', () => {
    const onChange = vi.fn();
    insertSnippet(field('$a$', 2), '$a$', { insert: '^{|}', outside: 'x^{|}' }, onChange);
    expect(onChange).toHaveBeenCalledWith('$a^{}$');
  });

  it('выделенный текст попадает внутрь шаблона', () => {
    const onChange = vi.fn();
    insertSnippet(field('1 2', 0, 1), '1 2', { insert: '\\frac{|}{}' }, onChange);
    expect(onChange).toHaveBeenCalledWith('$\\frac{1}{}$ 2');
  });
});
