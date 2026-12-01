// Экран повторения целиком, без сервера: API подменён (vi.mock), ответы сервера заданы в тесте.
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as api from '../api/endpoints';
import Study from './Study';

const toast = vi.hoisted(() => ({ success: vi.fn(), error: vi.fn(), info: vi.fn() }));
vi.mock('../api/endpoints', () => ({ study: { queue: vi.fn(), review: vi.fn(), undo: vi.fn() } }));
vi.mock('../context/AuthContext', () => ({ useAuth: () => ({ user: { id: 'u1', answer_buttons: 2 } }) }));
vi.mock('../context/ToastContext', () => ({ useToast: () => toast }));

const deck = { id: 'd1', title: 'Матанализ', card_count: 1, owner: { id: 'u1' } };
const card = { id: 'c1', deck_id: 'd1', front: 'Чему равен предел?', back: 'Единице', position: 0 };
const newItem = {
  card,
  state: 'new',
  step: 0,
  interval_days: 0,
  ease: 2.5,
  lapses: 0,
  is_leech: false,
  due_at: null,
  previews: { again: '1 мин', hard: '6 мин', good: '10 мин', easy: '4 д' },
};

function renderStudy() {
  return render(
    <MemoryRouter initialEntries={['/study/d1']} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      <Routes>
        <Route path="/study/:deckId" element={<Study />} />
      </Routes>
    </MemoryRouter>,
  );
}

const press = (key) => fireEvent.keyDown(document.body, { key });

describe('экран повторения', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    api.study.queue.mockResolvedValue({
      deck,
      cards: [newItem],
      learning_count: 0,
      due_count: 0,
      new_count: 1,
      new_left_today: 20,
      reviews_left_today: 200,
    });
  });

  it('вопрос → ответ → «Помню» → карточка возвращается → «Помню» → на сегодня всё', async () => {
    // 1-й ответ: шаг обучения, карточка вернётся через 10 минут
    api.study.review.mockResolvedValueOnce({
      state: 'learning',
      is_leech: false,
      due_in_seconds: 600,
      again: { ...newItem, state: 'learning', step: 1, previews: { ...newItem.previews, again: '1 мин', good: '1 д' } },
    });
    // 2-й ответ: карточка выучена, в этой сессии больше не появится
    api.study.review.mockResolvedValueOnce({ state: 'review', is_leech: false, due_in_seconds: null, again: null });

    renderStudy();

    expect(await screen.findByText('Чему равен предел?')).toBeInTheDocument();
    expect(screen.queryByText('Единице')).toBeNull(); // ответ скрыт
    expect(screen.getByText('Как это работает')).toBeInTheDocument(); // подсказка в первой сессии

    press(' '); // пробел — показать ответ
    expect(screen.getByText('Единице')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /^Не помню/ })).toBeInTheDocument();
    expect(screen.getByText('10 мин')).toBeInTheDocument(); // через сколько вернётся после «Помню»

    fireEvent.click(screen.getByRole('button', { name: /^Помню/ }));
    expect(api.study.review).toHaveBeenCalledWith('c1', 4, expect.any(Number));

    // больше учить нечего — ждущую карточку показываем сразу, не заставляя ждать 10 минут
    expect(await screen.findByRole('button', { name: 'Показать ответ' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Отменить последний ответ' })).toBeEnabled();

    press(' ');
    expect(screen.getByText('1 д')).toBeInTheDocument();
    press('2'); // клавиша 2 — «Помню»

    expect(await screen.findByText('На сегодня всё')).toBeInTheDocument();
    expect(api.study.review).toHaveBeenCalledTimes(2);
  });

  it('пробел и Enter только открывают ответ, оценку не ставят', async () => {
    renderStudy();
    await screen.findByText('Чему равен предел?');

    press(' ');
    expect(screen.getByText('Единице')).toBeInTheDocument();
    press(' '); // второй пробел подряд
    press('Enter');

    expect(api.study.review).not.toHaveBeenCalled();
    expect(screen.getByText('Единице')).toBeInTheDocument(); // та же карточка, ответ открыт
  });

  it('«Отменить» возвращает предыдущую карточку на экран', async () => {
    const second = { ...newItem, card: { ...card, id: 'c2', front: 'Второй вопрос', back: 'Второй ответ' } };
    api.study.queue.mockResolvedValueOnce({
      deck: { ...deck, card_count: 2 },
      cards: [newItem, second],
      learning_count: 0,
      due_count: 0,
      new_count: 2,
      new_left_today: 20,
      reviews_left_today: 200,
    });
    api.study.review.mockResolvedValueOnce({ review_id: 17, again: null });
    api.study.undo.mockResolvedValueOnce(newItem);

    renderStudy();
    await screen.findByText('Чему равен предел?');
    press(' ');
    press('2');
    expect(await screen.findByText('Второй вопрос')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Отменить последний ответ' }));

    expect(await screen.findByText('Чему равен предел?')).toBeInTheDocument();
    expect(api.study.undo).toHaveBeenCalledWith(17);
    expect(screen.queryByText('Единице')).toBeNull(); // ответ снова скрыт
    expect(screen.getByRole('button', { name: 'Отменить последний ответ' })).toBeDisabled();
  });
});
