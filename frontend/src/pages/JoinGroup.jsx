import { useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import * as api from '../api/endpoints';
import { Alert, Button, Page, PageLoader } from '../components/ui';
import { useToast } from '../context/ToastContext';
import { useAsync } from '../hooks/useAsync';
import { useTitle } from '../hooks/misc';
import { useI18n } from '../i18n/I18nProvider';

export default function JoinGroup() {
  const { t } = useI18n();
  useTitle(t('join.title'));
  const { code } = useParams();
  const navigate = useNavigate();
  const toast = useToast();
  const preview = useAsync(() => api.groups.preview(code), [code]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  async function join() {
    setBusy(true);
    setError(null);
    try {
      const group = await api.groups.join(code);
      toast.success(t('join.joined', { name: group.name }));
      navigate(`/groups/${group.id}`, { replace: true });
    } catch (e) {
      setError(e.message);
      setBusy(false);
    }
  }

  if (preview.loading) return <PageLoader />;
  if (preview.error) {
    return (
      <Page crumb={{ label: t('groups.title'), to: '/groups' }} title={t('join.broken')}>
        <div className="stack">
          <Alert kind="error">{t('join.askNew', { error: preview.error.message })}</Alert>
          <div className="row">
            <Button variant="ghost" icon="arrow-left" to="/groups">
              {t('join.toGroups')}
            </Button>
          </div>
        </div>
      </Page>
    );
  }

  const g = preview.data;
  return (
    <Page crumb={{ label: t('groups.title'), to: '/groups' }} title={g.name} description={g.description || null}>
      <div className="stack">
        <p className="facts">
          {g.subject && (
            <span>
              {t('join.subject')} <b>{g.subject}</b>
            </span>
          )}
          <span>
            <b>{t('n.members', { count: g.member_count })}</b>
          </span>
          <span>
            {t('join.owner')} <b>{g.owner.display_name}</b>
          </span>
        </p>
        {error && <Alert kind="error">{error}</Alert>}
        <div className="row">
          {g.is_member ? (
            <Button variant="primary" iconRight="arrow-right" to={`/groups/${g.id}`}>
              {t('join.open')}
            </Button>
          ) : (
            <>
              <Button variant="primary" icon="plus" loading={busy} onClick={join}>
                {t('join.join')}
              </Button>
              <Button variant="ghost" to="/groups">
                {t('join.notNow')}
              </Button>
            </>
          )}
        </div>
      </div>
    </Page>
  );
}
