import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { getTokens, onAuthLost, onEmailNotVerified, setTokens } from '../api/client';
import * as api from '../api/endpoints';
import { t } from '../i18n/core';
import { useI18n } from '../i18n/I18nProvider';

const AuthContext = createContext(null);

const LOST_REASONS = {
  account_blocked: 'auth.lost.blocked',
  token_reused: 'auth.lost.reused',
  token_expired: 'auth.lost.expired',
};

// status: loading — проверяем сохранённый вход; authenticated; guest;
// error — сервер не ответил (вход не сбрасываем, показываем «Повторить»)
// user.email_verified = false — вошёл, но ещё не ввёл код из письма: App.jsx покажет экран подтверждения
export function AuthProvider({ children }) {
  const { syncWithProfile } = useI18n();
  const [state, setState] = useState(() => ({
    status: getTokens() ? 'loading' : 'guest',
    user: null,
    notice: null,
    error: null,
  }));

  const signedIn = useCallback(
    (user) => {
      setState({ status: 'authenticated', user, notice: null, error: null });
      syncWithProfile(user.language); // у аккаунта свой язык интерфейса — согласуем с этим браузером
    },
    [syncWithProfile],
  );

  // при открытии сайта проверяем сохранённый токен
  const checkSession = useCallback(() => {
    if (!getTokens()) {
      setState({ status: 'guest', user: null, notice: null, error: null });
      return;
    }
    setState((s) => ({ ...s, status: 'loading', error: null }));
    api.auth
      .me()
      .then(signedIn)
      .catch((error) => {
        if (error.status === 401 || error.status === 403) {
          // токен недействителен — выходим
          setTokens(null);
          setState({ status: 'guest', user: null, notice: null, error: null });
        } else {
          // сеть пропала или сервер не запущен — вход не трогаем, даём повторить
          setState({ status: 'error', user: null, notice: null, error });
        }
      });
  }, [signedIn]);

  useEffect(() => {
    checkSession();
  }, [checkSession]);

  // refresh-токен отозван или аккаунт заблокирован — выходим
  useEffect(
    () =>
      onAuthLost((reason) =>
        setState({
          status: 'guest',
          user: null,
          error: null,
          notice: t(LOST_REASONS[reason] ?? 'auth.lost.other'),
        }),
      ),
    [],
  );

  // сервер ответил «почта не подтверждена» (например, её сменили в другой вкладке) — покажем экран кода
  useEffect(
    () =>
      onEmailNotVerified(() =>
        setState((s) => (s.user?.email_verified ? { ...s, user: { ...s.user, email_verified: false } } : s)),
      ),
    [],
  );

  const login = useCallback(
    async (email, password) => {
      const data = await api.auth.login(email, password);
      setTokens(data.tokens);
      signedIn(data.user);
      return data.user;
    },
    [signedIn],
  );

  const register = useCallback(async (payload) => {
    const data = await api.auth.register(payload);
    setTokens(data.tokens);
    // язык нового аккаунта сервер взял из запроса — синхронизировать нечего
    setState({ status: 'authenticated', user: data.user, notice: null, error: null });
    return data.user;
  }, []);

  const logout = useCallback(() => {
    const refresh = getTokens()?.refresh;
    setTokens(null);
    setState({ status: 'guest', user: null, notice: null, error: null });
    if (refresh) api.auth.logout(refresh).catch(() => {});
  }, []);

  const updateUser = useCallback((user) => setState((s) => ({ ...s, user })), []);

  const value = useMemo(
    () => ({ ...state, isAdmin: state.user?.role === 'admin', login, register, logout, updateUser, checkSession }),
    [state, login, register, logout, updateUser, checkSession],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);
