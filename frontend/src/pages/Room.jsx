// Экран соревнования: лобби → отсчёт → вопросы на время → итоги.
// Игру ведёт сервер (backend: app/realtime/contest.py) и присылает события по WebSocket.
// Что показать по каждому событию, решает gameReducer из lib/roomGame.js; здесь только
// отрисовка, кнопки лобби и отправка ответа (событие room_answer).
import { useCallback, useEffect, useReducer, useRef, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import * as api from '../api/endpoints';
import { useConfirm } from '../components/Dialog';
import { MathText } from '../components/MathText';
import { Alert, Avatar, Button, Page, PageError, PageLoader, cx } from '../components/ui';
import { useAuth } from '../context/AuthContext';
import { useRealtime } from '../context/RealtimeContext';
import { useToast } from '../context/ToastContext';
import { useAsync } from '../hooks/useAsync';
import { useHotkeys, useTitle, useUnsavedWarning } from '../hooks/misc';
import { useI18n } from '../i18n/I18nProvider';
import { IDLE, canAnswer, feedback, gameReducer, scoreRows, secondsLeft } from '../lib/roomGame';

const KEYS = ['1', '2', '3', '4'];

/** Текущее время, которое обновляется несколько раз в секунду, пока active (для таймера). */
function useNow(active) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!active) return undefined;
    const timer = setInterval(() => setNow(Date.now()), 200);
    return () => clearInterval(timer);
  }, [active]);
  return now;
}

/** Список игроков: аватар, имя, отметка «организатор». */
function Players({ room, userId }) {
  const { t } = useI18n();
  return (
    <div className="list">
      {room.players.map((player) => (
        <div key={player.user.id} className="list__item">
          <Avatar name={player.user.display_name} src={player.user.avatar_url} size="sm" />
          <div className="list__body">
            <span className="list__title">
              {player.user.display_name}
              {player.user.id === userId && <span className="muted">{t('members.youSuffix')}</span>}
            </span>
          </div>
          {player.user.id === room.host?.id && <span className="tag">{t('rooms.host')}</span>}
        </div>
      ))}
    </div>
  );
}

/** Лобби: кто уже в комнате; войти, выйти, начать. */
function Lobby({ room, userId, onChanged }) {
  const { t } = useI18n();
  const toast = useToast();
  const confirm = useConfirm();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const isPlayer = room.players.some((p) => p.user.id === userId);
  const isHost = room.host?.id === userId;
  const free = room.max_players - room.players.length;
  const enough = room.players.length >= 2;
  const backTo = `/groups/${room.group_id}?tab=rooms`;

  async function run(action, after) {
    setBusy(true);
    try {
      const result = await action();
      after?.(result);
    } catch (e) {
      toast.error(e.message);
      onChanged();
    } finally {
      setBusy(false);
    }
  }

  async function close() {
    const ok = await confirm({
      title: t('rooms.close'),
      text: t('rooms.closeText'),
      confirmLabel: t('rooms.close'),
      danger: true,
    });
    if (ok)
      run(
        () => api.rooms.leave(room.id),
        () => navigate(backTo),
      );
  }

  let status = t('rooms.joinText', { n: free });
  if (isHost) status = enough ? null : t('rooms.needPlayers');
  else if (isPlayer) status = t('rooms.waitHost', { name: room.host?.display_name ?? '' });
  else if (free <= 0) status = t('rooms.full');

  return (
    <div className="stack">
      <div className="section__head">
        <h2 className="h3">{t('rooms.players', { n: room.players.length, max: room.max_players })}</h2>
      </div>
      <Players room={room} userId={userId} />
      {status && (
        <p className="muted" role="status">
          {status}
        </p>
      )}
      <div className="row">
        {isHost && (
          <>
            <Button
              variant="primary"
              icon="play"
              loading={busy}
              disabled={!enough}
              onClick={() => run(() => api.rooms.start(room.id), onChanged)}
            >
              {t('rooms.start')}
            </Button>
            <Button variant="ghost" danger icon="x" disabled={busy} onClick={close}>
              {t('rooms.close')}
            </Button>
          </>
        )}
        {isPlayer && !isHost && (
          <Button
            variant="ghost"
            icon="logout"
            loading={busy}
            onClick={() =>
              run(
                () => api.rooms.leave(room.id),
                () => navigate(backTo),
              )
            }
          >
            {t('rooms.leave')}
          </Button>
        )}
        {!isPlayer && free > 0 && (
          <Button variant="primary" icon="plus" loading={busy} onClick={() => run(() => api.rooms.join(room.id), onChanged)}>
            {t('rooms.join')}
          </Button>
        )}
      </div>
    </div>
  );
}

