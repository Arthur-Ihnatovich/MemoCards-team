// Что показывать на экране соревнования (pages/Room.jsx).
// Игру ведёт сервер (backend: app/realtime/contest.py) и присылает события по WebSocket,
// а gameReducer по каждому событию считает новое состояние экрана.
// Это чистая функция без React и таймеров: время получения события (now) приходит вместе
// с событием, поэтому её легко проверить тестом (roomGame.test.js).

export const IDLE = {
  phase: 'idle', // idle | countdown | question | result
  question: null, // { round, total, prompt, options, seconds, seconds_left }
  deadline: 0, // когда кончится отсчёт или время на вопрос (Date.now(), мс)
  answered: 0, // сколько игроков уже ответили на текущий вопрос
  myOption: null, // какой вариант выбрал я
  result: null, // { round, correct_index, chosen, gained, scores }
  scores: {}, // id игрока → очки
};

/** event = { type, payload, now }. Неизвестные события состояние не меняют. */
export function gameReducer(state, event) {
  const { type, payload = {}, now = 0 } = event;
  switch (type) {
    case 'room_countdown':
      return { ...IDLE, phase: 'countdown', deadline: now + payload.seconds * 1000 };
    case 'room_question':
      return {
        ...state,
        phase: 'question',
        question: payload,
        deadline: now + payload.seconds_left * 1000,
        answered: 0,
        myOption: null,
        result: null,
      };
    case 'room_answered':
      // счётчик от прошлого вопроса может прийти уже после нового: такой пропускаем
      return payload.round === state.question?.round ? { ...state, answered: payload.answered } : state;
    case 'room_round_result':
      return { ...state, phase: 'result', result: payload, scores: payload.scores };
    case 'room_state':
      return fromSnapshot(state, payload, now);
    case 'choose':
      // свой выбор показываем сразу, не дожидаясь сервера; поменять ответ нельзя
      if (!canAnswer(state)) return state;
      return { ...state, myOption: payload.option };
    default:
      return state;
  }
}

/**
 * Снимок игры от сервера (ответ на room_sync после переподключения).
 * «idle» значит, что игры в памяти сервера нет: она ещё не началась или уже закончилась.
 * Тогда экран не трогаем, а страница перечитывает комнату и узнаёт, что произошло.
 */
function fromSnapshot(state, snapshot, now) {
  if (snapshot.phase !== 'countdown' && snapshot.phase !== 'question' && snapshot.phase !== 'result') return state;
  const question = snapshot.question ?? null;
  // во время отсчёта сервер присылает, сколько осталось до первого вопроса; во время вопроса — сколько до конца
  const left = question ? question.seconds_left : (snapshot.seconds_left ?? 0);
  return {
    ...IDLE,
    phase: snapshot.phase,
    question,
    deadline: now + left * 1000,
    answered: snapshot.answered ?? 0,
    myOption: snapshot.my_option ?? null,
    result: snapshot.result ?? null,
    scores: snapshot.scores ?? {},
  };
}

/** Можно ли сейчас выбрать вариант. */
export const canAnswer = (game) => game.phase === 'question' && game.myOption === null;

/** Сколько секунд осталось (не меньше нуля). */
export const secondsLeft = (game, now) => Math.max(0, (game.deadline - now) / 1000);

/** Таблица счёта: игроки комнаты по убыванию очков, при равенстве по имени. */
export function scoreRows(players, scores) {
  return players
    .map((player) => ({ user: player.user, score: scores[player.user.id] ?? 0 }))
    .sort((a, b) => b.score - a.score || a.user.display_name.localeCompare(b.user.display_name));
}

/**
 * Что написать под вариантами ответа: ключ текста и параметры.
 * Во время вопроса: принят ли мой ответ и сколько игроков уже ответили.
 * После вопроса: верно, неверно или время вышло; и что дальше.
 */
export function feedback(game, userId, playerCount) {
  if (game.phase === 'question') {
    return { key: 'rooms.answered', params: { n: game.answered, total: playerCount }, accepted: game.myOption !== null };
  }
  if (game.phase !== 'result' || !game.result) return null;
  const chosen = game.result.chosen[userId];
  const gained = game.result.gained[userId] ?? 0;
  const isLast = game.question && game.question.round + 1 >= game.question.total;
  let key = 'rooms.wrong';
  if (chosen === null || chosen === undefined) key = 'rooms.timeUp';
  else if (gained > 0) key = 'rooms.right';
  return { key, params: { n: gained }, next: isLast ? 'rooms.resultsSoon' : 'rooms.nextSoon', ok: gained > 0 };
}
