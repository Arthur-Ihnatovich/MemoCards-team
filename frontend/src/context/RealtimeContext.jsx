// Одно WebSocket-соединение на всё приложение.
// Переподключается с нарастающей паузой (1, 2, 4… до 15 секунд), обновляет
// просроченный токен, считает непрочитанные сообщения: в группах и личные (для значков в меню).
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { API_URL, ensureFreshToken, refreshTokens } from '../api/client';
import * as api from '../api/endpoints';
import { getLanguage } from '../i18n/core';
import { logger } from '../lib/logger';
import { useAuth } from './AuthContext';

const RealtimeContext = createContext(null);
const PING_MS = 25000;

// коды закрытия соединения, которые назначает сервер (app/realtime/router.py)
const CLOSE_BAD_TOKEN = 4401;
const CLOSE_BLOCKED = 4403;
const CLOSE_NOT_VERIFIED = 4409;

export function RealtimeProvider({ children }) {
  const { status: authStatus, user, logout } = useAuth();
  const [connection, setConnection] = useState('offline'); // offline | connecting | online
  const [unread, setUnread] = useState({}); // группа → сколько непрочитанных
  const [directUnread, setDirectUnread] = useState({}); // собеседник → сколько непрочитанных личных
  const listeners = useRef(new Set());
  const socketRef = useRef(null);
  const activeGroup = useRef(null);
  const activeDialog = useRef(null);
  const userId = useRef(null);
  userId.current = user?.id;
  // соединяемся, только когда почта подтверждена: до этого сервер всё равно закроет соединение (4409)
  const canConnect = authStatus === 'authenticated' && Boolean(user?.email_verified);

  const refreshUnread = useCallback(async () => {
    try {
      const [groups, dialogs] = await Promise.all([api.groups.mine(), api.dialogs.list()]);
      setUnread(Object.fromEntries(groups.map((g) => [g.id, g.id === activeGroup.current ? 0 : g.unread_count])));
      setDirectUnread(
        Object.fromEntries(dialogs.map((d) => [d.peer.user.id, d.peer.user.id === activeDialog.current ? 0 : d.unread_count])),
      );
    } catch {
      /* не страшно: обновится при следующем подключении */
    }
  }, []);

  useEffect(() => {
    if (!canConnect) return undefined;
    let stopped = false;
    let attempt = 0;
    let reconnectTimer;
    let pingTimer;

    const handle = (event) => {
      const { type, payload } = event;
      if (type === 'message' && payload.kind === 'text' && payload.sender?.id !== userId.current) {
        if (payload.group_id !== activeGroup.current) {
          setUnread((prev) => ({ ...prev, [payload.group_id]: (prev[payload.group_id] || 0) + 1 }));
        }
      } else if (type === 'direct_message' && payload.sender?.id !== userId.current) {
        // личное сообщение, пока этот разговор не открыт, — +1 к счётчику собеседника
        const peer = payload.sender.id;
        if (peer !== activeDialog.current) setDirectUnread((prev) => ({ ...prev, [peer]: (prev[peer] || 0) + 1 }));
      } else if (type === 'direct_read' && payload.reader_id === userId.current) {
        // прочитали переписку в другой вкладке — счётчик здесь тоже обнуляется
        setDirectUnread((prev) => ({ ...prev, [payload.peer_id]: 0 }));
      } else if (type === 'group_deleted' || type === 'removed_from_group') {
        setUnread((prev) => {
          const next = { ...prev };
          delete next[payload.group_id];
          return next;
        });
      }
    };

    const scheduleReconnect = () => {
      if (stopped) return;
      const delay = Math.min(15000, 1000 * 2 ** attempt) + Math.random() * 400;
      attempt += 1;
      reconnectTimer = setTimeout(connect, delay);
    };

    async function connect() {
      if (stopped) return;
      setConnection('connecting');
      let token;
      try {
        token = await ensureFreshToken();
      } catch {
        scheduleReconnect();
        return;
      }
      if (stopped || !token) return;

      // lang — язык, на котором сервер пишет ошибки в этом соединении (задание 7/2)
      const url = `${API_URL.replace(/^http/, 'ws')}/ws?token=${encodeURIComponent(token)}&lang=${getLanguage()}`;
      const ws = new WebSocket(url);
      socketRef.current = ws;

      ws.onopen = () => {
        if (attempt > 0) logger.info('WebSocket: соединение восстановлено', { attempts: attempt });
        attempt = 0;
        setConnection('online');
        clearInterval(pingTimer);
        pingTimer = setInterval(() => ws.readyState === WebSocket.OPEN && ws.send('{"type":"ping"}'), PING_MS);
        refreshUnread();
      };
      ws.onmessage = (message) => {
        let event;
        try {
          event = JSON.parse(message.data);
        } catch {
          return;
        }
        handle(event);
        listeners.current.forEach((listener) => listener(event));
      };
      ws.onclose = (closeEvent) => {
        clearInterval(pingTimer);
        if (socketRef.current === ws) socketRef.current = null;
        if (stopped) return;
        setConnection('offline');
        listeners.current.forEach((listener) => listener({ type: 'connection_lost' }));
        // обрыв без причины (1006) — в журнал: так видно, у кого и как часто пропадает связь
        if (closeEvent.code === 1006 && attempt === 0) logger.warn('WebSocket: соединение оборвалось', { code: 1006 });
        if (closeEvent.code === CLOSE_BLOCKED) {
          logout(); // аккаунт заблокирован
        } else if (closeEvent.code === CLOSE_NOT_VERIFIED) {
          // почта не подтверждена — не переподключаемся, пока человек не введёт код
        } else if (closeEvent.code === CLOSE_BAD_TOKEN) {
          refreshTokens().then(connect, scheduleReconnect);
        } else {
          scheduleReconnect();
        }
      };
    }

    connect();
    return () => {
      stopped = true;
      clearTimeout(reconnectTimer);
      clearInterval(pingTimer);
      socketRef.current?.close(1000);
      socketRef.current = null;
      setConnection('offline');
    };
  }, [canConnect, logout, refreshUnread]);

  const send = useCallback((event) => {
    const ws = socketRef.current;
    if (ws?.readyState !== WebSocket.OPEN) return false;
    ws.send(JSON.stringify(event));
    return true;
  }, []);

  const subscribe = useCallback((listener) => {
    listeners.current.add(listener);
    return () => listeners.current.delete(listener);
  }, []);

  const setActiveGroup = useCallback((groupId) => {
    activeGroup.current = groupId;
    if (groupId) setUnread((prev) => ({ ...prev, [groupId]: 0 }));
  }, []);

  /** Открыт разговор с этим человеком: его новые сообщения не считаем непрочитанными. */
  const setActiveDialog = useCallback((peerId) => {
    activeDialog.current = peerId;
    if (peerId) setDirectUnread((prev) => ({ ...prev, [peerId]: 0 }));
  }, []);

  const value = useMemo(
    () => ({
      connection,
      unread,
      unreadTotal: Object.values(unread).reduce((sum, n) => sum + n, 0),
      directUnread,
      directUnreadTotal: Object.values(directUnread).reduce((sum, n) => sum + n, 0),
      send,
      subscribe,
      setActiveGroup,
      setActiveDialog,
      refreshUnread,
    }),
    [connection, unread, directUnread, send, subscribe, setActiveGroup, setActiveDialog, refreshUnread],
  );

  return <RealtimeContext.Provider value={value}>{children}</RealtimeContext.Provider>;
}

export const useRealtime = () => useContext(RealtimeContext);
