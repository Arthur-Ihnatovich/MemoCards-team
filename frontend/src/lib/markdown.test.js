import { describe, expect, it } from 'vitest';
import { groupNumbers, plainPreview, renderMarkdown } from './markdown';

describe('renderMarkdown: текст карточки с формулами', () => {
  it('формула в строке рисуется KaTeX', () => {
    const { html, errors } = renderMarkdown('Производная $x^2$');
    expect(html).toContain('class="katex"');
    expect(errors).toEqual([]);
  });

  it('формула блоком $$…$$', () => {
    expect(renderMarkdown('$$\\int_0^1 x\\,dx$$').html).toContain('katex-display');
  });

  it('«$5 и $10» — это деньги, а не формула', () => {
    expect(renderMarkdown('Цена $5 и $10').html).not.toContain('katex');
  });

  it('число в степени и индексе целиком: $x^10$ рисуется как $x^{10}$', () => {
    expect(renderMarkdown('$x^10$').html).toBe(renderMarkdown('$x^{10}$').html);
    expect(renderMarkdown('$a_12$').html).toBe(renderMarkdown('$a_{12}$').html);
    expect(renderMarkdown('$x^-1$').html).toBe(renderMarkdown('$x^{-1}$').html);
  });

  it('groupNumbers не трогает одну цифру, готовые скобки и \\_', () => {
    expect(groupNumbers('x^2')).toBe('x^2');
    expect(groupNumbers('x^{10}')).toBe('x^{10}');
    expect(groupNumbers('\\_12')).toBe('\\_12');
  });

  it('ошибка в формуле не ломает карточку и попадает в список ошибок', () => {
    const { html, errors } = renderMarkdown('$\\frac{1}{$');
    expect(html).toContain('math-error');
    expect(errors).toHaveLength(1);
  });

  it('HTML в тексте не выполняется (защита от XSS)', () => {
    const { html } = renderMarkdown('<script>alert(1)</script><img src=x onerror=alert(1)>');
    expect(html).not.toContain('<script>');
    expect(html).not.toContain('<img');
    expect(html).toContain('&lt;script&gt;');
  });

  it('внешние ссылки открываются в новой вкладке', () => {
    expect(renderMarkdown('https://example.com').html).toContain('rel="noopener noreferrer"');
  });
});

describe('plainPreview: короткий текст для списков', () => {
  it('заменяет формулы и обрезает длинное', () => {
    expect(plainPreview('Ответ: $x^2$')).toBe('Ответ: [формула]');
    expect(plainPreview('а'.repeat(200), 10)).toHaveLength(10);
  });
});
