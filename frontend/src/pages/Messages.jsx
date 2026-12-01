// Личные сообщения (задание 6/4): слева — переписки (сверху всегда «Поддержка»), справа — открытый разговор.
// На телефоне видно что-то одно: список или разговор с кнопкой «Все переписки».
import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import * as api from '../api/endpoints';
import { ChatLog, Composer } from '../components/Chat';
import { useDirectChat } from '../components/chat/useDirectChat';
import { Dialog } from '../components/Dialog';
import { ConnectionBar, TypingLine } from '../components/group/GroupChatTab';
import { Icon } from '../components/Icon';
import { SearchBar } from '../components/SearchBar';
import { Alert, Avatar, Button, EmptyState, LoadError, PageError, SkeletonRows, cx } from '../components/ui';
import { useAuth } from '../context/AuthContext';
import { useRealtime } from '../context/RealtimeContext';
import { useAsync } from '../hooks/useAsync';
import { useDebounced, useTitle } from '../hooks/misc';
import { useI18n } from '../i18n/I18nProvider';
import { messagePreview } from '../lib/chat';
import { relativeTime } from '../lib/format';

function PeerName({ peer }) {
  const { t } = useI18n();
  return (
    <>
      {peer.user.display_name}
      {peer.is_support && <span className="tag tag--accent">{t('dm.support')}</span>}
    </>
  );
}

/** Строка списка переписок. */
function DialogRow({ dialog, active, unread, userId }) {
  const { t } = useI18n();
  const { peer, last_message: last } = dialog;
  let preview = last ? messagePreview(last, t) : peer.is_support ? t('dm.supportHint') : t('dm.noMessagesYet');
  if (last && last.sender?.id === userId && !last.deleted) preview = t('dm.you', { text: preview });
  return (
    <Link
      to={`/messages/${peer.user.id}`}
      className={cx('dialog-row', active && 'is-active')}
      aria-current={active ? 'page' : undefined}
    >
      {peer.is_support ? (
        <span className="avatar avatar--support" aria-hidden>
          <Icon name="lifebuoy" />
        </span>
      ) : (
        <Avatar name={peer.user.display_name} src={peer.user.avatar_url} online={peer.online} />
      )}
      <span className="dialog-row__body">
        <span className="dialog-row__top">
          <span className="dialog-row__name">
            <PeerName peer={peer} />
          </span>
          {last && <time className="dialog-row__time">{relativeTime(last.created_at)}</time>}
        </span>
        <span className="dialog-row__preview">{preview}</span>
      </span>
      {unread > 0 && (
        <span className="badge-count" aria-label={t('dm.unread', { n: unread })}>
          {unread}
        </span>
      )}
    </Link>
  );
}

/** «Новое сообщение»: поиск среди одногруппников и «Поддержки». */
function NewMessageDialog({ open, onClose }) {
  const { t } = useI18n();
  const navigate = useNavigate();
  const [query, setQuery] = useState('');
  const q = useDebounced(query.trim(), 250);
  const contacts = useAsync(() => (open ? api.dialogs.contacts(q || undefined) : Promise.resolve([])), [open, q]);

  useEffect(() => {
    if (open) setQuery('');
  }, [open]);

  const go = (person) => {
    onClose();
    navigate(`/messages/${person.user.id}`);
  };

  return (
    <Dialog open={open} title={t('dm.new')} onClose={onClose}>
      <div className="stack">
        <SearchBar value={query} onChange={setQuery} placeholder={t('dm.findPeople')} />
        {contacts.error ? (
          <LoadError error={contacts.error} onRetry={contacts.reload} />
        ) : !contacts.data ? (
          <SkeletonRows rows={3} height={48} />
        ) : contacts.data.length === 0 ? (
          <EmptyState icon="users" title={t('dm.noContacts.title')}>
            {t('dm.noContacts.text')}
          </EmptyState>
        ) : (
          <div className="list">
            {contacts.data.map((person) => (
              <button key={person.user.id} type="button" className="contact-row" onClick={() => go(person)}>
                <Avatar name={person.user.display_name} src={person.user.avatar_url} size="sm" online={person.online} />
                <span className="contact-row__name">
                  <PeerName peer={person} />
                </span>
                <Icon name="chevron-right" size={16} />
              </button>
            ))}
          </div>
        )}
      </div>
    </Dialog>
  );
}

