import { useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import * as api from '../api/endpoints';
import { Breakdown, ForecastBars } from '../components/DeckStats';
import { DeckFormDialog } from '../components/DeckFormDialog';
import { useConfirm } from '../components/Dialog';
import { MathText } from '../components/MathText';
import { Menu } from '../components/Menu';
import { SearchBar } from '../components/SearchBar';
import { ShareDeckDialog } from '../components/ShareDeckDialog';
import { Alert, Button, Count, EmptyState, LoadError, Page, PageError, PageLoader, Section, Skeleton } from '../components/ui';
import { useToast } from '../context/ToastContext';
import { useAsync } from '../hooks/useAsync';
import { useCopyDeck } from '../hooks/useCopyDeck';
import { useTitle } from '../hooks/misc';
import { useI18n } from '../i18n/I18nProvider';

/** Хлебная крошка: откуда пришли к колоде — свои колоды, каталог или группа. */
function crumbFor(deck, t) {
  if (deck.is_owner) return { label: t('deck.crumbDecks'), to: '/decks' };
  if (deck.visibility === 'public') return { label: t('deck.crumbCatalog'), to: '/explore' };
  return { label: t('deck.crumbGroups'), to: '/groups' };
}

/** Обзор колоды — как экран колоды в Anki: сколько выучено, что ждёт сегодня, «Учить» и «Квиз». */
function Overview({ deck, stats }) {
  const { t } = useI18n();
  const st = stats.data;
  const learned = st && st.total ? Math.round((st.mastered / st.total) * 100) : 0;
  return (
    <section id="overview" className="overview" aria-label={t('deck.overview')}>
      {stats.error ? (
        <LoadError error={stats.error} onRetry={stats.reload} />
      ) : !st ? (
        <Skeleton height={96} width={260} />
      ) : (
        <>
          <div className="overview__headline">
            {t('deck.mastered', { n: st.mastered, cards: t('n.cards', { count: st.total }) })}
          </div>
          <div
            className="breakdown__bar overview__progress"
            role="img"
            aria-label={t('deck.masteredPercent', { percent: learned })}
          >
            <span className="bg-mastered" style={{ width: `${learned}%` }} />
          </div>
          <table className="overview__counts">
            <tbody>
              <tr>
                <td>
                  <abbr title={t('deck.newHint')}>{t('decks.table.new')}</abbr>:
                </td>
                <td>
                  <Count n={st.new} kind="new" />
                </td>
              </tr>
              <tr>
                <td>
                  <abbr title={t('deck.learnHint')}>{t('decks.table.learn')}</abbr>:
                </td>
                <td>
                  <Count n={st.learn_today} kind="learn" />
                </td>
              </tr>
              <tr>
                <td>
                  <abbr title={t('deck.reviewHint')}>{t('decks.table.review')}</abbr>:
                </td>
                <td>
                  <Count n={st.due_today - st.learn_today} kind="review" />
                </td>
              </tr>
            </tbody>
          </table>
        </>
      )}
      <div className="row row--center">
        <Button variant="primary" size="lg" icon="play" to={`/study/${deck.id}`} disabled={!deck.card_count}>
          {t('decks.study')}
        </Button>
        <Button size="lg" icon="quiz" to={`/quiz/${deck.id}`} disabled={deck.card_count < 4}>
          {t('deck.quiz')}
        </Button>
      </div>
      {/* пояснение только тогда, когда кнопка выключена: почему её нельзя нажать */}
      {deck.card_count < 4 && (
        <p className="overview__hint">{deck.card_count === 0 ? t('deck.addCardsHint') : t('deck.quizHint')}</p>
      )}
    </section>
  );
}

export default function DeckDetail() {
  const { t } = useI18n();
  const { deckId } = useParams();
  const navigate = useNavigate();
  const toast = useToast();
  const confirm = useConfirm();
  const { copy, copying } = useCopyDeck();
  const deck = useAsync(() => api.decks.get(deckId), [deckId]);
  const cards = useAsync(() => api.decks.cards(deckId), [deckId]);
  const stats = useAsync(() => api.decks.stats(deckId), [deckId]);
  const [editing, setEditing] = useState(false);
  const [sharing, setSharing] = useState(false);
  const [query, setQuery] = useState('');
  useTitle(deck.data?.title ?? t('deck.title'));

  // номер карточки в колоде (1, 2, 3…) — считаем один раз, а не ищем в списке для каждой строки
  const numbers = useMemo(() => new Map((cards.data ?? []).map((card, i) => [card.id, i + 1])), [cards.data]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!cards.data || !q) return cards.data ?? [];
    return cards.data.filter((c) => c.front.toLowerCase().includes(q) || c.back.toLowerCase().includes(q));
  }, [cards.data, query]);

  if (deck.error) return <PageError error={deck.error} onRetry={deck.reload} />;
  if (!deck.data) return <PageLoader />;
  const d = deck.data;
  const canEdit = d.can_edit;
  const st = stats.data;

  async function removeDeck() {
    const ok = await confirm({
      title: t('deck.deleteTitle', { title: d.title }),
      text: t('deck.deleteText', { cards: t('n.cards', { count: d.card_count }) }),
      confirmLabel: t('deck.delete'),
      danger: true,
    });
    if (!ok) return;
    try {
      await api.decks.remove(d.id);
      toast.success(t('deck.deleted'));
      navigate('/decks');
    } catch (e) {
      toast.error(e.message);
    }
  }

  async function removeCard(card) {
    const ok = await confirm({
      title: t('deck.deleteCardTitle'),
      text: t('deck.deleteCardText'),
      confirmLabel: t('common.delete'),
      danger: true,
    });
    if (!ok) return;
    try {
      await api.cards.remove(card.id);
      cards.setData((list) => list.filter((c) => c.id !== card.id));
      deck.setData((current) => ({ ...current, card_count: current.card_count - 1 }));
      stats.reload();
      toast.success(t('deck.cardDeleted'));
    } catch (e) {
      toast.error(e.message);
    }
  }

  const menuItems = [
    { label: t('deck.editSettings'), icon: 'edit', onClick: () => setEditing(true) },
    { label: t('deck.shareWithGroup'), icon: 'users', onClick: () => setSharing(true) },
    'separator',
    { label: t('deck.delete'), icon: 'trash', danger: true, onClick: removeDeck },
  ];

  return (
    <Page
      crumb={crumbFor(d, t)}
      title={d.title}
      description={d.description || null}
      actions={
        d.is_owner ? (
          <Menu items={menuItems} label={t('deck.actions')} />
        ) : (
          <Button icon="copy" loading={copying === d.id} onClick={() => copy(d)}>
            {t('deck.copy')}
          </Button>
        )
      }
      toc={[
        { id: 'overview', label: t('deck.toc.overview') },
        { id: 'cards', label: t('deck.toc.cards') },
        { id: 'stats', label: t('deck.toc.stats') },
      ]}
    >
      <p className="meta-line">
        <span>{d.is_owner ? t('deck.yours') : t('deck.author', { name: d.owner.display_name })}</span>
        <span>{d.visibility === 'public' ? t('decks.public') : t('decks.private')}</span>
        <span>{t('n.cards', { count: d.card_count })}</span>
        {d.tags.map((tag) => (
          <Link key={tag} className="tag" to={`/explore?tag=${encodeURIComponent(tag)}`}>
            {tag}
          </Link>
        ))}
      </p>

      {d.is_hidden && (
        <div className="mb-5">
          <Alert kind="warning" title={t('deck.hiddenTitle')}>
            {t('deck.hiddenText')}
          </Alert>
        </div>
      )}

      <Overview deck={d} stats={stats} />

      <Section
        id="cards"
        title={t('deck.toc.cards')}
        actions={
          canEdit && (
            <>
              <Button size="sm" icon="import" to={`/decks/${d.id}/import`}>
                {t('deck.import')}
              </Button>
              <Button size="sm" variant="primary" icon="plus" to={`/decks/${d.id}/cards/new`}>
                {t('deck.add')}
              </Button>
            </>
          )
        }
      >
        {cards.data?.length > 8 && <SearchBar value={query} onChange={setQuery} placeholder={t('deck.searchCards')} />}

        {cards.error ? (
          <LoadError error={cards.error} onRetry={cards.reload} />
        ) : !cards.data ? (
          <Skeleton height={200} />
        ) : cards.data.length === 0 ? (
          <EmptyState
            icon="deck"
            title={t('deck.noCards.title')}
            action={
              canEdit && (
                <div className="row">
                  <Button variant="primary" icon="plus" to={`/decks/${d.id}/cards/new`}>
                    {t('deck.addCard')}
                  </Button>
                  <Button icon="import" to={`/decks/${d.id}/import`}>
                    {t('deck.import')}
                  </Button>
                </div>
              )
            }
          >
            {t('deck.noCards.text')} <code>$x^2$</code>
          </EmptyState>
        ) : filtered.length === 0 ? (
          <EmptyState icon="search" title={t('decks.nothingFound')}>
            {t('decks.tryOther')}
          </EmptyState>
        ) : (
          <div className="table-wrap">
            <table className="table table--cards">
              <thead>
                <tr>
                  <th className="n">{t('deck.number')}</th>
                  <th>{t('common.question')}</th>
                  <th>{t('common.answer')}</th>
                  {canEdit && (
                    <th className="actions">
                      <span className="visually-hidden">{t('common.actions')}</span>
                    </th>
                  )}
                </tr>
              </thead>
              <tbody>
                {filtered.map((card) => (
                  <tr key={card.id}>
                    <td className="n muted">{numbers.get(card.id)}</td>
                    <td>
                      <MathText source={card.front} />
                    </td>
                    <td>
                      <MathText source={card.back} />
                    </td>
                    {canEdit && (
                      <td className="actions">
                        <Button
                          size="sm"
                          variant="ghost"
                          icon="edit"
                          to={`/decks/${d.id}/cards/${card.id}/edit`}
                          aria-label={t('deck.editCardN', { n: numbers.get(card.id) })}
                          title={t('common.edit')}
                        />
                        <Button
                          size="sm"
                          variant="ghost"
                          danger
                          icon="trash"
                          onClick={() => removeCard(card)}
                          aria-label={t('deck.deleteCardN', { n: numbers.get(card.id) })}
                          title={t('common.delete')}
                        />
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Section>

      <Section id="stats" title={t('deck.toc.stats')}>
        {stats.error ? (
          <LoadError error={stats.error} onRetry={stats.reload} />
        ) : !st ? (
          <Skeleton height={160} />
        ) : (
          <div className="stack stack--loose">
            <Breakdown stats={st} />
            <div>
              <h3 className="h3">{t('deck.weekReviews')}</h3>
              <ForecastBars forecast={st.forecast} />
            </div>
            <p className="facts">
              <span>
                {t('deck.answersTotal')} <b>{t('n.answers', { count: st.reviews_total })}</b>
              </span>
              <span>
                {t('deck.dueToday')} <b>{st.due_today}</b>
              </span>
            </p>
          </div>
        )}
      </Section>

      <DeckFormDialog
        open={editing}
        deck={d}
        onClose={() => setEditing(false)}
        onSaved={(saved) => {
          setEditing(false);
          deck.setData((current) => ({ ...current, ...saved }));
        }}
      />
      <ShareDeckDialog open={sharing} deck={d} onClose={() => setSharing(false)} />
    </Page>
  );
}
