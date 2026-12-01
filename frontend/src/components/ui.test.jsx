import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { Button, Field, InfoTip, Segmented } from './ui';

const future = { v7_startTransition: true, v7_relativeSplatPath: true };

describe('Button', () => {
  it('пока идёт загрузка, кнопку нельзя нажать, даже если передали disabled={false}', () => {
    render(
      <Button loading disabled={false}>
        Сохранить
      </Button>,
    );
    expect(screen.getByRole('button', { name: 'Сохранить' })).toBeDisabled();
  });

  it('кнопка-ссылка с disabled становится обычной неактивной кнопкой', () => {
    render(
      <MemoryRouter future={future}>
        <Button to="/study/1" disabled>
          Учить
        </Button>
      </MemoryRouter>,
    );
    expect(screen.queryByRole('link')).toBeNull();
    expect(screen.getByRole('button', { name: 'Учить' })).toBeDisabled();
  });

  it('без disabled кнопка-ссылка — настоящая ссылка', () => {
    render(
      <MemoryRouter future={future}>
        <Button to="/study/1">Учить</Button>
      </MemoryRouter>,
    );
    expect(screen.getByRole('link', { name: 'Учить' })).toHaveAttribute('href', '/study/1');
  });
});

describe('Segmented', () => {
  it('отмечает выбранный вариант для экранного диктора', () => {
    render(
      <Segmented
        label="Тема"
        value="dark"
        onChange={() => {}}
        options={[
          { value: 'light', label: 'Светлая' },
          { value: 'dark', label: 'Тёмная' },
        ]}
      />,
    );
    expect(screen.getByRole('radio', { name: 'Тёмная' })).toHaveAttribute('aria-checked', 'true');
    expect(screen.getByRole('radio', { name: 'Светлая' })).toHaveAttribute('aria-checked', 'false');
  });
});

describe('InfoTip', () => {
  it('показывает подсказку при наведении и прячет по Esc', () => {
    render(<InfoTip>Сколько карточек показывать за день.</InfoTip>);
    const tip = screen.getByRole('tooltip', { hidden: true });
    expect(tip).not.toHaveClass('is-open');

    fireEvent.mouseEnter(screen.getByRole('button', { name: 'Подсказка' }).parentElement);
    expect(tip).toHaveClass('is-open');

    fireEvent.keyDown(document, { key: 'Escape' });
    expect(tip).not.toHaveClass('is-open');
  });

  it('открывается с клавиатуры: по фокусу на значке', () => {
    render(<InfoTip>Текст подсказки</InfoTip>);
    fireEvent.focus(screen.getByRole('button', { name: 'Подсказка' }));
    expect(screen.getByRole('tooltip')).toHaveClass('is-open');
  });
});

describe('Field', () => {
  it('подсказка поля спрятана в значок «i», но диктор читает её вместе с полем', () => {
    render(<Field label="Часовой пояс" hint="Когда у вас начинается новый день." />);
    const input = screen.getByLabelText('Часовой пояс');
    expect(input).toHaveAccessibleDescription('Когда у вас начинается новый день.');
    expect(screen.getByRole('button', { name: 'Подсказка' })).toBeInTheDocument();
  });
});
