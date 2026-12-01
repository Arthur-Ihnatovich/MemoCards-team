// Чат группы: история, новые сообщения по WebSocket, отправка, «печатает…» и кто онлайн.
// Вся «живая» логика страницы группы — здесь; сама страница только рисует.
import { useCallback, useEffect, useRef, useState } from 'react';
import * as api from '../../api/endpoints';
import { useAuth } from '../../context/AuthContext';
import { useRealtime } from '../../context/RealtimeContext';
import { useToast } from '../../context/ToastContext';
import { useI18n } from '../../i18n/I18nProvider';
import { attachmentPayload, mergeMessage, newClientId } from '../../lib/chat';
import { useConfirm } from '../Dialog';

const TYPING_MS = 3500; // сколько показывать «печатает…» после последнего сигнала

/**
 * groupId — какая группа; members — участники из GET /groups/:id (для начального «онлайн»).
 * onGroupChanged — состав, колоды или настройки группы поменялись (перезагрузить страницу группы);
 * onGroupGone(text) — группу удалили или нас исключили (уйти со страницы).
 */
export function useGroupChat(groupId, members, { onGroupChanged, onGroupGone }) {
  const { t } = useI18n();
  const toast = useToast();
  const confirm = useConfirm();
  const { user } = useAuth();
  const { subscribe, send, connection, setActiveGroup, refreshUnread } = useRealtime();
  const [messages, setMessages] = useState([]);
  const [hasMore, setHasMore] = useState(false);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [online, setOnline] = useState(new Set());
  const [typing, setTyping] = useState({});
  const channel = `group:${groupId}`;
  const readTimer = useRef(null);
  const wasOffline = useRef(false);
  // колбэки страницы — в ref, чтобы подписка на события не пересоздавалась при каждой отрисовке
  const handlers = useRef({ onGroupChanged, onGroupGone });
  handlers.current = { onGroupChanged, onGroupGone };

  // «прочитано» отправляем не на каждое сообщение, а раз в 0,8 секунды
  const markRead = useCallback(() => {
    clearTimeout(readTimer.current);
    readTimer.current = setTimeout(() => api.groups.markRead(groupId).catch(() => {}), 800);
  }, [groupId]);

  const loadHistory = useCallback(async () => {
    try {
      const page = await api.groups.messages(groupId);
      // неотправленные свои сообщения не теряем
      setMessages((current) =>
        page.items.reduce(
          mergeMessage,
          current.filter((m) => m.pending || m.failed),
        ),
      );
      setHasMore(page.has_more);
    } catch (e) {
      if (e.status !== 404) toast.error(e.message);
    } finally {
      setHistoryLoading(false);
    }
  }, [groupId, toast]);

  // открыли группу: загрузить историю, отметить прочитанным, не считать её сообщения непрочитанными
  useEffect(() => {
    setMessages([]);
    setHistoryLoading(true);
    loadHistory();
    markRead();
    setActiveGroup(groupId);
    return () => {
      setActiveGroup(null);
      clearTimeout(readTimer.current);
      refreshUnread();
    };
  }, [groupId, loadHistory, markRead, setActiveGroup, refreshUnread]);

  // кто онлайн — сначала по данным страницы группы, дальше по событиям presence
  useEffect(() => {
    if (members) setOnline(new Set(members.filter((m) => m.online).map((m) => m.user.id)));
  }, [members]);

  // после восстановления связи догружаем то, что пропустили
  useEffect(() => {
    if (connection === 'offline') wasOffline.current = true;
    if (connection === 'online' && wasOffline.current) {
      wasOffline.current = false;
      loadHistory();
      handlers.current.onGroupChanged?.();
    }
  }, [connection, loadHistory]);

  // «печатает…» гаснет само
  useEffect(() => {
    const timer = setInterval(() => {
      setTyping((current) => {
        const now = Date.now();
        const next = Object.fromEntries(Object.entries(current).filter(([, v]) => v.until > now));
        return Object.keys(next).length === Object.keys(current).length ? current : next;
      });
    }, 1000);
    return () => clearInterval(timer);
  }, []);

  // события реального времени
  useEffect(
    () =>
      subscribe((event) => {
        const { type, payload } = event;
        if (type === 'error' && payload.client_id) {
          setMessages((list) =>
            list.map((m) => (m.client_id === payload.client_id ? { ...m, pending: false, failed: payload.message } : m)),
          );
          return;
        }
        if (type === 'removed_from_group' && payload.group_id === groupId) {
          handlers.current.onGroupGone?.(t('groups.removedYou'));
          return;
        }
        if (event.channel !== channel) return;
        switch (type) {
          case 'message':
            setMessages((list) => mergeMessage(list, payload));
            if (payload.sender?.id !== user.id) markRead();
            setTyping((t) => {
              if (!payload.sender || !t[payload.sender.id]) return t;
              const next = { ...t };
              delete next[payload.sender.id];
              return next;
            });
            break;
          case 'message_deleted':
            setMessages((list) =>
              list.map((m) => (m.id === payload.id ? { ...m, deleted: true, body: '', attachment: null } : m)),
            );
            break;
          case 'presence':
            setOnline((set) => {
              const next = new Set(set);
              if (payload.online) next.add(payload.user_id);
              else next.delete(payload.user_id);
              return next;
            });
            break;
          case 'typing':
            setTyping((t) => ({ ...t, [payload.user_id]: { name: payload.display_name, until: Date.now() + TYPING_MS } }));
            break;
          case 'member_joined':
          case 'member_left':
          case 'group_decks_changed':
          case 'group_updated':
            handlers.current.onGroupChanged?.();
            break;
          case 'group_deleted':
            handlers.current.onGroupGone?.(t('groups.deletedNamed', { name: payload.name }));
            break;
          default:
        }
      }),
    [subscribe, channel, groupId, user.id, markRead, t],
  );

  /** Отправить по WebSocket, а если соединения нет — обычным HTTP-запросом. */
  async function deliver(message) {
    const payload = {
      body: message.body,
      client_id: message.client_id,
      attachment: attachmentPayload(message.attachment),
    };
    if (send({ type: 'message', channel, payload })) return;
    try {
      const saved = await api.groups.sendMessage(groupId, payload);
      setMessages((list) => mergeMessage(list, { ...saved, client_id: message.client_id }));
    } catch (e) {
      setMessages((list) =>
        list.map((m) => (m.client_id === message.client_id ? { ...m, pending: false, failed: e.message } : m)),
      );
    }
  }

  /**
   * Новое сообщение сразу появляется в ленте серым («отправляется…»), потом его заменяет ответ сервера.
   * attachment — карточка или загруженный файл (см. lib/chat.js).
   */
  function sendMessage(body, attachment) {
    const clientId = newClientId();
    const message = {
      id: clientId,
      client_id: clientId,
      group_id: groupId,
      sender: { id: user.id, display_name: user.display_name, avatar_url: user.avatar_url },
      kind: 'text',
      body,
      attachment: attachment ?? null,
      created_at: new Date().toISOString(),
      deleted: false,
      pending: true,
    };
    setMessages((list) => [...list, message]);
    deliver(message);
  }

  function retry(message) {
    setMessages((list) => list.map((m) => (m.client_id === message.client_id ? { ...m, pending: true, failed: null } : m)));
    deliver(message);
  }

  async function deleteMessage(message) {
    const ok = await confirm({
      title: t('chat.deleteConfirm'),
      text: t('chat.deleteGroupText'),
      confirmLabel: t('chat.delete'),
      danger: true,
    });
    if (!ok) return;
    try {
      await api.messages.remove(message.id);
      // не ждём события от сервера: без связи лента иначе осталась бы прежней
      setMessages((list) => list.map((m) => (m.id === message.id ? { ...m, deleted: true, body: '', attachment: null } : m)));
    } catch (e) {
      toast.error(e.message);
    }
  }

  async function loadMore() {
    if (!messages.length || loadingMore) return;
    setLoadingMore(true);
    try {
      const firstReal = messages.find((m) => !m.pending);
      const page = await api.groups.messages(groupId, firstReal?.created_at, firstReal?.id);
      setMessages((list) => page.items.reduce(mergeMessage, list));
      setHasMore(page.has_more);
    } catch (e) {
      toast.error(e.message);
    } finally {
      setLoadingMore(false);
    }
  }

  return {
    messages,
    hasMore,
    historyLoading,
    loadingMore,
    online,
    typingNames: Object.values(typing).map((t) => t.name),
    connection,
    sendMessage,
    retry,
    deleteMessage,
    loadMore,
    sendTyping: () => send({ type: 'typing', channel }),
  };
}
