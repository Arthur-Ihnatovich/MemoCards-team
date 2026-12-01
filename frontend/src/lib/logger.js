// Журнал браузера (задание 6/1): ошибки и важные события отправляются на сервер.
//
// Зачем: ошибка JavaScript у пользователя видна только в его браузере. Если её не отправить,
// команда о ней не узнает. Сервер пишет присланные записи в backend/logs/client.txt.
//
// Как устроено:
//   logger.error('Не удалось…', { подробности })  — запись попадает в очередь;
//   очередь отправляется пачкой: раз в 5 секунд, сразу при ошибке или когда набралось 20 записей;
//   при закрытии вкладки остаток уходит через navigator.sendBeacon (браузер дошлёт его даже после закрытия);
//   отдельно ловятся необработанные ошибки (window.onerror) и отклонённые промисы.
// Пароли и токены в журнал не попадают: такие поля вырезаются из подробностей (sanitize).
import { getTokens, onRequestFailed } from '../api/client';
import { API_URL } from '../api/config';

const ENDPOINT = `${API_URL}/api/logs`;
const FLUSH_MS = 5000;
const BATCH_SIZE = 20;
const MAX_QUEUE = 200; // если сервер долго недоступен, старые записи выбрасываются, а не копятся без конца
const LEVELS = { debug: 10, info: 20, warn: 30, error: 40 };
const SEND_FROM = LEVELS.info; // debug — только в консоль разработчика, на сервер не отправляется
const SECRET_KEY = /pass|token|secret|authorization|cookie/i;

// номер вкладки: по нему в журнале сервера видно, какие записи пришли из одной вкладки
const SESSION = Math.random().toString(36).slice(2, 10);

let queue = [];
let timer = null;
let sending = false;

/** Убрать из подробностей пароли и токены, обрезать длинное. Глубже 3 уровней не заходим. */
export function sanitize(value, depth = 0) {
  if (value == null || depth > 3) return value == null ? value : '[…]';
  if (typeof value === 'string') return value.length > 500 ? `${value.slice(0, 500)}…` : value;
  if (typeof value !== 'object') return value;
  if (value instanceof Error) return { name: value.name, message: value.message, stack: sanitize(value.stack, depth + 1) };
  if (Array.isArray(value)) return value.slice(0, 20).map((item) => sanitize(item, depth + 1));
  return Object.fromEntries(
    Object.entries(value)
      .slice(0, 30)
      .map(([key, item]) => [key, SECRET_KEY.test(key) ? '[скрыто]' : sanitize(item, depth + 1)]),
  );
}

// в режиме разработки (npm run dev) записи видны и в консоли браузера; в тестах — нет, чтобы не шуметь
const TO_CONSOLE = import.meta.env.DEV && import.meta.env.MODE !== 'test';

function write(level, message, context) {
  if (TO_CONSOLE) console[level](`[${level}] ${message}`, context ?? '');
  if (LEVELS[level] < SEND_FROM) return;
  queue.push({
    level,
    message: String(message).slice(0, 2000),
    ts: new Date().toISOString(),
    url: window.location.pathname,
    context: context === undefined ? null : sanitize(context),
  });
  if (queue.length > MAX_QUEUE) queue = queue.slice(-MAX_QUEUE);
  if (level === 'error' || queue.length >= BATCH_SIZE) flush();
  else if (!timer) timer = setTimeout(flush, FLUSH_MS);
}

export const logger = {
  debug: (message, context) => write('debug', message, context),
  info: (message, context) => write('info', message, context),
  warn: (message, context) => write('warn', message, context),
  error: (message, context) => write('error', message, context),
};

/**
 * Отправить накопленное. beacon = true — при закрытии вкладки: sendBeacon не ждёт ответа,
 * и браузер доставит запрос даже после закрытия страницы.
 * Тип text/plain выбран специально: такой запрос браузер отправляет на другой адрес (порт 8000)
 * без предварительного CORS-запроса OPTIONS. Сервер всё равно разбирает тело как JSON.
 */
export function flush({ beacon = false } = {}) {
  clearTimeout(timer);
  timer = null;
  if (!queue.length || (sending && !beacon)) return;
  const entries = queue.splice(0, 50);
  const body = JSON.stringify({ session: SESSION, entries });

  if (beacon && typeof navigator.sendBeacon === 'function') {
    navigator.sendBeacon(ENDPOINT, new Blob([body], { type: 'text/plain' }));
    return;
  }
  const headers = { 'Content-Type': 'text/plain' };
  const access = getTokens()?.access;
  if (access) headers.Authorization = `Bearer ${access}`; // сервер запишет, у какого пользователя это случилось
  sending = true;
  fetch(ENDPOINT, { method: 'POST', headers, body })
    .catch(() => {
      // сервер недоступен — вернём записи в очередь, отправим со следующей пачкой
      queue = [...entries, ...queue].slice(-MAX_QUEUE);
    })
    .finally(() => {
      sending = false;
      if (queue.length && !timer) timer = setTimeout(flush, FLUSH_MS);
    });
}

let installed = false;

/** Подключить перехват ошибок. Вызывается один раз при запуске приложения (main.jsx). */
export function installLogging() {
  if (installed) return;
  installed = true;

  // ошибка в любом JavaScript-коде, которую никто не поймал
  window.addEventListener('error', (event) => {
    logger.error(event.message || 'Ошибка JavaScript', {
      source: event.filename,
      line: event.lineno,
      column: event.colno,
      stack: event.error?.stack,
    });
  });
  // промис отклонён, а .catch() никто не написал
  window.addEventListener('unhandledrejection', (event) => {
    const reason = event.reason;
    logger.error(`Необработанная ошибка промиса: ${reason?.message ?? String(reason)}`, { stack: reason?.stack });
  });
  // страницу закрывают или уходят с неё: браузер обрывает незаконченные запросы — это не «нет связи»
  let leaving = false;
  window.addEventListener('pagehide', () => {
    leaving = true;
  });
  window.addEventListener('pageshow', () => {
    leaving = false;
  });
  // запросы к API: нет связи или ошибка сервера (номер запроса связывает запись с журналом сервера)
  onRequestFailed((details) => {
    if (details.status === 0 && leaving) return;
    if (details.status === 0) logger.warn(`Нет связи с сервером: ${details.method} ${details.path}`, details);
    else logger.error(`Ошибка сервера ${details.status}: ${details.method} ${details.path}`, details);
  });
  // вкладку закрывают или прячут — отправляем остаток, пока страница ещё жива
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'hidden') flush({ beacon: true });
  });
  window.addEventListener('pagehide', () => flush({ beacon: true }));
}

/** Только для тестов: очистить очередь и таймер. */
export function resetLoggerForTests() {
  clearTimeout(timer);
  timer = null;
  queue = [];
  sending = false;
}

export const pendingEntries = () => queue.length;
