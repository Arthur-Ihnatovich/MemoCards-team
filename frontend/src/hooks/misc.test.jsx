import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { useHotkeys } from './misc';

function Page({ onEnter, dialog = false }) {
  useHotkeys({ Enter: onEnter });
  return (
    <div>
      <button type="button">Не помню</button>
      {dialog && <div role="dialog" aria-modal="true" />}
    </div>
  );
}

describe('useHotkeys', () => {
  it('срабатывает, когда фокус не на кнопке', () => {
    const onEnter = vi.fn();
    render(<Page onEnter={onEnter} />);
    fireEvent.keyDown(document.body, { key: 'Enter' });
    expect(onEnter).toHaveBeenCalledTimes(1);
  });

  it('Enter на кнопке нажимает кнопку, а не горячую клавишу страницы', () => {
    const onEnter = vi.fn();
    render(<Page onEnter={onEnter} />);
    fireEvent.keyDown(screen.getByRole('button', { name: 'Не помню' }), { key: 'Enter' });
    expect(onEnter).not.toHaveBeenCalled();
  });

  it('зажатая клавиша срабатывает один раз, а не на каждый повтор', () => {
    const onEnter = vi.fn();
    render(<Page onEnter={onEnter} />);
    fireEvent.keyDown(document.body, { key: 'Enter' });
    fireEvent.keyDown(document.body, { key: 'Enter', repeat: true });
    fireEvent.keyDown(document.body, { key: 'Enter', repeat: true });
    expect(onEnter).toHaveBeenCalledTimes(1);
  });

  it('пока открыт диалог, клавиши страницы не работают', () => {
    const onEnter = vi.fn();
    render(<Page onEnter={onEnter} dialog />);
    fireEvent.keyDown(document.body, { key: 'Enter' });
    expect(onEnter).not.toHaveBeenCalled();
  });
});
