// Лента сообщений и поле ввода. Одни и те же для чата группы и для личной переписки.
import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import * as api from '../api/endpoints';
import { fileUrl } from '../api/config';
import { useToast } from '../context/ToastContext';
import { useI18n } from '../i18n/I18nProvider';
import { cardToAttachment, systemText, uploadToAttachment } from '../lib/chat';
import { formatDay, formatSize, formatTime, isSameDay, toDate } from '../lib/format';
import { Dialog } from './Dialog';
import { Icon } from './Icon';
import { MathText } from './MathText';
import { Menu } from './Menu';
import { Avatar, Button, EmptyState, LoadError, Skeleton, SkeletonRows } from './ui';

// сообщения одного автора подряд в пределах 5 минут показываем без повторной шапки
const GROUP_WINDOW_MS = 5 * 60 * 1000;

function AttachedCard({ attachment }) {
  const { t } = useI18n();
  return (
    <div className="msg-card">
      <div className="msg-card__head">
        <span>{t('chat.cardFrom', { deck: attachment.deck_title })}</span>
        <Link to={`/decks/${attachment.deck_id}`}>{t('chat.openDeck')}</Link>
      </div>
      <div className="msg-card__sides">
        <MathText source={attachment.front} className="msg-card__front" />
        <MathText source={attachment.back} className="msg-card__back" />
      </div>
    </div>
  );
}

/** Файл в сообщении: картинка — прямо в ленте (по нажатию — во весь размер), документ — ссылкой. */
function AttachedFile({ attachment }) {
  const { t } = useI18n();
  const url = fileUrl(attachment.url);
  if (attachment.kind === 'image') {
    return (
      <a
        className="msg-image"
        href={url}
        target="_blank"
        rel="noopener noreferrer"
        aria-label={t('chat.openImage', { name: attachment.name })}
      >
        <img src={url} alt={attachment.name} loading="lazy" />
      </a>
    );
  }
  return (
    <a
      className="msg-file"
      href={url}
      target="_blank"
      rel="noopener noreferrer"
      aria-label={t('chat.download', { name: attachment.name })}
    >
      <Icon name="file" />
      <span className="msg-file__name">{attachment.name}</span>
      <span className="msg-file__size">{formatSize(attachment.size)}</span>
      <Icon name="download" />
    </a>
  );
}

function Attachment({ attachment }) {
  if (attachment?.type === 'card') return <AttachedCard attachment={attachment} />;
  if (attachment?.type === 'file') return <AttachedFile attachment={attachment} />;
  return null;
}

/** «Отправлено» (✓) или «Прочитано» (✓✓) — у своих личных сообщений. */
function Receipt({ message }) {
  const { t } = useI18n();
  const read = Boolean(message.read_at);
  const label = read ? t('chat.read') : t('chat.sent');
  return (
    <span className={`msg__receipt${read ? ' is-read' : ''}`} title={label} aria-label={label}>
      <Icon name={read ? 'checks' : 'check'} size={14} />
    </span>
  );
}

