import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import * as api from '../api/endpoints';
import { Dialog } from '../components/Dialog';
import { GroupFormDialog } from '../components/GroupFormDialog';
import { GroupRow } from '../components/GroupRow';
import { Button, EmptyState, Field, Page, PageError, SkeletonRows } from '../components/ui';
import { useRealtime } from '../context/RealtimeContext';
import { useAsync } from '../hooks/useAsync';
import { useTitle } from '../hooks/misc';
import { useI18n } from '../i18n/I18nProvider';

/** Код из того, что вставил человек: «K7QX-MA2P», «k7qxma2p» или целая ссылка …/join/K7QXMA2P. */
function inviteCode(value) {
  return value.trim().split('/').filter(Boolean).pop() ?? '';
}

function JoinDialog({ open, onClose }) {
  const { t } = useI18n();
  const navigate = useNavigate();
  const [code, setCode] = useState('');
  useEffect(() => {
    if (open) setCode('');
  }, [open]);

  return (
    <Dialog
      open={open}
      title={t('groups.joinTitle')}
      onClose={onClose}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            {t('common.cancel')}
          </Button>
          <Button variant="primary" type="submit" form="join-form" disabled={inviteCode(code).length < 4}>
            {t('groups.find')}
          </Button>
        </>
      }
    >
      <form
        id="join-form"
        className="form"
        onSubmit={(e) => {
          e.preventDefault();
          // сервер сам убирает дефисы и пробелы и не различает регистр
          navigate(`/join/${encodeURIComponent(inviteCode(code))}`);
        }}
      >
        <Field
          label={t('groups.codeLabel')}
          value={code}
          onChange={(e) => setCode(e.target.value)}
          placeholder={t('groups.codePlaceholder')}
          hint={t('groups.codeHint')}
          autoComplete="off"
        />
      </form>
    </Dialog>
  );
}

export default function Groups() {
  const { t } = useI18n();
  useTitle(t('groups.title'));
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const { unread } = useRealtime();
  const groups = useAsync(() => api.groups.mine(), []);
  const [creating, setCreating] = useState(false);
  const [joining, setJoining] = useState(false);

  // /groups?new=1 и /groups?join=1 — ссылки с других страниц сразу открывают нужное окно
  useEffect(() => {
    if (params.get('new')) setCreating(true);
    if (params.get('join')) setJoining(true);
    if (params.get('new') || params.get('join')) setParams({}, { replace: true });
  }, [params, setParams]);

  if (groups.error) return <PageError error={groups.error} onRetry={groups.reload} />;

  return (
    <Page
      title={t('groups.title')}
      actions={
        <>
          <Button icon="key" onClick={() => setJoining(true)}>
            {t('groups.join')}
          </Button>
          <Button variant="primary" icon="plus" onClick={() => setCreating(true)}>
            {t('groups.create')}
          </Button>
        </>
      }
    >
      {!groups.data ? (
        <SkeletonRows rows={3} height={64} />
      ) : groups.data.length === 0 ? (
        <EmptyState
          icon="users"
          title={t('groups.empty.title')}
          action={
            <div className="row">
              <Button variant="primary" icon="plus" onClick={() => setCreating(true)}>
                {t('groups.create')}
              </Button>
              <Button icon="key" onClick={() => setJoining(true)}>
                {t('groups.join')}
              </Button>
            </div>
          }
        >
          {t('groups.empty.text')}
        </EmptyState>
      ) : (
        <div className="list">
          {groups.data.map((g) => (
            <GroupRow key={g.id} group={g} unread={unread[g.id] ?? g.unread_count} />
          ))}
        </div>
      )}

      <GroupFormDialog
        open={creating}
        onClose={() => setCreating(false)}
        onSaved={(group) => {
          setCreating(false);
          navigate(`/groups/${group.id}`);
        }}
      />
      <JoinDialog open={joining} onClose={() => setJoining(false)} />
    </Page>
  );
}
