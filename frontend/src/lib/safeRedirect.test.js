import { describe, expect, it } from 'vitest';
import { safeNext } from './safeRedirect';

describe('safeNext: куда вернуть после входа', () => {
  it.each(['/today', '/decks/42?tab=cards', '/join/K7QXMA2P'])('свой путь %s — можно', (path) => {
    expect(safeNext(path)).toBe(path);
  });

  it.each([null, '', 'https://evil.example', '//evil.example', '/\\evil.example', 'javascript:alert(1)'])(
    'чужой или странный адрес %s — на главную',
    (value) => {
      expect(safeNext(value)).toBe('/today');
    },
  );
});
