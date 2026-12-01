// Расширенный полнотекстовый поиск (задание 7/3).
// Открывается из поиска в шапке (Ctrl+K → «Искать везде»), поэтому доступен с любой страницы.
// Все условия поиска живут в адресе (/search?q=…&kind=card&sort=newest): ссылкой можно поделиться,
// а кнопка «Назад» в браузере возвращает к прошлому поиску.
import { useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import * as api from '../api/endpoints';
import { Icon } from '../components/Icon';
import { SearchBar } from '../components/SearchBar';
import { Tabs } from '../components/Tabs';
import { Avatar, Button, EmptyState, Field, InfoTip, LoadError, Page, Pager, SkeletonRows } from '../components/ui';
import { useAsync } from '../hooks/useAsync';
import { useTitle } from '../hooks/misc';
import { useI18n } from '../i18n/I18nProvider';
import { relativeTime } from '../lib/format';

const SIZE = 20;
const SEARCH_DELAY_MS = 350;
const KINDS = ['all', 'deck', 'card', 'message'];
const SORTS = ['relevance', 'newest', 'oldest', 'title'];
const FILTER_KEYS = ['author', 'tag', 'from', 'to', 'sort'];

// сервер обрамляет найденные слова невидимыми символами STX (\u0002) и ETX (\u0003)
const MARK_START = '\u0002';
const MARK_END = '\u0003';

/**
 * Фрагмент текста с подсветкой: «таблица \u0002производных\u0003» → «таблица <mark>производных</mark>».
 * Режем строку по началу пометки: в каждом куске до конца пометки — найденное слово, дальше — обычный текст.
 */
export function Highlight({ text }) {
  const [before, ...chunks] = text.split(MARK_START);
  return (
    <>
      {before}
      {chunks.map((chunk, i) => {
        const [word, after = ''] = chunk.split(MARK_END);
        return (
          <span key={i}>
            <mark>{word}</mark>
            {after}
          </span>
        );
      })}
    </>
  );
}

/** Куда ведёт результат: колода, карточка (страница её колоды), чат группы или личная переписка. */
function linkFor(hit) {
  if (hit.kind === 'message') return hit.group_id ? `/groups/${hit.group_id}` : `/messages/${hit.peer_id}`;
  return `/decks/${hit.deck_id}`;
}

function caption(hit, t) {
  if (hit.kind === 'deck') return t('search.type.deck');
  if (hit.kind === 'card') return t('search.type.card', { deck: hit.title });
  return hit.group_id ? t('search.type.group', { group: hit.title }) : t('search.type.direct', { name: hit.title });
}

const ICONS = { deck: 'deck', card: 'list', message: 'chat' };

function Hit({ hit }) {
  const { t } = useI18n();
  return (
    <article className="hit">
      <Link className="hit__cover" to={linkFor(hit)} aria-label={caption(hit, t)} />
      <div className="hit__icon" aria-hidden>
        <Icon name={ICONS[hit.kind]} />
      </div>
      <div className="hit__body">
        <div className="hit__caption">{caption(hit, t)}</div>
        <p className="hit__snippet">
          <Highlight text={hit.snippet} />
        </p>
        <div className="hit__meta">
          {hit.author && (
            <span className="hit__author">
              <Avatar name={hit.author.display_name} src={hit.author.avatar_url} size="sm" />
              {hit.author.display_name}
            </span>
          )}
          <time dateTime={hit.happened_at}>{relativeTime(hit.happened_at)}</time>
        </div>
      </div>
    </article>
  );
}

export default function Search() {
  const { t } = useI18n();
  useTitle(t('search.title'));
  const [params, setParams] = useSearchParams();
  const q = params.get('q') ?? '';
  const kind = KINDS.includes(params.get('kind')) ? params.get('kind') : 'all';
  const author = params.get('author') ?? '';
  const tag = params.get('tag') ?? '';
  const from = params.get('from') ?? '';
  const to = params.get('to') ?? '';
  const sort = SORTS.includes(params.get('sort')) ? params.get('sort') : 'relevance';
  const page = Number(params.get('page') ?? 1);
  const [input, setInput] = useState(q);
  const [authorInput, setAuthorInput] = useState(author);
  const timers = useRef({}); // свой таймер у поля запроса и у поля автора

  const tags = useAsync(() => api.decks.tags(), []);
  const ready = q.trim().length >= 2;
  const results = useAsync(
    () =>
      ready
        ? api.search({
            q,
            kind: kind === 'all' ? undefined : kind,
            author,
            tag,
            date_from: from,
            date_to: to,
            sort,
            page,
            size: SIZE,
          })
        : Promise.resolve(null),
    [q, kind, author, tag, from, to, sort, page],
  );

  // адрес поменялся снаружи (Ctrl+K, «Назад») — показываем его значения в полях
  useEffect(() => setInput(q), [q]);
  useEffect(() => setAuthorInput(author), [author]);
  useEffect(() => () => Object.values(timers.current).forEach(clearTimeout), []);

  const update = (changes) =>
    setParams((current) => {
      const next = new URLSearchParams(current);
      Object.entries(changes).forEach(([key, value]) => (value ? next.set(key, value) : next.delete(key)));
      if (!('page' in changes)) next.delete('page'); // новые условия — снова с первой страницы
      return next;
    });

  // текст запроса и имя автора уходят на сервер, когда человек перестал печатать
  const typed = (key, setter) => (value) => {
    setter(value);
    clearTimeout(timers.current[key]);
    timers.current[key] = setTimeout(() => update({ [key]: value.trim() }), SEARCH_DELAY_MS);
  };

  const data = results.data;
  const counts = data?.counts ?? { deck: 0, card: 0, message: 0 };
  const allCount = counts.deck + counts.card + counts.message;
  const filtered = FILTER_KEYS.some((key) => params.get(key));
  const pages = data ? Math.max(1, Math.ceil(data.total / SIZE)) : 1;

  return (
    <Page wide title={t('search.title')}>
      <div className="search-page">
        <div className="search-page__query">
          <SearchBar
            value={input}
            onChange={typed('q', setInput)}
            placeholder={t('search.placeholder')}
            label={t('search.label')}
          />
          <InfoTip>{t('search.hint')}</InfoTip>
        </div>

        <div className="search-filters" role="group" aria-label={t('search.filters')}>
          <Field
            label={t('search.author')}
            value={authorInput}
            onChange={(e) => typed('author', setAuthorInput)(e.target.value)}
            placeholder={t('search.authorPlaceholder')}
            autoComplete="off"
          />
          <Field as="select" label={t('search.tag')} value={tag} onChange={(e) => update({ tag: e.target.value })}>
            <option value="">{t('search.anyTag')}</option>
            {(tags.data ?? []).map((item) => (
              <option key={item.name} value={item.name}>
                {item.name}
              </option>
            ))}
          </Field>
          <Field
            label={t('search.from')}
            type="date"
            value={from}
            max={to || undefined}
            onChange={(e) => update({ from: e.target.value })}
          />
          <Field
            label={t('search.to')}
            type="date"
            value={to}
            min={from || undefined}
            onChange={(e) => update({ to: e.target.value })}
          />
          <Field
            as="select"
            label={t('search.sort')}
            value={sort}
            onChange={(e) => update({ sort: e.target.value === 'relevance' ? '' : e.target.value })}
          >
            {SORTS.map((value) => (
              <option key={value} value={value}>
                {t(`search.sort.${value}`)}
              </option>
            ))}
          </Field>
          {filtered && (
            <Button
              size="sm"
              variant="ghost"
              icon="x"
              className="self-end"
              onClick={() => update({ author: '', tag: '', from: '', to: '', sort: '' })}
            >
              {t('search.reset')}
            </Button>
          )}
        </div>

        {!ready ? (
          <EmptyState icon="search" title={t('search.start.title')}>
            {t('search.start.text')}
          </EmptyState>
        ) : (
          <Tabs
            label={t('search.kinds')}
            value={kind}
            onChange={(value) => update({ kind: value === 'all' ? '' : value })}
            tabs={[
              { id: 'all', label: t('search.kind.all', { n: allCount }) },
              { id: 'deck', label: t('search.kind.deck', { n: counts.deck }) },
              { id: 'card', label: t('search.kind.card', { n: counts.card }) },
              { id: 'message', label: t('search.kind.message', { n: counts.message }) },
            ]}
          >
            {results.error ? (
              <LoadError error={results.error} onRetry={results.reload} />
            ) : !data ? (
              <SkeletonRows rows={4} height={88} />
            ) : data.items.length === 0 ? (
              <EmptyState icon="search" title={t('search.nothing.title')}>
                {t('search.nothing.text')}
              </EmptyState>
            ) : (
              <>
                <p className="muted small mb-3" role="status">
                  {t('search.found', { n: data.total })}
                </p>
                <div className="hits">
                  {data.items.map((hit) => (
                    <Hit key={`${hit.kind}-${hit.id}`} hit={hit} />
                  ))}
                </div>
                <Pager page={page} pages={pages} onChange={(value) => update({ page: value > 1 ? String(value) : '' })} />
              </>
            )}
          </Tabs>
        )}
      </div>
    </Page>
  );
}
