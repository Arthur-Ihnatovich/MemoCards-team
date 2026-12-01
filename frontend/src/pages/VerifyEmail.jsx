// Подтверждение почты (задание 6/3).
//
// Два способа, оба из одного письма:
//   1) код — шесть цифр, человек вводит его на этой странице (как в большинстве сервисов);
//   2) ссылка /verify-email?token=… — страница сама отправляет токен на сервер.
// Пока почта не подтверждена, остальное приложение закрыто: App.jsx ведёт сюда.
import { useEffect, useRef, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import * as api from '../api/endpoints';
import { Alert, Button, Field, Page, PageLoader } from '../components/ui';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { useForm } from '../hooks/useForm';
import { useTitle } from '../hooks/misc';
import { useI18n } from '../i18n/I18nProvider';
import { safeNext } from '../lib/safeRedirect';

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const RESEND_SECONDS = 60; // столько сервер просит подождать перед новым кодом

/** Обратный отсчёт в секундах: [осталось, запустить заново]. */
function useCountdown(initial) {
  const [left, setLeft] = useState(initial);
  useEffect(() => {
    if (left <= 0) return undefined;
    const timer = setTimeout(() => setLeft((s) => s - 1), 1000);
    return () => clearTimeout(timer);
  }, [left]);
  return [left, setLeft];
}

/** Поле для кода: только цифры, на телефоне — цифровая клавиатура, браузер может подставить код из SMS/почты. */
function CodeField({ value, onChange, error, label, hint }) {
  return (
    <Field
      label={label}
      hint={hint}
      value={value}
      onChange={(e) => onChange(e.target.value.replace(/\D/g, '').slice(0, 6))}
      error={error}
      inputMode="numeric"
      autoComplete="one-time-code"
      maxLength={6}
      className="code-field"
      placeholder="000000"
      autoFocus
    />
  );
}

/** Ссылка из письма: проверяем токен и показываем результат. */
function LinkCheck({ token }) {
  const { t } = useI18n();
  const { status, user, updateUser } = useAuth();
  const [result, setResult] = useState(null); // { ok, purpose, email } | { ok: false, message }
  const started = useRef(false);

  useEffect(() => {
    // в режиме разработки React вызывает эффект дважды — токен одноразовый, отправляем один раз
    if (started.current) return;
    started.current = true;
    api.auth
      .verifyLink(token)
      .then((data) => setResult({ ok: true, ...data }))
      .catch((error) => setResult({ ok: false, message: error.message }));
  }, [token]);

  // вошли в этом же браузере — обновим данные аккаунта, чтобы приложение открылось
  useEffect(() => {
    if (result?.ok && status === 'authenticated') api.auth.me().then(updateUser, () => {});
  }, [result, status, updateUser]);

  if (!result) return <PageLoader label={t('verify.checking')} />;
  if (!result.ok) {
    return (
      <Page title={t('verify.linkFailed')}>
        <Alert kind="error">{result.message}</Alert>
        <div className="row mt-4">
          <Button variant="primary" to={status === 'authenticated' ? '/verify-email' : '/login'}>
            {status === 'authenticated' ? t('verify.enterCodeInstead') : t('auth.submitLogin')}
          </Button>
        </div>
      </Page>
    );
  }
  const changed = result.purpose === 'change';
  return (
    <Page title={changed ? t('verify.changedDone') : t('verify.done')}>
      <Alert kind="success">
        {changed ? t('verify.changedText', { email: result.email }) : t('verify.doneText', { email: result.email })}
      </Alert>
      <div className="row mt-4">
        <Button variant="primary" to={status === 'authenticated' && user ? '/today' : '/login'}>
          {status === 'authenticated' ? t('verify.continue') : t('auth.submitLogin')}
        </Button>
      </div>
    </Page>
  );
}

/** Вошли, но почта не подтверждена: вводим код. Здесь же можно исправить ошибку в адресе. */
function CodeEntry() {
  const { t } = useI18n();
  const { user, updateUser, logout } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [mode, setMode] = useState('verify'); // verify — код регистрации; change — код на новый адрес
  const [target, setTarget] = useState(user.email); // куда ушло письмо
  const [left, restart] = useCountdown(RESEND_SECONDS);
  const [resending, setResending] = useState(false);
  const [editing, setEditing] = useState(false);
  const form = useForm({ code: '' });
  const change = useForm({ new_email: '', password: '' });

  async function confirm(event) {
    event?.preventDefault();
    if (form.values.code.length !== 6) {
      form.validate({ code: t('verify.codeShort') });
      return;
    }
    const saved = await form.submit(({ code }) =>
      mode === 'change' ? api.users.confirmEmailChange(code) : api.auth.verifyEmail(code),
    );
    if (saved) {
      updateUser(saved);
      toast.success(t('verify.done'));
      navigate(safeNext(params.get('next')), { replace: true });
    }
  }

  async function resend() {
    setResending(true);
    try {
      const sent = await api.auth.resendCode();
      toast.success(t('verify.resent', { email: sent.email }));
      restart(sent.resend_after_seconds);
    } catch (error) {
      toast.error(error.message);
    } finally {
      setResending(false);
    }
  }

  async function sendToNewEmail(event) {
    event.preventDefault();
    const v = change.values;
    const valid = change.validate({
      new_email: !EMAIL_RE.test(v.new_email.trim()) && t('common.emailHint'),
      password: !v.password && t('auth.enterPassword'),
    });
    if (!valid) return;
    const sent = await change.submit((values) => api.users.requestEmailChange(values.new_email.trim(), values.password));
    if (sent) {
      setMode('change');
      setTarget(sent.email);
      setEditing(false);
      form.reset({ code: '' });
      restart(sent.resend_after_seconds);
    }
  }

  // ввели все шесть цифр — подтверждаем сразу, без нажатия кнопки
  const code = form.values.code;
  useEffect(() => {
    if (code.length === 6 && !form.busy) confirm();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- срабатывает только на шестую цифру
  }, [code]);

  return (
    <Page title={t('verify.title')} description={t('verify.sent', { email: target })}>
      <form className="form auth-form" onSubmit={confirm} noValidate>
        {form.general && <Alert kind="error">{form.general}</Alert>}
        <CodeField
          label={t('verify.code')}
          hint={t('verify.codeHint')}
          value={code}
          onChange={form.change('code')}
          error={form.errors.code}
        />
        <div className="row">
          <Button variant="primary" type="submit" loading={form.busy}>
            {t('verify.submit')}
          </Button>
          {mode === 'verify' && (
            <Button variant="ghost" icon="refresh" onClick={resend} disabled={left > 0} loading={resending}>
              {left > 0 ? t('verify.resendIn', { seconds: left }) : t('verify.resend')}
            </Button>
          )}
        </div>
      </form>

      <div className="verify-extra">
        {!editing ? (
          <p className="auth-switch">
            {t('verify.wrongEmail')}{' '}
            <button type="button" className="plain-link" onClick={() => setEditing(true)}>
              {t('verify.changeEmail')}
            </button>
            {' · '}
            <button type="button" className="plain-link" onClick={logout}>
              {t('shell.logout')}
            </button>
          </p>
        ) : (
          <form className="form auth-form" onSubmit={sendToNewEmail} noValidate>
            {change.general && <Alert kind="error">{change.general}</Alert>}
            <Field
              label={t('verify.newEmail')}
              type="email"
              value={change.values.new_email}
              onChange={change.change('new_email')}
              error={change.errors.new_email}
              autoComplete="email"
              autoFocus
            />
            <Field
              label={t('verify.passwordForChange')}
              type="password"
              value={change.values.password}
              onChange={change.change('password')}
              error={change.errors.password}
              autoComplete="current-password"
            />
            <div className="row">
              <Button type="submit" icon="mail" loading={change.busy}>
                {t('verify.sendToNew')}
              </Button>
              <Button variant="ghost" onClick={() => setEditing(false)}>
                {t('common.cancel')}
              </Button>
            </div>
          </form>
        )}
      </div>
    </Page>
  );
}

export default function VerifyEmail() {
  const { t } = useI18n();
  useTitle(t('verify.title'));
  const [params] = useSearchParams();
  const { status, user } = useAuth();
  const navigate = useNavigate();
  const token = params.get('token');

  // без токена страница нужна только вошедшему с неподтверждённой почтой
  useEffect(() => {
    if (token || status === 'loading') return;
    if (status !== 'authenticated') navigate('/login', { replace: true });
    else if (user?.email_verified) navigate('/today', { replace: true });
  }, [token, status, user, navigate]);

  if (token) return <LinkCheck token={token} />;
  if (status !== 'authenticated' || user?.email_verified) return <PageLoader />;
  return <CodeEntry />;
}
