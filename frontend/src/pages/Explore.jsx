import { useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import * as api from '../api/endpoints';
import { SearchBar } from '../components/SearchBar';
import { Button, EmptyState, Page, PageError, Pager, SkeletonRows } from '../components/ui';
import { useAuth } from '../context/AuthContext';
import { useAsync } from '../hooks/useAsync';
import { useCopyDeck } from '../hooks/useCopyDeck';
import { useTitle } from '../hooks/misc';
import { useI18n } from '../i18n/I18nProvider';

const SIZE = 20;
const SEARCH_DELAY_MS = 300;

export default function Explore() {
  const { t } = useI18n();
  useTitle(t('explore.title'));
  const { user } = useAuth();
  const { copy, copying } = useCopyDeck();
  // поиск, тег и страница живут в адресе (/explore?q=…&tag=…&page=2): ссылкой можно поделиться
  const [params, setParams] = useSearchParams();
  const q = params.get('q') ?? '';
  const tag = params.get('tag') ?? '';
  const page = Number(params.get('page') ?? 1);
  const [input, setInput] = useState(q);
  const searchTimer = useRef(null);

  const tags = useAsync(() => api.decks.tags(), []);
  const results = useAsync(() => api.decks.catalog({ q, tag, page, size: SIZE }), [q, tag, page]);

  // адрес поменялся снаружи (кнопка «Назад», поиск Ctrl+K) — показываем его запрос в поле
  useEffect(() => setInput(q), [q]);
  useEffect(() => () => clearTimeout(searchTimer.current), []);

  const update = (changes) =>
    setParams((current) => {
      const next = new URLSearchParams(current);
      Object.entries(changes).forEach(([key, value]) => (value ? next.set(key, value) : next.delete(key)));
      return next;
    });

  // поиск запускается, когда человек перестал печатать
  const onSearch = (value) => {
    setInput(value);
    clearTimeout(searchTimer.current);
    searchTimer.current = setTimeout(() => update({ q: value.trim(), page: null }), SEARCH_DELAY_MS);
  };

  const goPage = (value) => {
    update({ page: value > 1 ? String(value) : null });
    window.scrollTo({ top: 0 });
  };

  const data = results.data;
  const pages = data ? Math.max(1, Math.ceil(data.total / SIZE)) : 1;

  return (
    <Page title={t('explore.title')}>
      <SearchBar value={input} onChange={onSearch} placeholder={t('explore.placeholder')} label={t('explore.label')} />

      {tags.data?.length > 0 && (
        <div className="tags mb-5" role="group" aria-label={t('explore.popularTags')}>
          {tags.data.map((item) => (
            <button
              key={item.name}
              type="button"
              className={`tag${item.name === tag ? ' active' : ''}`}
              aria-pressed={item.name === tag}
              onClick={() => update({ tag: item.name === tag ? null : item.name, page: null })}
            >
              {item.name} <span className="muted">{item.count}</span>
            </button>
          ))}
        </div>
      )}

      {results.error ? (
        <PageError error={results.error} onRetry={results.reload} />
      ) : !data ? (
        <SkeletonRows rows={4} height={96} />
      ) : data.items.length === 0 ? (
        q || tag ? (
          <EmptyState icon="search" title={t('explore.nothing.title')}>
            {t('explore.nothing.text')}
          </EmptyState>
        ) : (
          <EmptyState icon="explore" title={t('explore.empty.title')}>
            {t('explore.empty.text')}
          </EmptyState>
        )
      ) : (
        <>
          <p className="muted small mb-3" role="status">
            {t('explore.found', { n: data.total })}
          </p>
          <div className="cards-grid">
            {data.items.map((deck) => (
              <div className="link-card" key={deck.id}>
                <Link className="link-card__cover" to={`/decks/${deck.id}`} aria-label={deck.title} />
                <div className="link-card__title">{deck.title}</div>
                {deck.description && <p className="link-card__text">{deck.description}</p>}
                <div className="link-card__meta">
                  <span>{deck.owner.display_name}</span>
                  <span aria-hidden>·</span>
                  <span>{t('n.cards', { count: deck.card_count })}</span>
                  {deck.tags.slice(0, 3).map((name) => (
                    <span className="tag" key={name}>
                      {name}
                    </span>
                  ))}
                </div>
                <div className="row mt-2">
                  <Button size="sm" icon="play" to={`/study/${deck.id}`}>
                    {t('decks.study')}
                  </Button>
                  {deck.owner.id === user.id ? (
                    <span className="muted small">{t('explore.yourDeck')}</span>
                  ) : (
                    <Button size="sm" variant="ghost" icon="copy" loading={copying === deck.id} onClick={() => copy(deck)}>
                      {t('deck.copy')}
                    </Button>
                  )}
                </div>
              </div>
            ))}
          </div>
          <Pager page={page} pages={pages} onChange={goPage} />
        </>
      )}
    </Page>
  );
}
