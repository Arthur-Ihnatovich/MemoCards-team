import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { transferableAbortController } from 'node:util';
import { createMemoryRouter, Link, RouterProvider } from 'react-router-dom';
import { afterAll, beforeAll, beforeEach, expect, it, vi } from 'vitest';
import { quizzes } from '../api/endpoints';
import { ConfirmProvider } from '../components/Dialog';
import Quiz from './Quiz';

vi.mock('../api/endpoints', () => ({ quizzes: { create: vi.fn(), submit: vi.fn(), get: vi.fn() } }));

const items = Array.from({ length: 4 }, (_, i) => ({
  id: 'q' + i,
  prompt: 'Задание ' + (i + 1),
  options: ['А', 'Б', 'В', 'Г'],
}));
const attempt = { id: 'a1', deck: { id: 'd1', title: 'Алгебра' }, items, total: items.length };
const result = { ...attempt, finished_at: '2026-11-30', score: 1 };
const routerOptions = { future: { v7_startTransition: true, v7_relativeSplatPath: true } };

async function openQuiz() {
  const router = createMemoryRouter(
    [
      { path: '/deck', element: <p>Страница колоды</p> },
      {
        path: '/quiz/:deckId',
        element: (
          <ConfirmProvider>
            <Link to="/deck">К колоде</Link>
            <Quiz />
          </ConfirmProvider>
        ),
      },
    ],
    { ...routerOptions, initialEntries: ['/deck', '/quiz/d1'] },
  );
  render(<RouterProvider router={router} future={routerOptions.future} />);
  await screen.findByText('Задание 1');
  return router;
}

const pick = () => fireEvent.click(screen.getAllByRole('radio')[0]);

// При переходе роутер создаёт Request из Node. Ему нужен AbortSignal из той же среды.
beforeAll(() => vi.stubGlobal('AbortController', transferableAbortController().constructor));
afterAll(() => vi.unstubAllGlobals());

beforeEach(() => {
  vi.resetAllMocks();
  quizzes.create.mockResolvedValue(attempt);
});

it('двойной выбор переводит на один вопрос, ручной переход отменяет отложенный', async () => {
  await openQuiz();
  vi.useFakeTimers();
  try {
    pick();
    pick();
    act(() => vi.advanceTimersByTime(250));
    expect(screen.getByText('Задание 2')).toBeInTheDocument();
    pick();
    fireEvent.click(screen.getByRole('button', { name: 'Вопрос 4' }));
    act(() => vi.advanceTimersByTime(250));
    expect(screen.getByText('Задание 4')).toBeInTheDocument();
  } finally {
    vi.useRealTimers();
  }
});

it.each([false, true])('повторно отправляет те же ответы, сервер уже принял первую отправку: %s', async (alreadyFinished) => {
  quizzes.submit.mockRejectedValueOnce(new Error('Связь прервалась'));
  if (alreadyFinished) {
    quizzes.submit.mockRejectedValueOnce(Object.assign(new Error(), { code: 'quiz_finished' }));
    quizzes.get.mockResolvedValue(result);
  } else {
    quizzes.submit.mockResolvedValueOnce(result);
  }
  await openQuiz();
  pick();
  fireEvent.click(screen.getByRole('button', { name: 'Проверить ответы (1/4)' }));
  fireEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Завершить' }));
  fireEvent.click(await screen.findByRole('button', { name: 'Отправить ещё раз' }));
  await screen.findByText('Результат: 1 из 4');
  expect(quizzes.submit.mock.calls).toEqual(Array(2).fill(['a1', [{ item_id: 'q0', chosen_index: 0 }]]));
  expect(quizzes.create).toHaveBeenCalledTimes(1);
  expect(quizzes.get).toHaveBeenCalledTimes(alreadyFinished ? 1 : 0);
});

it('при выходе по ссылке или кнопкой браузера можно остаться со своими ответами', async () => {
  const router = await openQuiz();
  pick();
  fireEvent.click(screen.getByRole('link', { name: 'К колоде' }));
  fireEvent.click(within(await screen.findByRole('dialog')).getByText('Продолжить квиз'));
  expect(screen.getByRole('button', { name: 'Проверить ответы (1/4)' })).toBeInTheDocument();
  await act(() => router.navigate(-1));
  fireEvent.click(within(await screen.findByRole('dialog')).getByText('Выйти из квиза'));
  await waitFor(() => expect(screen.getByText('Страница колоды')).toBeInTheDocument());
  expect(quizzes.submit).not.toHaveBeenCalled();
});
