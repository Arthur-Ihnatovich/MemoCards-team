import { useMemo, useRef, useState } from 'react';
import { setTokens } from '../api/client';
import * as api from '../api/endpoints';
import { Dialog } from '../components/Dialog';
import { Alert, Avatar, Button, Field, FieldLabel, InfoTip, Page, Section, Segmented } from '../components/ui';
import { useAppearance } from '../context/AppearanceContext';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { useForm } from '../hooks/useForm';
import { useTitle } from '../hooks/misc';
import { useI18n } from '../i18n/I18nProvider';
import { squareImage } from '../lib/image';
import { formatDate } from '../lib/format';

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

// часовые пояса, которые выбирают чаще всего, — в начале списка
const POPULAR_TIMEZONES = [
  'Europe/Minsk',
  'Europe/Moscow',
  'Europe/Kaliningrad',
  'Europe/Warsaw',
  'Europe/Vilnius',
  'Europe/Kyiv',
  'Europe/Berlin',
  'Europe/London',
  'Asia/Almaty',
  'Asia/Tashkent',
  'UTC',
];

/** Все часовые пояса, которые знает браузер (если он умеет их перечислить). */
function allTimezones() {
  try {
    return typeof Intl.supportedValuesOf === 'function' ? Intl.supportedValuesOf('timeZone') : [];
  } catch {
    return [];
  }
}

const tzLabel = (tz) => tz.replaceAll('_', ' ');

/**
 * Шапка профиля с фото (задание 6/3): аватарка, имя, почта и кнопки «Загрузить / Убрать фото».
 * Картинка обрезается до квадрата 256×256 прямо в браузере и только потом уходит на сервер.
 */