/** Счёт во время игры: игроки по убыванию очков. */
function Scoreboard({ room, scores, userId }) {
  const { t } = useI18n();
  return (
    <aside className="room-score" aria-label={t('rooms.score')}>
      <h2 className="h3">{t('rooms.score')}</h2>
      <ol className="room-score__list">
        {scoreRows(room.players, scores).map((row) => (
          <li key={row.user.id} className={cx(row.user.id === userId && 'is-me')}>
            <Avatar name={row.user.display_name} src={row.user.avatar_url} size="sm" />
            <span className="room-score__name">{row.user.display_name}</span>
            <span className="room-score__points">{row.score}</span>
          </li>
        ))}
      </ol>
    </aside>
  );
}

/** Вопрос на время: варианты, таймер, после ответа — правильный вариант и очки. */
function QuestionView({ game, room, userId, now, onChoose }) {
  const { t } = useI18n();
  const { question, result } = game;
  const left = secondsLeft(game, now);
  const note = feedback(game, userId, room.players.length);
  const mine = result ? result.chosen[userId] : game.myOption;

  function optionClass(index) {
    if (result)
      return cx(index === result.correct_index && 'is-right', index === mine && index !== result.correct_index && 'is-wrong');
    return cx(index === mine && 'is-chosen');
  }

  return (
    <div className="room-question">
      <div className="quiz__meta">
        <span>{t('quiz.questionOf', { n: question.round + 1, total: question.total })}</span>
        {!result && <span aria-hidden>{t('rooms.secondsLeft', { n: Math.ceil(left) })}</span>}
      </div>
      <progress
        className="room-timer"
        max={question.seconds}
        value={result ? 0 : left}
        aria-label={t('rooms.timeLeft')}
        aria-valuetext={t('rooms.secondsLeft', { n: Math.ceil(left) })}
      />
      <div className="quiz__prompt">
        <MathText source={question.prompt} />
      </div>
      <div className="choices" role="radiogroup" aria-label={t('quiz.options')}>
        {question.options.map((option, index) => (
          <button
            key={index}
            type="button"
            role="radio"
            aria-checked={index === mine}
            aria-disabled={!canAnswer(game)}
            className={cx('choice', optionClass(index))}
            onClick={() => onChoose(index)}
          >
            <span className="choice__key" aria-hidden>
              {KEYS[index]}
            </span>
            <MathText source={option} className="choice__text" />
          </button>
        ))}
      </div>
      {note && (
        <p className={cx('room-note', note.ok === true && 'result-ok', note.ok === false && 'result-bad')} role="status">
          {note.accepted && `${t('rooms.accepted')} `}
          {t(note.key, note.params)}
          {note.next && <span className="muted"> {t(note.next)}</span>}
        </p>
      )}
      {!result && (
        <p className="muted small hide-phone">
          {t('rooms.keysHint')} <kbd>1</kbd>–<kbd>4</kbd>
        </p>
      )}
    </div>
  );
}