function Message({ message, compact, canDelete, onDelete, onRetry, showReceipt }) {
  const { t } = useI18n();
  if (message.kind === 'system') {
    // приглашение в соревнование и его итоги ведут на страницу комнаты
    const roomId = message.attachment?.room_id;
    return (
      <div className="msg-system">
        {systemText(message, t)} · {formatTime(message.created_at)}
        {roomId && (
          <>
            {' · '}
            <Link to={`/rooms/${roomId}`}>
              {message.attachment.event === 'room_opened' ? t('chat.roomOpen') : t('chat.roomResults')}
            </Link>
          </>
        )}
      </div>
    );
  }
  return (
    <article className={`msg${compact ? ' msg--compact' : ''}${message.pending ? ' is-pending' : ''}`}>
      {!compact && (
        <header className="msg__head">
          <Avatar name={message.sender?.display_name ?? '?'} src={message.sender?.avatar_url} size="sm" />
          <span className="msg__author">{message.sender?.display_name ?? t('chat.deletedUser')}</span>
          <time className="msg__time" dateTime={message.created_at}>
            {formatTime(message.created_at)}
          </time>
        </header>
      )}
      <div className="msg__body">
        {message.deleted ? (
          <p className="msg__deleted">{t('chat.deleted')}</p>
        ) : (
          <>
            {message.body && <MathText source={message.body} />}
            <Attachment attachment={message.attachment} />
          </>
        )}
        {message.pending && <span className="msg__status">{t('chat.sending')}</span>}
        {message.failed && (
          <span className="msg__status msg__status--error">
            {t('chat.notSent', { reason: message.failed })}{' '}
            <button type="button" className="plain-link" onClick={() => onRetry(message)}>
              {t('chat.retry')}
            </button>
          </span>
        )}
        {showReceipt && !message.pending && !message.failed && !message.deleted && <Receipt message={message} />}
      </div>
      {canDelete && !message.deleted && !message.pending && (
        <button
          type="button"
          className="msg__delete"
          onClick={() => onDelete(message)}
          aria-label={t('chat.deleteMessage')}
          title={t('chat.delete')}
        >
          <Icon name="trash" />
        </button>
      )}
    </article>
  );
}

/**
 * Лента. canDeleteMessage(message) — можно ли удалить сообщение (у группы и личной переписки правила разные).
 * receipts — показывать «отправлено / прочитано» у своих сообщений (только в личной переписке).
 */
export function ChatLog({
  messages,
  hasMore,
  loadingMore,
  onLoadMore,
  userId,
  canDeleteMessage,
  onDelete,
  onRetry,
  loading,
  receipts = false,
  emptyTitle,
  emptyText,
}) {
  const { t } = useI18n();
  const logRef = useRef(null);
  const stickToBottom = useRef(true);
  const previousHeight = useRef(0);
  const firstId = messages[0]?.id;

  const onScroll = () => {
    const el = logRef.current;
    stickToBottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
    if (el.scrollTop < 60 && hasMore && !loadingMore) {
      previousHeight.current = el.scrollHeight;
      onLoadMore();
    }
  };

  // новые сообщения — прокрутить вниз (если пользователь и так был внизу)
  useLayoutEffect(() => {
    const el = logRef.current;
    if (!el) return;
    if (previousHeight.current) {
      el.scrollTop = el.scrollHeight - previousHeight.current; // подгрузили старые — сохраняем позицию
      previousHeight.current = 0;
    } else if (stickToBottom.current) {
      el.scrollTop = el.scrollHeight;
    }
  }, [messages.length, firstId, loading]);

  if (loading) {
    return (
      <div className="chat__log" aria-busy="true">
        <Skeleton height={44} />
        <Skeleton height={44} width="70%" />
        <Skeleton height={44} width="85%" />
      </div>
    );
  }

  let previous = null;
  return (
    // role="log": экранный диктор зачитывает только новые сообщения, а не всю ленту
    <div className="chat__log" ref={logRef} onScroll={onScroll} role="log" aria-label={t('chat.messages')}>
      {hasMore && (
        <button type="button" className="chat__more" onClick={onLoadMore} disabled={loadingMore}>
          {loadingMore ? t('common.loading') : t('chat.loadEarlier')}
        </button>
      )}
      {messages.length === 0 && (
        <EmptyState icon="chat" title={emptyTitle ?? t('chat.empty.title')}>
          {emptyText ?? (
            <>
              {t('chat.empty.text')} <code>$\int_0^1 x\,dx$</code>
            </>
          )}
        </EmptyState>
      )}
      {messages.map((message) => {
        const date = toDate(message.created_at);
        const newDay = !previous || !isSameDay(toDate(previous.created_at), date);
        const compact =
          !newDay &&
          previous?.kind === 'text' &&
          message.kind === 'text' &&
          previous.sender?.id === message.sender?.id &&
          date - toDate(previous.created_at) < GROUP_WINDOW_MS;
        previous = message;
        const mine = message.sender?.id === userId;
        return (
          <div key={message.client_id ?? message.id}>
            {newDay && (
              <div className="chat__day">
                <span>{formatDay(date)}</span>
              </div>
            )}
            <Message
              message={message}
              compact={compact}
              canDelete={canDeleteMessage(message)}
              onDelete={onDelete}
              onRetry={onRetry}
              showReceipt={receipts && mine}
            />
          </div>
        );
      })}
    </div>
  );
}