function ProfileHeader() {
  const { t } = useI18n();
  const { user, updateUser, isAdmin } = useAuth();
  const toast = useToast();
  const inputRef = useRef(null);
  const [busy, setBusy] = useState(false);

  async function upload(file) {
    if (!file) return;
    if (!file.type.startsWith('image/')) {
      toast.error(t('profile.photo.notImage'));
      return;
    }
    setBusy(true);
    try {
      const square = await squareImage(file, 256);
      updateUser(await api.users.uploadAvatar(square));
      toast.success(t('profile.photo.saved'));
    } catch (error) {
      toast.error(error.fields?.file ?? error.message ?? t('profile.photo.notImage'));
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    setBusy(true);
    try {
      updateUser(await api.users.deleteAvatar());
      toast.success(t('profile.photo.removed'));
    } catch (error) {
      toast.error(error.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="profile-id">
      <Avatar name={user.display_name} src={user.avatar_url} size="xl" />
      <div className="stack stack--tight">
        <div>
          <div className="h3">
            {user.display_name} {isAdmin && <span className="tag">{t('profile.adminTag')}</span>}
          </div>
          <div className="muted small">
            {user.email} · {t('profile.since', { date: formatDate(user.created_at) })}
          </div>
        </div>
        <div className="row">
          <Button size="sm" icon="camera" loading={busy} onClick={() => inputRef.current?.click()}>
            {user.avatar_url ? t('profile.photo.change') : t('profile.photo.upload')}
          </Button>
          {user.avatar_url && (
            <Button size="sm" variant="ghost" danger icon="trash" disabled={busy} onClick={remove}>
              {t('profile.photo.remove')}
            </Button>
          )}
          <InfoTip>{t('profile.photo.hint')}</InfoTip>
        </div>
      </div>
      <input
        ref={inputRef}
        type="file"
        accept="image/png,image/jpeg,image/webp"
        className="visually-hidden"
        tabIndex={-1}
        aria-hidden
        onChange={(e) => {
          upload(e.target.files?.[0]);
          e.target.value = '';
        }}
      />
    </div>
  );
}

/** Смена почты: сначала новый адрес и пароль, потом код из письма на новый адрес. */
function EmailDialog({ open, onClose }) {
  const { t } = useI18n();
  const { updateUser } = useAuth();
  const toast = useToast();
  const [sentTo, setSentTo] = useState(null);
  const request = useForm({ new_email: '', password: '' });
  const confirmForm = useForm({ code: '' });

  const close = () => {
    setSentTo(null);
    request.reset({ new_email: '', password: '' });
    confirmForm.reset({ code: '' });
    onClose();
  };

  async function sendCode(event) {
    event.preventDefault();
    const v = request.values;
    const valid = request.validate({
      new_email: !EMAIL_RE.test(v.new_email.trim()) && t('common.emailHint'),
      password: !v.password && t('auth.enterPassword'),
    });
    if (!valid) return;
    const sent = await request.submit((values) => api.users.requestEmailChange(values.new_email.trim(), values.password));
    if (sent) setSentTo(sent.email);
  }

  async function confirmCode(event) {
    event.preventDefault();
    if (confirmForm.values.code.length !== 6) {
      confirmForm.validate({ code: t('verify.codeShort') });
      return;
    }
    const user = await confirmForm.submit(({ code }) => api.users.confirmEmailChange(code));
    if (user) {
      updateUser(user);
      toast.success(t('profile.email.changed'));
      close();
    }
  }

  return (
    <Dialog open={open} title={t('profile.email.change')} onClose={close}>
      {!sentTo ? (
        <form className="form" onSubmit={sendCode} noValidate>
          <p className="muted">{t('profile.email.step1')}</p>
          {request.general && <Alert kind="error">{request.general}</Alert>}
          <Field
            label={t('verify.newEmail')}
            type="email"
            value={request.values.new_email}
            onChange={request.change('new_email')}
            error={request.errors.new_email}
            autoComplete="email"
          />
          <Field
            label={t('verify.passwordForChange')}
            type="password"
            value={request.values.password}
            onChange={request.change('password')}
            error={request.errors.password}
            autoComplete="current-password"
          />
          <div>
            <Button type="submit" variant="primary" icon="mail" loading={request.busy}>
              {t('verify.sendToNew')}
            </Button>
          </div>
        </form>
      ) : (
        <form className="form" onSubmit={confirmCode} noValidate>
          <p className="muted">{t('profile.email.step2', { email: sentTo })}</p>
          {confirmForm.general && <Alert kind="error">{confirmForm.general}</Alert>}
          <Field
            label={t('verify.code')}
            value={confirmForm.values.code}
            onChange={(e) => confirmForm.change('code')(e.target.value.replace(/\D/g, '').slice(0, 6))}
            error={confirmForm.errors.code}
            inputMode="numeric"
            autoComplete="one-time-code"
            className="code-field"
            placeholder="000000"
            autoFocus
          />
          <div>
            <Button type="submit" variant="primary" loading={confirmForm.busy}>
              {t('verify.submit')}
            </Button>
          </div>
        </form>
      )}
    </Dialog>
  );
}

export default function Profile() {
  const { t } = useI18n();
  useTitle(t('profile.title'));
  const { user, updateUser } = useAuth();
  const { mode, setMode, skin, setSkin } = useAppearance();
  const toast = useToast();
  const [emailOpen, setEmailOpen] = useState(false);

  const profile = useForm({
    display_name: user.display_name,
    daily_new_limit: String(user.daily_new_limit),
    daily_review_limit: String(user.daily_review_limit),
    timezone: user.timezone,
    answer_buttons: user.answer_buttons ?? 2,
  });
  const password = useForm({ current_password: '', new_password: '', repeat_password: '' });

  const popular = useMemo(() => [...new Set([user.timezone, ...POPULAR_TIMEZONES])], [user.timezone]);
  const others = useMemo(() => allTimezones().filter((tz) => !popular.includes(tz)), [popular]);

  async function saveProfile(event) {
    event.preventDefault();
    const v = profile.values;
    const inRange = (value, max) => /^\d+$/.test(value) && Number(value) <= max;
    const valid = profile.validate({
      display_name: v.display_name.trim().length < 2 && t('common.minChars', { n: 2 }),
      daily_new_limit: !inRange(v.daily_new_limit, 500) && t('profile.range500'),
      daily_review_limit: !inRange(v.daily_review_limit, 5000) && t('profile.range5000'),
    });
    if (!valid) return;
    const saved = await profile.submit((values) =>
      api.users.update({
        display_name: values.display_name.trim(),
        daily_new_limit: Number(values.daily_new_limit),
        daily_review_limit: Number(values.daily_review_limit),
        timezone: values.timezone,
        answer_buttons: values.answer_buttons,
      }),
    );
    if (saved) {
      updateUser(saved);
      toast.success(t('profile.saved'));
    }
  }

  async function changePassword(event) {
    event.preventDefault();
    const v = password.values;
    const valid = password.validate({
      new_password: v.new_password.length < 8 && t('profile.minEight'),
      repeat_password: v.repeat_password !== v.new_password && t('profile.passwordsDiffer'),
    });
    if (!valid) return;
    const tokens = await password.submit((values) => api.users.changePassword(values.current_password, values.new_password));
    if (tokens) {
      setTokens(tokens);
      password.reset({ current_password: '', new_password: '', repeat_password: '' });
      toast.success(t('profile.passwordChanged'));
    }
  }

  return (
    <Page
      title={t('profile.title')}
      toc={[
        { id: 'study', label: t('profile.toc.study') },
        { id: 'email', label: t('profile.toc.email') },
        { id: 'look', label: t('profile.toc.look') },
        { id: 'password', label: t('profile.toc.password') },
      ]}
    >
      <ProfileHeader />

      <Section id="study" title={t('profile.toc.study')}>
        <form className="form narrow-form" onSubmit={saveProfile} noValidate>
          {profile.general && <Alert kind="error">{profile.general}</Alert>}
          <Field
            label={t('profile.name')}
            value={profile.values.display_name}
            onChange={profile.change('display_name')}
            error={profile.errors.display_name}
            maxLength={60}
            autoComplete="name"
          />
          <div className="pair">
            <Field
              label={t('profile.newPerDay')}
              type="number"
              min={0}
              max={500}
              value={profile.values.daily_new_limit}
              onChange={profile.change('daily_new_limit')}
              error={profile.errors.daily_new_limit}
              hint={t('profile.newPerDayHint')}
            />
            <Field
              label={t('profile.reviewsPerDay')}
              type="number"
              min={0}
              max={5000}
              value={profile.values.daily_review_limit}
              onChange={profile.change('daily_review_limit')}
              error={profile.errors.daily_review_limit}
              hint={t('profile.reviewsPerDayHint')}
            />
          </div>
          <div className="field">
            <FieldLabel as="span" id="answer-buttons-label" hintId="answer-buttons-hint" hint={t('profile.buttonsHint')}>
              {t('profile.buttons')}
            </FieldLabel>
            <Segmented
              labelledBy="answer-buttons-label"
              describedBy="answer-buttons-hint"
              value={profile.values.answer_buttons}
              onChange={profile.change('answer_buttons')}
              options={[
                { value: 2, label: t('profile.two') },
                { value: 4, label: t('profile.four') },
              ]}
            />
          </div>
          <Field
            as="select"
            label={t('profile.timezone')}
            value={profile.values.timezone}
            onChange={profile.change('timezone')}
            error={profile.errors.timezone}
            hint={t('profile.timezoneHint')}
          >
            <optgroup label={t('profile.popularZones')}>
              {popular.map((tz) => (
                <option key={tz} value={tz}>
                  {tzLabel(tz)}
                </option>
              ))}
            </optgroup>
            {others.length > 0 && (
              <optgroup label={t('profile.allZones')}>
                {others.map((tz) => (
                  <option key={tz} value={tz}>
                    {tzLabel(tz)}
                  </option>
                ))}
              </optgroup>
            )}
          </Field>
          <div>
            <Button variant="primary" type="submit" loading={profile.busy}>
              {t('common.save')}
            </Button>
          </div>
        </form>
      </Section>

      <Section id="email" title={t('profile.toc.email')}>
        <div className="row">
          <span>
            {t('profile.email.current', { email: user.email })}{' '}
            <span className="tag tag--success">{t('profile.email.verified')}</span>
          </span>
          <Button icon="mail" onClick={() => setEmailOpen(true)}>
            {t('profile.email.change')}
          </Button>
        </div>
        <EmailDialog open={emailOpen} onClose={() => setEmailOpen(false)} />
      </Section>

      <Section id="look" title={t('profile.toc.look')}>
        <div className="settings">
          <div className="field">
            <FieldLabel as="span" id="theme-label">
              {t('profile.theme')}
            </FieldLabel>
            <Segmented
              labelledBy="theme-label"
              value={mode}
              onChange={setMode}
              options={[
                { value: 'light', label: t('profile.theme.light'), icon: 'sun' },
                { value: 'dark', label: t('profile.theme.dark'), icon: 'moon' },
                { value: 'system', label: t('profile.theme.system'), icon: 'monitor' },
              ]}
            />
          </div>
          <div className="field">
            <FieldLabel as="span" id="skin-label">
              {t('profile.color')}
            </FieldLabel>
            <Segmented
              labelledBy="skin-label"
              value={skin}
              onChange={setSkin}
              options={[
                { value: 'blue', label: t('profile.color.blue'), swatch: 'blue' },
                { value: 'cherry', label: t('profile.color.cherry'), swatch: 'cherry' },
              ]}
            />
          </div>
        </div>
      </Section>

      <Section id="password" title={t('profile.toc.password')}>
        <form className="form narrow-form" onSubmit={changePassword} noValidate>
          {password.general && <Alert kind="error">{password.general}</Alert>}
          <Field
            label={t('profile.currentPassword')}
            type="password"
            autoComplete="current-password"
            value={password.values.current_password}
            onChange={password.change('current_password')}
            error={password.errors.current_password}
          />
          <Field
            label={t('profile.newPassword')}
            type="password"
            autoComplete="new-password"
            value={password.values.new_password}
            onChange={password.change('new_password')}
            error={password.errors.new_password}
            hint={t('profile.newPasswordHint')}
          />
          <Field
            label={t('profile.repeatPassword')}
            type="password"
            autoComplete="new-password"
            value={password.values.repeat_password}
            onChange={password.change('repeat_password')}
            error={password.errors.repeat_password}
          />
          <div>
            <Button
              type="submit"
              loading={password.busy}
              disabled={!password.values.current_password || !password.values.new_password}
            >
              {t('profile.changePassword')}
            </Button>
          </div>
        </form>
      </Section>
    </Page>
  );
}
