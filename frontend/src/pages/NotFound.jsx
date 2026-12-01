import { BareShell } from '../components/AppShell';
import { Button, Page } from '../components/ui';
import { useAuth } from '../context/AuthContext';
import { useTitle } from '../hooks/misc';
import { useI18n } from '../i18n/I18nProvider';

function Content() {
  const { t } = useI18n();
  const { status } = useAuth();
  return (
    <Page title={t('notFound.title')} description={t('notFound.text')}>
      <div className="row">
        <Button variant="primary" icon="arrow-left" to={status === 'authenticated' ? '/today' : '/'}>
          {t('common.toHome')}
        </Button>
      </div>
    </Page>
  );
}

/** embedded — внутри уже открытого каркаса приложения (например, нет прав на раздел). */
export default function NotFound({ embedded }) {
  const { t } = useI18n();
  useTitle(t('notFound.title'));
  if (embedded) return <Content />;
  return (
    <BareShell>
      <Content />
    </BareShell>
  );
}