function CardPicker({ open, decks, onPick, onClose }) {
  const { t } = useI18n();
  const [deck, setDeck] = useState(null);
  const [cards, setCards] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!open) {
      setDeck(null);
      setCards(null);
    }
  }, [open]);

  useEffect(() => {
    if (!deck) return undefined;
    let cancelled = false;
    setCards(null);
    setError(null);
    api.decks.cards(deck.id).then(
      (list) => !cancelled && setCards(list),
      (e) => !cancelled && setError(e),
    );
    return () => {
      cancelled = true;
    };
  }, [deck]);

  let content;
  if (!deck) {
    content =
      decks.length === 0 ? (
        <EmptyState icon="deck" title={t('chat.noDecks.title')}>
          {t('chat.noDecks.text')}
        </EmptyState>
      ) : (
        <div className="list">
          {decks.map((item) => (
            <div key={item.id} className="list__item list__item--link">
              <button type="button" className="list__cover" onClick={() => setDeck(item)} aria-label={item.title} />
              <div className="list__body">
                <span className="list__title">{item.title}</span>
                {item.source && <span className="list__meta">{item.source}</span>}
              </div>
              <Icon name="chevron-right" size={16} />
            </div>
          ))}
        </div>
      );
  } else {
    content = (
      <div className="stack">
        <Button variant="ghost" size="sm" icon="arrow-left" className="self-start" onClick={() => setDeck(null)}>
          {t('chat.otherDeck')}
        </Button>
        {error ? (
          <LoadError error={error} onRetry={() => setDeck({ ...deck })} />
        ) : !cards ? (
          <SkeletonRows rows={3} height={52} />
        ) : cards.length === 0 ? (
          <EmptyState icon="deck" title={t('chat.deckEmpty')} />
        ) : (
          <div className="list pick-list">
            {cards.map((card) => (
              <button key={card.id} type="button" className="pick-card" onClick={() => onPick({ ...card, deck_id: deck.id })}>
                <MathText source={card.front} />
                <MathText source={card.back} />
              </button>
            ))}
          </div>
        )}
      </div>
    );
  }

  return (
    <Dialog open={open} title={deck ? deck.title : t('chat.shareCard')} onClose={onClose} wide>
      {content}
    </Dialog>
  );
}

/** Вложение, которое ещё не отправлено: карточка или файл (пока файл загружается — с пометкой). */
function AttachmentChip({ attachment, uploading, onRemove }) {
  const { t } = useI18n();
  const isImage = attachment?.kind === 'image';
  return (
    <div className="composer__attachment">
      {isImage ? (
        <img className="composer__thumb" src={fileUrl(attachment.url)} alt="" />
      ) : (
        <Icon name={attachment?.type === 'card' ? 'deck' : 'file'} size={15} />
      )}
      {attachment?.type === 'card' ? (
        <MathText source={attachment.front} className="composer__attachment-text" />
      ) : (
        <span className="composer__attachment-text">
          {uploading ? `${uploading.name} · ${t('chat.uploading')}` : `${attachment.name} · ${formatSize(attachment.size)}`}
        </span>
      )}
      {!uploading && (
        <button type="button" className="composer__remove" onClick={onRemove} aria-label={t('chat.removeAttachment')}>
          <Icon name="x" />
        </button>
      )}
    </div>
  );
}

/**
 * Поле ввода. onSend(text, attachment) — attachment: карточка или загруженный файл (см. lib/chat.js).
 * decks — колоды для «Карточку из колоды»; если не передать, этого пункта нет.
 */
