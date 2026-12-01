import { useI18n } from '../../i18n/I18nProvider';
import { ChatLog, Composer } from '../Chat';
import { Alert } from '../ui';

/** Полоска над лентой, пока нет соединения. */
export function ConnectionBar({ connection }) {
  const { t } = useI18n();
  if (connection === 'online') return null;
  return (
    <div className="chat__bar" role="status">
      <span className={`status-dot status-dot--${connection}`} />
      {connection === 'connecting' ? t('chat.connecting') : t('chat.offline')}
    </div>
  );
}

/** «Кирилл печатает…» / «Кирилл, Анна печатают…» */
export function TypingLine({ names }) {
  const { t } = useI18n();
  return (
    <div className="chat__typing" aria-live="polite">
      {names.length > 0 && t(names.length > 1 ? 'chat.typingMany' : 'chat.typingOne', { names: names.join(', ') })}
    </div>
  );
}

/** Вкладка «Чат»: лента, «печатает…», поле ввода. chat — результат useGroupChat. */
export function GroupChatTab({ group, chat, userId, canModerate, decks }) {
  const { t } = useI18n();
  // своё обычное сообщение удаляет автор; владелец группы и администратор — любое
  const canDeleteMessage = (message) => (message.kind === 'text' ? message.sender?.id === userId || canModerate : canModerate);
  return (
    <section className="chat" aria-label={t('groups.chatLabel')}>
      <ConnectionBar connection={chat.connection} />
      <ChatLog
        messages={chat.messages}
        loading={chat.historyLoading}
        hasMore={chat.hasMore}
        loadingMore={chat.loadingMore}
        onLoadMore={chat.loadMore}
        userId={userId}
        canDeleteMessage={canDeleteMessage}
        onDelete={chat.deleteMessage}
        onRetry={chat.retry}
      />
      <TypingLine names={chat.typingNames} />
      {group.my_role ? (
        <Composer decks={decks} onSend={chat.sendMessage} onTyping={chat.sendTyping} />
      ) : (
        <div className="chat__readonly">
          <Alert>{t('groups.adminReadonly')}</Alert>
        </div>
      )}
    </section>
  );
}
