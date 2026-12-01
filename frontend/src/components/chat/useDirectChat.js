// Личная переписка с одним человеком (задание 6/4): история, новые сообщения по WebSocket,
// «печатает…», отметки «прочитано», отправка (по WebSocket, а без связи — обычным HTTP-запросом).
// Устроено так же, как чат группы (components/group/useGroupChat.js).
import { useCallback, useEffect, useRef, useState } from 'react';
import * as api from '../../api/endpoints';
import { useAuth } from '../../context/AuthContext';
import { useRealtime } from '../../context/RealtimeContext';
import { useToast } from '../../context/ToastContext';
import { useI18n } from '../../i18n/I18nProvider';
import { attachmentPayload, mergeMessage, newClientId } from '../../lib/chat';
import { useConfirm } from '../Dialog';

const TYPING_MS = 3500;

export function useDirectChat(peerId, { onListChanged } = {}) {
  const { t } = useI18n();
  const toast = useToast();
  const confirm = useConfirm();
  const { user } = useAuth();
  const { subscribe, send, connection, setActiveDialog } = useRealtime();
  const [peer, setPeer] = useState(null); // { user, online, is_support, can_write }
  const [peerError, setPeerError] = useState(null);
  const [messages, setMessages] = useState([]);
  const [hasMore, setHasMore] = useState(false);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [typingUntil, setTypingUntil] = useState(0);
  const [, setTick] = useState(0);
  const channel = `dm:${peerId}`;
  const readTimer = useRef(null);
  const wasOffline = useRef(false);
  const listChanged = useRef(onListChanged);
  listChanged.current = onListChanged;

  // «прочитано» — не на каждое сообщение, а раз в 0,8 секунды
  const markRead = useCallback(() => {
    clearTimeout(readTimer.current);
    readTimer.current = setTimeout(() => api.dialogs.markRead(peerId).catch(() => {}), 800);
  }, [peerId]);

  const loadHistory = useCallback(async () => {
    try {
      const page = await api.dialogs.messages(peerId);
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
  }, [peerId, toast]);

  // открыли переписку: собеседник, история, «прочитано»; его новые сообщения не считаем непрочитанными
  useEffect(() => {
    setPeer(null);
    setPeerError(null);
    setMessages([]);
    setHistoryLoading(true);
    api.dialogs.peer(peerId).then(setPeer, setPeerError);
    loadHistory();
    markRead();
    setActiveDialog(peerId);
    return () => {
      setActiveDialog(null);
      clearTimeout(readTimer.current);
    };
  }, [peerId, loadHistory, markRead, setActiveDialog]);

  // после восстановления связи догружаем пропущенное
  useEffect(() => {
    if (connection === 'offline') wasOffline.current = true;
    if (connection === 'online' && wasOffline.current) {
      wasOffline.current = false;
      loadHistory();
    }
  }, [connection, loadHistory]);

  // «печатает…» гаснет само: раз в секунду перерисовываемся, пока оно горит
  useEffect(() => {
    if (typingUntil <= Date.now()) return undefined;
    const timer = setInterval(() => setTick((n) => n + 1), 1000);
    return () => clearInterval(timer);
  }, [typingUntil]);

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
        switch (type) {
          case 'direct_message': {
            const fromPeer = payload.sender?.id === peerId && payload.recipient_id === user.id;
            const fromMe = payload.sender?.id === user.id && payload.recipient_id === peerId;
            listChanged.current?.();
            if (!fromPeer && !fromMe) return;
            setMessages((list) => mergeMessage(list, payload));
            if (fromPeer) {
              markRead();
              setTypingUntil(0);
            }
            break;
          }
          case 'direct_read':
            // собеседник прочитал мои сообщения — у них появляются две галочки
            if (payload.reader_id === peerId && payload.peer_id === user.id) {
              setMessages((list) =>
                list.map((m) => (m.sender?.id === user.id && !m.read_at ? { ...m, read_at: payload.read_at } : m)),
              );
            }
            listChanged.current?.();
            break;
          case 'direct_message_deleted':
            setMessages((list) =>
              list.map((m) => (m.id === payload.id ? { ...m, deleted: true, body: '', attachment: null } : m)),
            );
            listChanged.current?.();
            break;
          case 'typing':
            if (event.channel === channel) setTypingUntil(Date.now() + TYPING_MS);
            break;
          case 'presence':
            if (payload.user_id === peerId) setPeer((p) => (p ? { ...p, online: payload.online } : p));
            break;
          default:
        }
      }),
    [subscribe, channel, peerId, user.id, markRead],
  );

  async function deliver(message) {
    const payload = { body: message.body, client_id: message.client_id, attachment: attachmentPayload(message.attachment) };
    if (send({ type: 'message', channel, payload })) return;
    try {
      const saved = await api.dialogs.send(peerId, payload);
      setMessages((list) => mergeMessage(list, { ...saved, client_id: message.client_id }));
      listChanged.current?.();
    } catch (e) {
      setMessages((list) =>
        list.map((m) => (m.client_id === message.client_id ? { ...m, pending: false, failed: e.message } : m)),
      );
    }
  }

  function sendMessage(body, attachment) {
    const clientId = newClientId();
    const message = {
      id: clientId,
      client_id: clientId,
      group_id: null,
      recipient_id: peerId,
      sender: { id: user.id, display_name: user.display_name, avatar_url: user.avatar_url },
      kind: 'text',
      body,
      attachment: attachment ?? null,
      created_at: new Date().toISOString(),
      deleted: false,
      read_at: null,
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
      text: t('chat.deleteDirectText'),
      confirmLabel: t('chat.delete'),
      danger: true,
    });
    if (!ok) return;
    try {
      await api.messages.remove(message.id);
      setMessages((list) => list.map((m) => (m.id === message.id ? { ...m, deleted: true, body: '', attachment: null } : m)));
      listChanged.current?.();
    } catch (e) {
      toast.error(e.message);
    }
  }

  async function loadMore() {
    if (!messages.length || loadingMore) return;
    setLoadingMore(true);
    try {
      const firstReal = messages.find((m) => !m.pending);
      const page = await api.dialogs.messages(peerId, firstReal?.created_at, firstReal?.id);
      setMessages((list) => page.items.reduce(mergeMessage, list));
      setHasMore(page.has_more);
    } catch (e) {
      toast.error(e.message);
    } finally {
      setLoadingMore(false);
    }
  }

  return {
    peer,
    peerError,
    messages,
    hasMore,
    historyLoading,
    loadingMore,
    connection,
    typing: typingUntil > Date.now(),
    sendMessage,
    retry,
    deleteMessage,
    loadMore,
    sendTyping: () => send({ type: 'typing', channel }),
  };
}