export function Composer({ onSend, onTyping, decks }) {
  const { t } = useI18n();
  const toast = useToast();
  const [text, setText] = useState('');
  const [attachment, setAttachment] = useState(null);
  const [uploading, setUploading] = useState(null); // файл, который сейчас загружается
  const [picking, setPicking] = useState(false);
  const inputRef = useRef(null);
  const fileRef = useRef(null);
  const lastTyping = useRef(0);

  // поле растёт вместе с текстом (до 6 строк)
  useLayoutEffect(() => {
    const el = inputRef.current;
    if (!el) return;
    el.style.height = 'auto';
    // +2px — рамка поля (box-sizing: border-box), иначе появляется лишняя прокрутка
    el.style.height = `${Math.min(el.scrollHeight + 2, 168)}px`;
    el.style.overflowY = el.scrollHeight + 2 > 168 ? 'auto' : 'hidden';
  }, [text]);

  /** Файл загружается сразу, как только его выбрали: к отправке он уже лежит на сервере. */
  async function attachFile(file) {
    if (!file) return;
    setUploading(file);
    setAttachment(null);
    try {
      const upload = await api.uploads.upload(file);
      setAttachment(uploadToAttachment(upload));
    } catch (error) {
      toast.error(error.fields?.file ?? error.message);
    } finally {
      setUploading(null);
      inputRef.current?.focus();
    }
  }

  // вставили из буфера картинку (например, снимок экрана) — прикрепляем её
  function onPaste(event) {
    const file = [...(event.clipboardData?.files ?? [])].find((f) => f.type.startsWith('image/'));
    if (file) {
      event.preventDefault();
      attachFile(file);
    }
  }

  function submit(event) {
    event?.preventDefault();
    const body = text.trim();
    if ((!body && !attachment) || uploading) return;
    onSend(body, attachment);
    setText('');
    setAttachment(null);
    inputRef.current?.focus();
  }

  const attachItems = [
    { label: t('chat.attachFile'), icon: 'image', onClick: () => fileRef.current?.click() },
    decks && { label: t('chat.attachCard'), icon: 'deck', onClick: () => setPicking(true) },
  ];

  return (
    <form className="composer" onSubmit={submit}>
      {(attachment || uploading) && (
        <AttachmentChip attachment={attachment} uploading={uploading} onRemove={() => setAttachment(null)} />
      )}
      <div className="composer__row">
        <Menu
          label={t('chat.attach')}
          align="left"
          trigger={({ toggle, open }) => (
            <Button
              variant="ghost"
              icon="clip"
              onClick={toggle}
              aria-label={t('chat.attach')}
              title={t('chat.attach')}
              aria-haspopup="menu"
              aria-expanded={open}
            />
          )}
          items={attachItems}
        />
        <input
          ref={fileRef}
          type="file"
          className="visually-hidden"
          tabIndex={-1}
          aria-hidden
          accept="image/png,image/jpeg,image/gif,image/webp,.pdf,.txt,.md,.csv,.tex,.docx,.xlsx,.pptx,.zip"
          onChange={(e) => {
            attachFile(e.target.files?.[0]);
            e.target.value = ''; // тот же файл можно выбрать ещё раз
          }}
        />
        <textarea
          ref={inputRef}
          className="composer__input"
          rows={1}
          value={text}
          maxLength={2000}
          placeholder={t('chat.placeholder')}
          aria-label={t('chat.input')}
          onPaste={onPaste}
          onChange={(e) => {
            setText(e.target.value);
            const now = Date.now();
            if (now - lastTyping.current > 2500) {
              lastTyping.current = now;
              onTyping();
            }
          }}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) submit(e);
          }}
        />
        <Button
          type="submit"
          variant="primary"
          icon="send"
          aria-label={t('chat.send')}
          disabled={(!text.trim() && !attachment) || Boolean(uploading)}
        />
      </div>
      <p className="composer__hint hide-phone">
        <kbd>Enter</kbd> {t('chat.enterHint')} <kbd>Shift</kbd> + <kbd>Enter</kbd> {t('chat.shiftEnterHint')}.{' '}
        {t('chat.pasteHint')}
      </p>
      {decks && (
        <CardPicker
          open={picking}
          decks={decks}
          onClose={() => setPicking(false)}
          onPick={(picked) => {
            setAttachment(cardToAttachment(picked));
            setPicking(false);
            inputRef.current?.focus();
          }}
        />
      )}
    </form>
  );
}
