import { describe, expect, it } from 'vitest';
import { ICON_NAMES } from './Icon';

// исходники всех компонентов и страниц как текст — ищем в них icon="…" и icon: '…'
const sources = import.meta.glob('../**/*.jsx', { query: '?raw', import: 'default', eager: true });

describe('иконки', () => {
  it('все иконки, которые используются в коде, есть в Icon.jsx (нет опечаток)', () => {
    const used = new Set();
    for (const text of Object.values(sources)) {
      for (const match of text.matchAll(/\bicon(?:Right)?(?:=|:\s*)["']([a-z-]+)["']/g)) used.add(match[1]);
    }
    expect(used.size).toBeGreaterThan(20);
    const unknown = [...used].filter((name) => !ICON_NAMES.includes(name));
    expect(unknown).toEqual([]);
  });
});
