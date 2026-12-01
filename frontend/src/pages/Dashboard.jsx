import * as api from '../api/endpoints';
import { GroupRow } from '../components/GroupRow';
import { Heatmap } from '../components/Heatmap';
import { Button, DeckTable, EmptyState, LoadError, Page, PageError, Section, Skeleton, SkeletonRows } from '../components/ui';
import { useAuth } from '../context/AuthContext';
import { useRealtime } from '../context/RealtimeContext';
import { useAsync } from '../hooks/useAsync';
import { useTitle } from '../hooks/misc';
import { useI18n } from '../i18n/I18nProvider';
import { percent } from '../lib/format';

/** «Привет, Артур! Сегодня к повторению 12 карточек и 5 новых.» */
function greeting(t, user, s) {
  const name = user.display_name;
  if (!s) return t('today.hello', { name });
  if (!s.due_today && !s.new_today) return t('today.allDone', { name });
  const parts = [];
  if (s.due_today) parts.push(t('today.dueCards', { cards: t('n.cards', { count: s.due_today }) }));
  if (s.new_today) parts.push(t('n.new', { count: s.new_today }));
  return t('today.plan', { name, plan: parts.join(t('today.and')) });
}

export default function Dashboard() {
  const { t } = useI18n();
  useTitle(t('today.title'));
  const { user } = useAuth();
  const { unread } = useRealtime();
  const summary = useAsync(() => api.study.summary(), []);
  const activity = useAsync(() => api.study.activity(365), []);
  const groups = useAsync(() => api.groups.mine(), []);

  if (summary.error) return <PageError error={summary.error} onRetry={summary.reload} />;
  const s = summary.data;
  const first = s?.decks.find((item) => item.due_count || item.new_count);

  return (
    <Page
      title={t('today.title')}
      description={greeting(t, user, s)}
      toc={[
        { id: 'decks', label: t('today.decks') },
        { id: 'activity', label: t('today.activity') },
        { id: 'groups', label: t('today.groups') },
      ]}
    >
      <Section
        id="decks"
        title={t('today.decks')}
        actions={
          <Button size="sm" variant="ghost" iconRight="arrow-right" to="/decks">
            {t('today.allDecks')}
          </Button>
        }
      >
        {!s ? (
          <SkeletonRows rows={3} />
        ) : s.decks.length === 0 ? (
          <EmptyState
            icon="deck"
            title={t('today.noDecks.title')}
            action={
              <div className="row">
                <Button variant="primary" icon="plus" to="/decks?new=1">
                  {t('today.newDeck')}
                </Button>
                <Button icon="explore" to="/explore">
                  {t('today.catalog')}
                </Button>
              </div>
            }
          >
            {t('today.noDecks.text')}
          </EmptyState>
        ) : (
          <>
            <DeckTable
              rows={s.decks.map((item) => ({
                id: item.deck.id,
                title: item.deck.title,
                sub: item.deck.owner.id !== user.id ? t('today.author', { name: item.deck.owner.display_name }) : null,
                newCount: item.new_count,
                learnCount: item.learn_count,
                reviewCount: item.due_count - item.learn_count,
              }))}
            />
            <p className="studied-line">
              {t('today.studied', {
                cards: t('n.cards', { count: s.reviewed_today }),
                days: t('n.days', { count: s.streak }),
              })}
            </p>
            <div className="row row--center mt-4">
              {first && (
                <Button variant="primary" icon="play" to={`/study/${first.deck.id}`}>
                  {t('today.studyDeck', { title: first.deck.title })}
                </Button>
              )}
              <Button icon="plus" to="/decks?new=1">
                {t('today.newDeck')}
              </Button>
            </div>
          </>
        )}
      </Section>

      <Section id="activity" title={t('today.activity')}>
        {activity.error ? (
          <LoadError error={activity.error} onRetry={activity.reload} />
        ) : !activity.data ? (
          <Skeleton height={120} />
        ) : (
          <>
            <Heatmap days={activity.data.days} />
            <div className="facts mt-3">
              <span>
                {t('today.streak')} <b>{t('n.days', { count: activity.data.streak })}</b>
              </span>
              <span>
                {t('today.best')} <b>{t('n.days', { count: activity.data.best_streak })}</b>
              </span>
              <span>
                {t('today.activeDays')} <b>{activity.data.active_days}</b>
              </span>
              <span>
                {t('today.total')} <b>{t('n.answers', { count: activity.data.total })}</b>
              </span>
              {s && (
                <span>
                  {t('today.accuracy')} <b>{percent(s.accuracy_30d)}</b>
                </span>
              )}
            </div>
          </>
        )}
      </Section>

      <Section
        id="groups"
        title={t('today.groups')}
        actions={
          <Button size="sm" variant="ghost" iconRight="arrow-right" to="/groups">
            {t('today.allGroups')}
          </Button>
        }
      >
        {groups.error ? (
          <LoadError error={groups.error} onRetry={groups.reload} />
        ) : !groups.data ? (
          <SkeletonRows rows={2} height={56} />
        ) : groups.data.length === 0 ? (
          <EmptyState
            icon="users"
            title={t('today.noGroups.title')}
            action={
              <div className="row">
                <Button variant="primary" icon="plus" to="/groups?new=1">
                  {t('today.createGroup')}
                </Button>
                <Button icon="key" to="/groups?join=1">
                  {t('today.joinByCode')}
                </Button>
              </div>
            }
          >
            {t('today.noGroups.text')}
          </EmptyState>
        ) : (
          <div className="list">
            {groups.data.slice(0, 5).map((g) => (
              <GroupRow key={g.id} group={g} unread={unread[g.id] ?? g.unread_count} />
            ))}
          </div>
        )}
      </Section>
    </Page>
  );
}
