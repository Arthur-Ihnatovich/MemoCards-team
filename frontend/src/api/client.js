// HTTP-клиент: адрес API, JWT в заголовке, автоматическое обновление токена при 401,
// язык интерфейса в заголовке Accept-Language и единый формат ошибок (ApiError с сообщениями по полям).
import { getLanguage, t } from '../i18n/core';
import { API_URL } from './config';

export { API_URL };
const STORAGE_KEY = 'memocards.tokens';

export class ApiError extends Error {
  constructor(status, code, message, fields = {}, requestId = null) {
    super(message);
    this.status = status;
    this.code = code;
    this.fields = fields;
    this.requestId = requestId; // номер запроса из заголовка X-Request-ID: по нему ошибку легко найти в журнале сервера
  }
}

/**
 * Разложить ошибку API для формы: { fields, general }.
 * fields — сообщения у конкретных полей ({ email: 'Уже занят' }), general — общее сообщение над формой.
 */
export function splitApiError(error) {
  if (!error) return { fields: {}, general: null };
  const fields = error.fields ?? {};
  const general = Object.keys(fields).length ? null : error.message;
  return { fields, general };
}

// ---------- хранение токенов ----------
let tokens = readTokens();
const authLostListeners = new Set();
const failureListeners = new Set();
const notVerifiedListeners = new Set();

function readTokens() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY)) || null;
  } catch {
    return null;
  }
}

export function getTokens() {
  return tokens;
}

export function setTokens(next) {
  tokens = next ? { access: next.access_token ?? next.access, refresh: next.refresh_token ?? next.refresh } : null;
  try {
    if (tokens) localStorage.setItem(STORAGE_KEY, JSON.stringify(tokens));
    else localStorage.removeItem(STORAGE_KEY);
  } catch {
    /* приватный режим браузера — живём без localStorage */
  }
}

// другая вкладка обновила токены — подхватываем
window.addEventListener('storage', (event) => {
  if (event.key === STORAGE_KEY) tokens = readTokens();
});

export function onAuthLost(listener) {
  authLostListeners.add(listener);
  return () => authLostListeners.delete(listener);
}

function authLost(reason) {
  setTokens(null);
  authLostListeners.forEach((listener) => listener(reason));
}

/** Сервер ответил «почта не подтверждена» — AuthContext покажет экран ввода кода. */
export function onEmailNotVerified(listener) {
  notVerifiedListeners.add(listener);
  return () => notVerifiedListeners.delete(listener);
}

/** Запрос не удался (нет сети или ошибка сервера 5xx) — это записывает журнал браузера (lib/logger.js). */
export function onRequestFailed(listener) {
  failureListeners.add(listener);
  return () => failureListeners.delete(listener);
}

function reportFailure(details) {
  failureListeners.forEach((listener) => listener(details));
}

/** Сколько секунд осталось жить access-токену (по полю exp внутри JWT). */
export function accessTokenTtl() {
  if (!tokens?.access) return 0;
  try {
    const payload = JSON.parse(atob(tokens.access.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')));
    return payload.exp - Date.now() / 1000;
  } catch {
    return 0;
  }
}

// ---------- обновление токенов (одно на все одновременные запросы) ----------
let refreshing = null;

export function refreshTokens() {
  if (!tokens?.refresh) return Promise.reject(new ApiError(401, 'unauthorized', t('common.signInRequired')));
  if (!refreshing) {
    const refresh = tokens.refresh;
    refreshing = fetch(`${API_URL}/api/auth/refresh`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Accept-Language': getLanguage() },
      body: JSON.stringify({ refresh_token: refresh }),
    })
      .then(async (response) => {
        const data = await response.json().catch(() => null);
        if (!response.ok) {
          const error = data?.error ?? {};
          throw new ApiError(response.status, error.code ?? 'unauthorized', error.message ?? t('common.sessionExpired'));
        }
        setTokens(data);
        return data;
      })
      .catch((error) => {
        // сеть пропала — не выходим из аккаунта, просто сообщаем об ошибке
        if (error instanceof ApiError) authLost(error.code);
        throw error;
      })
      .finally(() => {
        refreshing = null;
      });
  }
  return refreshing;
}

export async function ensureFreshToken() {
  if (tokens?.access && accessTokenTtl() < 30) await refreshTokens();
  return tokens?.access;
}

// ---------- запрос ----------
/**
 * Запрос к API. body — JSON, form — форма входа Swagger, upload — FormData с файлом.
 * credentials: 'include' — отправить и принять cookie (нужно только для выбора языка).
 */
export async function request(path, { method = 'GET', body, query, form, upload, auth = true, retry = true, credentials } = {}) {
  const url = new URL(`${API_URL}${path}`);
  if (query) {
    Object.entries(query).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== '') url.searchParams.set(key, value);
    });
  }

  // язык интерфейса: на нём сервер пишет сообщения об ошибках (задание 7/2)
  const headers = { 'Accept-Language': getLanguage() };
  let payload;
  if (upload) {
    payload = upload; // FormData: заголовок Content-Type с границей частей браузер поставит сам
  } else if (form) {
    payload = new URLSearchParams(form);
  } else if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
    payload = JSON.stringify(body);
  }
  if (auth && tokens?.access) headers.Authorization = `Bearer ${tokens.access}`;

  let response;
  try {
    response = await fetch(url, { method, headers, body: payload, credentials });
  } catch {
    reportFailure({ method, path, status: 0 });
    throw new ApiError(0, 'network', t('common.networkError'));
  }

  if (response.status === 401 && auth && retry && tokens?.refresh) {
    await refreshTokens();
    return request(path, { method, body, query, form, upload, auth, retry: false, credentials });
  }
  if (response.status === 204) return null;

  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const error = data?.error ?? {};
    const requestId = response.headers.get('X-Request-ID');
    if (response.status >= 500) reportFailure({ method, path, status: response.status, code: error.code, requestId });
    if (response.status === 403 && error.code === 'account_blocked') authLost('account_blocked');
    if (response.status === 403 && error.code === 'email_not_verified') notVerifiedListeners.forEach((fn) => fn());
    throw new ApiError(
      response.status,
      error.code ?? 'http_error',
      error.message ?? t('common.httpError', { status: response.status }),
      error.fields ?? {},
      requestId,
    );
  }
  return data;
}
