import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { Alert, Button, Field, Page } from '../components/ui';
import { useAuth } from '../context/AuthContext';
import { useForm } from '../hooks/useForm';
import { useTitle } from '../hooks/misc';
import { useI18n } from '../i18n/I18nProvider';
import { safeNext } from '../lib/safeRedirect';

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function nextQuery(params) {
  const next = params.get('next');
  return next ? `?next=${encodeURIComponent(safeNext(next))}` : '';
}

/** Часовой пояс браузера (Europe/Minsk и т.п.): от него зависит, когда для человека начинается «сегодня». */
function browserTimezone() {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || undefined;
  } catch {
    return undefined;
  }
}

export function Login() {
  const { t } = useI18n();
  useTitle(t('auth.login.title'));
  const { login, notice } = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const form = useForm({ email: '', password: '' });

  async function submit(event) {
    event.preventDefault();
    const v = form.values;
    const valid = form.validate({
      email: !EMAIL_RE.test(v.email.trim()) && t('common.emailHint'),
      password: !v.password && t('auth.enterPassword'),
    });
    if (!valid) return;
    const user = await form.submit((values) => login(values.email.trim(), values.password));
    // почта не подтверждена — сначала экран с кодом из письма
    if (user) navigate(user.email_verified ? safeNext(params.get('next')) : '/verify-email', { replace: true });
  }

  return (
    <Page title={t('auth.login.title')}>
      <form className="form auth-form" onSubmit={submit} noValidate>
        {notice && <Alert kind="warning">{notice}</Alert>}
        {form.general && <Alert kind="error">{form.general}</Alert>}
        <Field
          label={t('auth.email')}
          type="email"
          value={form.values.email}
          onChange={form.change('email')}
          error={form.errors.email}
          autoComplete="email"
          placeholder="name@mail.ru"
          autoFocus
        />
        <Field
          label={t('auth.password')}
          type="password"
          value={form.values.password}
          onChange={form.change('password')}
          error={form.errors.password}
          autoComplete="current-password"
        />
        <div>
          <Button variant="primary" type="submit" loading={form.busy}>
            {t('auth.submitLogin')}
          </Button>
        </div>
      </form>
      <p className="auth-switch">
        {t('auth.noAccount')}{' '}
        <Link className="plain-link" to={`/register${nextQuery(params)}`}>
          {t('auth.toRegister')}
        </Link>
      </p>
    </Page>
  );
}

export function Register() {
  const { t } = useI18n();
  useTitle(t('auth.register.title'));
  const { register } = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const form = useForm({ display_name: '', email: '', password: '' });
  const password = form.values.password;

  const rules = [
    { ok: password.length >= 8, label: t('auth.rule.length') },
    { ok: /\p{L}/u.test(password) && /\d/.test(password), label: t('auth.rule.mix') },
  ];

  async function submit(event) {
    event.preventDefault();
    const v = form.values;
    const valid = form.validate({
      display_name: v.display_name.trim().length < 2 && t('common.minChars', { n: 2 }),
      email: !EMAIL_RE.test(v.email.trim()) && t('common.emailHint'),
      password: !rules.every((r) => r.ok) && t('auth.passwordBad'),
    });
    if (!valid) return;
    const user = await form.submit((values) =>
      register({
        display_name: values.display_name.trim(),
        email: values.email.trim(),
        password: values.password,
        timezone: browserTimezone(),
      }),
    );
    // аккаунт создан, письмо с кодом ушло — дальше экран подтверждения почты (задание 6/3)
    if (user) navigate(`/verify-email${nextQuery(params)}`, { replace: true });
  }

  return (
    <Page title={t('auth.register.title')}>
      <form className="form auth-form" onSubmit={submit} noValidate>
        {form.general && <Alert kind="error">{form.general}</Alert>}
        <Field
          label={t('auth.name')}
          value={form.values.display_name}
          onChange={form.change('display_name')}
          error={form.errors.display_name}
          autoComplete="name"
          hint={t('auth.nameHint')}
          maxLength={60}
          autoFocus
        />
        <Field
          label={t('auth.email')}
          type="email"
          value={form.values.email}
          onChange={form.change('email')}
          error={form.errors.email}
          autoComplete="email"
          placeholder="name@mail.ru"
        />
        <Field
          label={t('auth.password')}
          type="password"
          value={password}
          onChange={form.change('password')}
          error={form.errors.password}
          autoComplete="new-password"
        />
        <ul className="checklist" aria-label={t('auth.passwordRules')}>
          {rules.map((rule) => (
            <li key={rule.label} className={rule.ok ? 'ok' : undefined}>
              {rule.label}
            </li>
          ))}
        </ul>
        <div>
          <Button variant="primary" type="submit" loading={form.busy}>
            {t('auth.submitRegister')}
          </Button>
        </div>
      </form>
      <p className="auth-switch">
        {t('auth.haveAccount')}{' '}
        <Link className="plain-link" to={`/login${nextQuery(params)}`}>
          {t('auth.toLogin')}
        </Link>
      </p>
    </Page>
  );
}