/** Итоги: места, верные ответы, очки. */
function Results({ room, userId }) {
  const { t } = useI18n();
  const me = room.players.find((p) => p.user.id === userId);
  const hasWinner = room.players.some((p) => p.score > 0); // никто не ответил верно — победителя нет
  let verdict = null;
  if (!hasWinner) verdict = t('rooms.noWinnerText');
  else if (me) verdict = me.place === 1 ? t('rooms.youWon') : t('rooms.yourPlace', { n: me.place });
  return (
    <div className="stack">
      {verdict && (
        <Alert kind={hasWinner && me?.place === 1 ? 'success' : undefined} icon="trophy">
          {verdict}
        </Alert>
      )}
      <h2 className="h3">{t('rooms.results')}</h2>
      <div className="table-wrap">
        <table className="table table--board">
          <thead>
            <tr>
              <th className="n">{t('rooms.place')}</th>
              <th>{t('rooms.player')}</th>
              <th className="n hide-phone">{t('rooms.correct')}</th>
              <th className="n">{t('rooms.points')}</th>
            </tr>
          </thead>
          <tbody>
            {room.players.map((player) => (
              <tr key={player.user.id} className={cx(player.user.id === userId && 'is-me')}>
                <td className="n">{player.place}</td>
                <td>
                  <span className="person">
                    <Avatar name={player.user.display_name} src={player.user.avatar_url} size="sm" />
                    {player.user.display_name}
                  </span>
                </td>
                <td className="n hide-phone">{t('rooms.ofTotal', { n: player.correct_count, total: room.question_count })}</td>
                <td className="n">{player.score}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default function Room() {
  const { t } = useI18n();
  const { roomId } = useParams();
  const { user } = useAuth();
  const toast = useToast();
  const { connection, send, subscribe } = useRealtime();
  const detail = useAsync(() => api.rooms.get(roomId), [roomId]);
  const [game, dispatch] = useReducer(gameReducer, IDLE);
  const room = detail.data;
  const channel = `room:${roomId}`;
  const isPlayer = Boolean(room?.players.some((p) => p.user.id === user.id));
  const running = room?.status === 'running';
  const playing = isPlayer && running;
  const now = useNow(playing && (game.phase === 'countdown' || game.phase === 'question'));
  useTitle(room ? t('rooms.heading', { deck: room.deck_title }) : t('rooms.title'));
  useUnsavedWarning(playing);

  const setRoom = detail.setData;
  const reload = detail.reload;
  const groupId = room?.group_id;
  // в обработчике событий нужен свежий «игрок ли я», а переподписываться при каждом изменении не хочется
  const isPlayerRef = useRef(isPlayer);
  isPlayerRef.current = isPlayer;

  useEffect(
    () =>
      subscribe((event) => {
        if (event.channel === channel) {
          if (event.payload?.room) setRoom(event.payload.room); // room_updated, room_started, room_finished…
          // игры в памяти сервера нет, а мы думали, что она идёт: перечитываем комнату (могла закончиться)
          if (event.type === 'room_state' && event.payload.phase === 'idle') reload();
          dispatch({ ...event, now: Date.now() });
        } else if (event.type === 'rooms_changed' && event.payload.room_id === roomId && !isPlayerRef.current) {
          // зрители не подписаны на канал комнаты: об изменениях узнаём из канала группы
          reload();
        }
      }),
    [subscribe, channel, roomId, setRoom, reload],
  );

  // открыли страницу посреди игры или вернулась связь: спрашиваем сервер, где сейчас игра
  useEffect(() => {
    if (connection === 'online' && playing) send({ type: 'room_sync', channel });
  }, [connection, playing, send, channel]);

  const choose = useCallback(
    (option) => {
      if (!canAnswer(game)) return;
      const sent = send({ type: 'room_answer', channel, payload: { round: game.question.round, option } });
      if (!sent) {
        toast.error(t('rooms.offline'));
        return;
      }
      dispatch({ type: 'choose', payload: { option } });
    },
    [game, send, channel, toast, t],
  );

  useHotkeys({ 1: () => choose(0), 2: () => choose(1), 3: () => choose(2), 4: () => choose(3) }, playing && canAnswer(game));

  if (detail.error) return <PageError error={detail.error} onRetry={reload} />;
  if (!room) return <PageLoader />;

  let body;
  if (room.status === 'cancelled') {
    body = (
      <Alert kind="warning" title={t('rooms.cancelled')}>
        {t('rooms.cancelledText')}
      </Alert>
    );
  } else if (room.status === 'finished') {
    body = <Results room={room} userId={user.id} />;
  } else if (room.status === 'waiting') {
    body = <Lobby room={room} userId={user.id} onChanged={reload} />;
  } else if (!isPlayer) {
    body = (
      <div className="stack">
        <Alert>{t('rooms.spectator')}</Alert>
        <Players room={room} userId={user.id} />
      </div>
    );
  } else {
    const inQuestion = (game.phase === 'question' || game.phase === 'result') && game.question;
    body = (
      <div className="room-game">
        <div className="room-game__main">
          {connection !== 'online' && <Alert kind="warning">{t('rooms.offline')}</Alert>}
          {inQuestion ? (
            <QuestionView game={game} room={room} userId={user.id} now={now} onChoose={choose} />
          ) : (
            <p className="room-wait" role="status">
              {game.phase === 'countdown' ? t('rooms.getReady', { n: Math.ceil(secondsLeft(game, now)) }) : t('rooms.starting')}
            </p>
          )}
        </div>
        <Scoreboard room={room} scores={game.scores} userId={user.id} />
      </div>
    );
  }

  return (
    <Page
      wide
      crumb={{ label: t('rooms.back'), to: `/groups/${groupId}?tab=rooms` }}
      title={t('rooms.heading', { deck: room.deck_title })}
      description={t('rooms.format', { n: room.question_count, s: room.seconds_per_question })}
    >
      {body}
    </Page>
  );
}
