import { describe, expect, it } from 'vitest';
import { IDLE, canAnswer, feedback, gameReducer, scoreRows, secondsLeft } from './roomGame';

const ME = 'me';
const question = (round, extra = {}) => ({
  round,
  total: 2,
  prompt: `Вопрос ${round}`,
  options: ['a', 'b', 'c', 'd'],
  seconds: 15,
  seconds_left: 15,
  ...extra,
});

function play(events) {
  return events.reduce((state, event) => gameReducer(state, event), IDLE);
}

describe('gameReducer', () => {
  it('ведёт игру по событиям сервера', () => {
    let game = play([{ type: 'room_countdown', payload: { seconds: 3 }, now: 1000 }]);
    expect(game.phase).toBe('countdown');
    expect(secondsLeft(game, 2000)).toBe(2);

    game = gameReducer(game, { type: 'room_question', payload: question(0), now: 5000 });
    expect(game.phase).toBe('question');
    expect(canAnswer(game)).toBe(true);
    expect(secondsLeft(game, 8000)).toBe(12);

    game = gameReducer(game, { type: 'choose', payload: { option: 2 } });
    expect(game.myOption).toBe(2);
    expect(gameReducer(game, { type: 'choose', payload: { option: 1 } }).myOption).toBe(2); // передумать нельзя

    game = gameReducer(game, { type: 'room_answered', payload: { round: 0, answered: 2 } });
    expect(game.answered).toBe(2);

    const result = { round: 0, correct_index: 2, chosen: { me: 2 }, gained: { me: 900 }, scores: { me: 900 } };
    game = gameReducer(game, { type: 'room_round_result', payload: result });
    expect(game.phase).toBe('result');
    expect(game.scores).toEqual({ me: 900 });
    expect(canAnswer(game)).toBe(false);

    game = gameReducer(game, { type: 'room_question', payload: question(1), now: 9000 });
    expect(game.myOption).toBeNull();
    expect(game.result).toBeNull();
    expect(game.scores).toEqual({ me: 900 }); // счёт сохраняется между вопросами
  });

  it('пропускает счётчик ответов от прошлого вопроса', () => {
    const game = play([{ type: 'room_question', payload: question(1), now: 0 }]);
    expect(gameReducer(game, { type: 'room_answered', payload: { round: 0, answered: 3 } })).toBe(game);
  });

  it('после переподключения берёт состояние из снимка', () => {
    const snapshot = {
      phase: 'question',
      question: question(1, { seconds_left: 4 }),
      answered: 1,
      my_option: 0,
      scores: { me: 700 },
    };
    const game = gameReducer(IDLE, { type: 'room_state', payload: snapshot, now: 100 });
    expect(game.phase).toBe('question');
    expect(game.myOption).toBe(0);
    expect(secondsLeft(game, 100)).toBe(4);

    const countdown = gameReducer(IDLE, {
      type: 'room_state',
      payload: { phase: 'countdown', seconds_left: 2.5, scores: {} },
      now: 0,
    });
    expect(secondsLeft(countdown, 500)).toBe(2);

    // «idle» (игры в памяти сервера нет) экран не сбрасывает
    expect(gameReducer(game, { type: 'room_state', payload: { phase: 'idle' }, now: 200 })).toBe(game);
  });
});

describe('feedback', () => {
  it('пишет, принят ли ответ и сколько игроков ответили', () => {
    const game = play([
      { type: 'room_question', payload: question(0), now: 0 },
      { type: 'choose', payload: { option: 1 } },
    ]);
    expect(feedback(game, ME, 3)).toEqual({ key: 'rooms.answered', params: { n: 0, total: 3 }, accepted: true });
  });

  it('после вопроса: верно, неверно или время вышло', () => {
    const base = play([{ type: 'room_question', payload: question(1), now: 0 }]);
    const withResult = (chosen, gained) =>
      gameReducer(base, {
        type: 'room_round_result',
        payload: { round: 1, correct_index: 0, chosen: { me: chosen }, gained: { me: gained }, scores: {} },
      });
    expect(feedback(withResult(0, 800), ME, 2)).toMatchObject({ key: 'rooms.right', params: { n: 800 }, ok: true });
    expect(feedback(withResult(3, 0), ME, 2)).toMatchObject({ key: 'rooms.wrong', ok: false });
    expect(feedback(withResult(null, 0), ME, 2)).toMatchObject({ key: 'rooms.timeUp', next: 'rooms.resultsSoon' });
  });
});

describe('scoreRows', () => {
  it('сортирует игроков по очкам, при равенстве по имени', () => {
    const players = [
      { user: { id: 'a', display_name: 'Вера' } },
      { user: { id: 'b', display_name: 'Анна' } },
      { user: { id: 'c', display_name: 'Глеб' } },
    ];
    const rows = scoreRows(players, { a: 500, b: 500, c: 900 });
    expect(rows.map((row) => row.user.display_name)).toEqual(['Глеб', 'Анна', 'Вера']);
  });
});
