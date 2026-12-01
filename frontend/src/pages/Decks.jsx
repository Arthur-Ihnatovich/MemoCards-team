import { useEffect, useMemo, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import * as api from '../api/endpoints';
import { DeckFormDialog } from '../components/DeckFormDialog';
import { SearchBar } from '../components/SearchBar';
import { Button, DeckTable, EmptyState, Page, PageError, SkeletonRows } from '../components/ui';
import { useAsync } from '../hooks/useAsync';
import { useTitle } from '../hooks/misc';
import { useI18n } from '../i18n/I18nProvider';

export default function Decks() {
  const { t } = useI18n();
  useTitle(t('decks.title'));
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const decks = useAsync(() => api.decks.mine(), []);
  const [creating, setCreating] = useState(false);
  const [query, setQuery] = useState('');

  // ссылка /decks?new=1 («+» в меню слева, «Новая колода» на других страницах) сразу открывает создание
  useEffect(() => {
    if (params.get('new')) {
      setCreating(true);
      setParams({}, { replace: true });
    }
  }, [params, setParams]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!decks.data || !q) return decks.data ?? [];
    return decks.data.filter((d) => d.title.toLowerCase().includes(q) || d.tags.some((tag) => tag.includes(q)));
  }, [decks.data, query]);

  if (decks.error) return <PageError error={decks.error} onRetry={decks.reload} />;

  return (
    <Page
      title={t('decks.title')}
      actions={
        <Button variant="primary" icon="plus" onClick={() => setCreating(true)}>
          {t('decks.new')}
        </Button>
      }
    >
      {decks.data?.length > 5 && <SearchBar value={query} onChange={setQuery} placeholder={t('decks.find')} />}

      {!decks.data ? (
        <SkeletonRows rows={4} />
      ) : decks.data.length === 0 ? (
        <EmptyState
          icon="deck"
          title={t('decks.empty.title')}
          action={
            <div className="row">
              <Button variant="primary" icon="plus" onClick={() => setCreating(true)}>
                {t('decks.new')}
              </Button>
              <Button icon="explore" to="/explore">
                {t('decks.catalog')}
              </Button>
            </div>
          }
        >
          {t('decks.empty.text')}
        </EmptyState>
      ) : filtered.length === 0 ? (
        <EmptyState icon="search" title={t('decks.nothingFound')}>
          {t('decks.tryOther')}
        </EmptyState>
      ) : (
        <DeckTable
          rows={filtered.map((deck) => ({
            id: deck.id,
            title: deck.title,
            sub: [
              t('n.cards', { count: deck.card_count }),
              deck.visibility === 'public' ? t('decks.public') : t('decks.private'),
              deck.is_hidden && t('decks.hiddenByMod'),
              deck.tags.length ? deck.tags.join(', ') : null,
            ]
              .filter(Boolean)
              .join(' · '),
            newCount: deck.new_count,
            learnCount: deck.learn_count,
            reviewCount: deck.due_count - deck.learn_count,
          }))}
        />
      )}

      <DeckFormDialog
        open={creating}
        onClose={() => setCreating(false)}
        onSaved={(deck) => {
          setCreating(false);
          navigate(`/decks/${deck.id}`);
        }}
      />
    </Page>
  );
}