/** Открытый разговор. */
function Conversation({ peerId, decks, onListChanged }) {
  const { t } = useI18n();
  const { user } = useAuth();
  const chat = useDirectChat(peerId, { onListChanged });
  const peer = chat.peer;

  if (chat.peerError) return <PageError error={chat.peerError} />;

  return (
    <section className="chat chat--direct" aria-label={peer ? t('dm.chatWith', { name: peer.user.display_name }) : t('dm.title')}>
      <header className="chat__peer">
        <Link
          to="/messages"
          className="icon-btn below-desktop-only"
          aria-label={t('dm.allConversations')}
          title={t('dm.allConversations')}
        >
          <Icon name="arrow-left" />
        </Link>
        {peer && (
          <>
            {peer.is_support ? (
              <span className="avatar avatar--support" aria-hidden>
                <Icon name="lifebuoy" />
              </span>
            ) : (
              <Avatar name={peer.user.display_name} src={peer.user.avatar_url} online={peer.online} />
            )}
            <div className="chat__peer-text">
              <div className="chat__peer-name">
                <PeerName peer={peer} />
              </div>
              <div className="chat__peer-status">
                {peer.is_support ? t('dm.supportHint') : peer.online ? t('dm.online') : t('dm.offline')}
              </div>
            </div>
          </>
        )}
      </header>
      <ConnectionBar connection={chat.connection} />
      <ChatLog
        messages={chat.messages}
        loading={chat.historyLoading}
        hasMore={chat.hasMore}
        loadingMore={chat.loadingMore}
        onLoadMore={chat.loadMore}
        userId={user.id}
        canDeleteMessage={(message) => message.sender?.id === user.id}
        onDelete={chat.deleteMessage}
        onRetry={chat.retry}
        receipts
        emptyTitle={t('dm.start.title')}
        emptyText={t('dm.start.text')}
      />
      <TypingLine names={chat.typing && peer ? [peer.user.display_name] : []} />
      {peer && !peer.can_write ? (
        <div className="chat__readonly">
          <Alert>{t('dm.cannotWrite')}</Alert>
        </div>
      ) : (
        <Composer decks={decks} onSend={chat.sendMessage} onTyping={chat.sendTyping} />
      )}
    </section>
  );
}

export default function Messages() {
  const { t } = useI18n();
  useTitle(t('dm.title'));
  const { peerId } = useParams();
  const { user } = useAuth();
  const { subscribe, directUnread } = useRealtime();
  const [composing, setComposing] = useState(false);
  const dialogs = useAsync(() => api.dialogs.list(), []);
  const decks = useAsync(() => api.decks.mine(), []);
  const reloadTimer = useRef(null);

  // список переписок перечитываем не на каждое событие, а раз в полсекунды
  const { reload } = dialogs;
  const reloadSoon = useCallback(() => {
    clearTimeout(reloadTimer.current);
    reloadTimer.current = setTimeout(reload, 500);
  }, [reload]);

  // новое сообщение от кого угодно — список обновится (свежие переписки поднимаются наверх)
  useEffect(
    () =>
      subscribe((event) => {
        if (event.type === 'direct_message' || event.type === 'direct_read') reloadSoon();
      }),
    [subscribe, reloadSoon],
  );
  useEffect(() => () => clearTimeout(reloadTimer.current), []);

  const list = dialogs.data ?? [];

  return (
    <div className={cx('messenger', peerId && 'has-open')}>
      <aside className="messenger__list" aria-label={t('dm.list')}>
        <div className="messenger__head">
          <h1 className="h2">{t('dm.title')}</h1>
          <Button size="sm" variant="primary" icon="plus" onClick={() => setComposing(true)}>
            {t('dm.new')}
          </Button>
        </div>
        {dialogs.error ? (
          <LoadError error={dialogs.error} onRetry={dialogs.reload} />
        ) : !dialogs.data ? (
          <SkeletonRows rows={4} height={56} />
        ) : list.length === 0 ? (
          <EmptyState icon="chat" title={t('dm.empty.title')}>
            {t('dm.empty.text')}
          </EmptyState>
        ) : (
          <nav className="dialog-list">
            {list.map((dialog) => {
              const id = dialog.peer.user.id;
              return (
                <DialogRow
                  key={id}
                  dialog={dialog}
                  active={id === peerId}
                  unread={id === peerId ? 0 : (directUnread[id] ?? dialog.unread_count)}
                  userId={user.id}
                />
              );
            })}
          </nav>
        )}
      </aside>

      <div className="messenger__chat">
        {peerId ? (
          <Conversation key={peerId} peerId={peerId} decks={decks.data ?? []} onListChanged={reloadSoon} />
        ) : (
          <div className="messenger__placeholder">
            <EmptyState icon="chat" title={t('dm.choose.title')}>
              {t('dm.choose.text')}
            </EmptyState>
          </div>
        )}
      </div>

      <NewMessageDialog open={composing} onClose={() => setComposing(false)} />
    </div>
  );
}
