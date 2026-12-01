import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import * as api from '../../api/endpoints';
import { useRealtime } from '../../context/RealtimeContext';
import { useToast } from '../../context/ToastContext';
import { useAsync } from '../../hooks/useAsync';
import { useI18n } from '../../i18n/I18nProvider';
import { formatDate } from '../../lib/format';
import { Icon } from '../Icon';
import { Avatar, Button, EmptyState, InfoTip, LoadError, SkeletonRows, cx } from '../ui';
import { NewRoomDialog } from './NewRoomDialog';

const ACTIVE = ['waiting', 'running'];

/** Строка комнаты: колода, кто открыл, сколько игроков; «Войти», если есть место. */
function RoomRow({ room, userId, onJoin }) {
  const { t } = useI18n();
  const isPlayer = room.players.some((p) => p.user.id === userId);
  const canJoin = room.status === 'waiting' && !isPlayer && room.players.length < room.max_players;
  return (
    <div className="list__item list__item--link">
      <Link className="list__cover" to={`/rooms/${room.id}`} aria-label={room.deck_title} />
      <Avatar name={room.host?.display_name ?? '?'} src={room.host?.avatar_url} size="sm" />
      <div className="list__body">
        <span className="list__title">{room.deck_title}</span>
        <span className="list__meta">
          {t('rooms.by', { name: room.host?.display_name ?? '?' })} ·{' '}
          {t('rooms.players', { n: room.players.length, max: room.max_players })} ·{' '}
          {t('rooms.format', { n: room.question_count, s: room.seconds_per_question })}
        </span>
      </div>
      <span className={cx('tag', room.status === 'waiting' && 'tag--primary')}>{t(`rooms.status.${room.status}`)}</span>
      {canJoin && (
        <Button size="sm" onClick={() => onJoin(room)}>
          {t('rooms.join')}
        </Button>
      )}
    </div>
  );
}

/** Строка завершённой игры: колода, победитель, дата. */
function FinishedRow({ room }) {
  const { t } = useI18n();
  const winner = room.players.find((p) => p.place === 1 && p.score > 0); // при нуле очков у всех победителя нет
  return (
    <div className="list__item list__item--link">
      <Link className="list__cover" to={`/rooms/${room.id}`} aria-label={room.deck_title} />
      {winner ? (
        <Avatar name={winner.user.display_name} src={winner.user.avatar_url} size="sm" />
      ) : (
        <span className="avatar avatar--sm" aria-hidden>
          <Icon name="trophy" size={14} />
        </span>
      )}
      <div className="list__body">
        <span className="list__title">{room.deck_title}</span>
        <span className="list__meta">
          {winner ? t('rooms.winner', { name: winner.user.display_name }) : t('rooms.noWinner')} · {formatDate(room.finished_at)}
        </span>
      </div>
    </div>
  );
}

function Leaderboard({ rows, userId }) {
  const { t } = useI18n();
  if (!rows.length) return <p className="muted">{t('rooms.leaderboardEmpty')}</p>;
  return (
    <div className="table-wrap">
      <table className="table table--board">
        <thead>
          <tr>
            <th className="n">{t('rooms.place')}</th>
            <th>{t('rooms.player')}</th>
            <th className="n">{t('rooms.points')}</th>
            <th className="n">{t('rooms.wins')}</th>
            <th className="n hide-phone">{t('rooms.games')}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={row.user.id} className={row.user.id === userId ? 'is-me' : undefined}>
              <td className="n">{index + 1}</td>
              <td>
                <span className="person">
                  <Avatar name={row.user.display_name} src={row.user.avatar_url} size="sm" />
                  {row.user.display_name}
                </span>
              </td>
              <td className="n">{row.score}</td>
              <td className="n">{row.wins}</td>
              <td className="n hide-phone">{row.games}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Вкладка «Соревнования»: открытые комнаты, последние игры и рейтинг группы. */
export function GroupRoomsTab({ group, userId, decks }) {
  const { t } = useI18n();
  const toast = useToast();
  const navigate = useNavigate();
  const { subscribe } = useRealtime();
  const rooms = useAsync(() => api.rooms.list(group.id), [group.id]);
  const board = useAsync(() => api.rooms.leaderboard(group.id), [group.id]);
  const [creating, setCreating] = useState(false);
  const reloadRooms = rooms.reload;
  const reloadBoard = board.reload;
  const canPlay = Boolean(group.my_role); // администратор без членства в группе только смотрит

  // кто-то открыл комнату, вошёл в неё или игра закончилась: обновляем список (и рейтинг после игры)
  useEffect(
    () =>
      subscribe((event) => {
        if (event.type !== 'rooms_changed' || event.payload.group_id !== group.id) return;
        reloadRooms();
        if (event.payload.status === 'finished') reloadBoard();
      }),
    [subscribe, group.id, reloadRooms, reloadBoard],
  );

  async function join(room) {
    try {
      await api.rooms.join(room.id);
      navigate(`/rooms/${room.id}`);
    } catch (e) {
      toast.error(e.message);
      reloadRooms();
    }
  }

  if (rooms.error) return <LoadError error={rooms.error} onRetry={reloadRooms} />;
  if (!rooms.data) return <SkeletonRows rows={3} />;

  const active = rooms.data.filter((room) => ACTIVE.includes(room.status));
  const finished = rooms.data.filter((room) => room.status === 'finished');
  const newButton = canPlay && (
    <Button variant="primary" icon="plus" onClick={() => setCreating(true)}>
      {t('rooms.new')}
    </Button>
  );
  const dialog = <NewRoomDialog open={creating} group={group} decks={decks} onClose={() => setCreating(false)} />;

  if (!active.length && !finished.length) {
    return (
      <>
        <EmptyState icon="trophy" title={t('rooms.empty.title')} action={newButton}>
          {t('rooms.empty.text')}
        </EmptyState>
        {dialog}
      </>
    );
  }

  return (
    <div className="stack">
      <section className="stack stack--tight" aria-labelledby="rooms-open">
        <div className="section__head">
          <h2 className="h3" id="rooms-open">
            {t('rooms.open')}
          </h2>
          {newButton}
        </div>
        {active.length ? (
          <div className="list">
            {active.map((room) => (
              <RoomRow key={room.id} room={room} userId={userId} onJoin={join} />
            ))}
          </div>
        ) : (
          <p className="muted">{t('rooms.openEmpty')}</p>
        )}
      </section>

      <section className="stack stack--tight" aria-labelledby="rooms-board">
        <div className="section__head">
          <h2 className="h3 row" id="rooms-board">
            {t('rooms.leaderboard')}
            <InfoTip>{t('rooms.leaderboardHint')}</InfoTip>
          </h2>
        </div>
        {board.error ? (
          <LoadError error={board.error} onRetry={reloadBoard} />
        ) : (
          <Leaderboard rows={board.data ?? []} userId={userId} />
        )}
      </section>

      {finished.length > 0 && (
        <section className="stack stack--tight" aria-labelledby="rooms-recent">
          <h2 className="h3" id="rooms-recent">
            {t('rooms.recent')}
          </h2>
          <div className="list">
            {finished.map((room) => (
              <FinishedRow key={room.id} room={room} />
            ))}
          </div>
        </section>
      )}
      {dialog}
    </div>
  );
}
