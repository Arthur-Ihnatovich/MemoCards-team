import { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import * as api from '../api/endpoints';
import { useConfirm } from '../components/Dialog';
import { Menu } from '../components/Menu';
import { SearchBar } from '../components/SearchBar';
import { Tabs } from '../components/Tabs';
import { Button, EmptyState, LoadError, Page, Pager, Segmented, SkeletonRows } from '../components/ui';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { useAsync } from '../hooks/useAsync';
import { useDebounced, useTitle } from '../hooks/misc';
import { useI18n } from '../i18n/I18nProvider';
import { formatShort, relativeTime } from '../lib/format';

const PAGE_SIZE = 50;

function Overview() {
  const { t } = useI18n();
  const stats = useAsync(() => api.admin.stats(), []);
  if (stats.error) return <LoadError error={stats.error} onRetry={stats.reload} />;
  if (!stats.data) return <SkeletonRows rows={6} height={36} />;
  const s = stats.data;
  const groups = [
    [
      'admin.stat.users',
      [
        ['admin.stat.total', s.users_total],
        ['admin.stat.new7d', s.users_new_7d],
        ['admin.stat.blocked', s.users_blocked],
        ['admin.stat.online', s.online_users],
        ['admin.stat.connections', s.ws_connections],
      ],
    ],
    [
      'admin.stat.content',
      [
        ['admin.stat.decks', s.decks_total],
        ['admin.stat.public', s.decks_public],
        ['admin.stat.hidden', s.decks_hidden],
        ['admin.stat.cards', s.cards_total],
        ['admin.stat.groups', s.groups_total],
      ],
    ],
    [
      'admin.stat.activity',
      [
        ['admin.stat.messages', s.messages_total],
        ['admin.stat.messages24h', s.messages_24h],
        ['admin.stat.reviews24h', s.reviews_24h],
      ],
    ],
  ];
  return (
    <div className="stack">
      <div className="stat-groups">
        {groups.map(([title, rows]) => (
          <div className="table-wrap" key={title}>
            <table className="table stat-table">
              <thead>
                <tr>
                  <th colSpan={2}>{t(title)}</th>
                </tr>
              </thead>
              <tbody>
                {rows.map(([label, value]) => (
                  <tr key={label}>
                    <td>{t(label)}</td>
                    <td>{value}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}
      </div>
      <div>
        <Button size="sm" icon="refresh" onClick={stats.reload}>
          {t('admin.refresh')}
        </Button>
      </div>
    </div>
  );
}

function Users() {
  const { t } = useI18n();
  const { user: me } = useAuth();
  const toast = useToast();
  const confirm = useConfirm();
  const [query, setQuery] = useState('');
  const [status, setStatus] = useState('');
  const [page, setPage] = useState(1);
  const q = useDebounced(query);
  const users = useAsync(() => api.admin.users({ q, status, page, size: PAGE_SIZE }), [q, status, page]);

  async function update(target, data, question, done) {
    const ok = await confirm(question);
    if (!ok) return;
    try {
      const saved = await api.admin.updateUser(target.id, data);
      users.setData((current) => ({ ...current, items: current.items.map((u) => (u.id === saved.id ? saved : u)) }));
      toast.success(done);
    } catch (e) {
      toast.error(e.message);
    }
  }

  const actionsFor = (u) => {
    const name = u.display_name;
    return [
      u.status === 'active'
        ? {
            label: t('admin.block'),
            icon: 'lock',
            danger: true,
            onClick: () =>
              update(
                u,
                { status: 'blocked' },
                {
                  title: t('admin.blockTitle', { name }),
                  text: t('admin.blockText'),
                  confirmLabel: t('admin.block'),
                  danger: true,
                },
                t('admin.blocked', { name }),
              ),
          }
        : {
            label: t('admin.unblock'),
            icon: 'check',
            onClick: () =>
              update(
                u,
                { status: 'active' },
                { title: t('admin.unblockTitle', { name }), confirmLabel: t('admin.unblock') },
                t('admin.unblocked', { name }),
              ),
          },
      u.role === 'user'
        ? {
            label: t('admin.makeAdmin'),
            icon: 'shield',
            onClick: () =>
              update(
                u,
                { role: 'admin' },
                {
                  title: t('admin.makeAdminTitle', { name }),
                  text: t('admin.makeAdminText'),
                  confirmLabel: t('admin.assign'),
                },
                t('admin.nowAdmin', { name }),
              ),
          }
        : {
            label: t('admin.revoke'),
            icon: 'user',
            onClick: () =>
              update(
                u,
                { role: 'user' },
                { title: t('admin.revokeTitle', { name }), confirmLabel: t('admin.revokeConfirm') },
                t('admin.revoked'),
              ),
          },
    ];
  };

  const data = users.data;
  return (
    <>
      <div className="filters">
        <SearchBar
          value={query}
          onChange={(value) => {
            setQuery(value);
            setPage(1);
          }}
          placeholder={t('admin.findUsers')}
          label={t('admin.findUsersLabel')}
        />
        <Segmented
          label={t('admin.status')}
          value={status}
          onChange={(value) => {
            setStatus(value);
            setPage(1);
          }}
          options={[
            { value: '', label: t('admin.all') },
            { value: 'active', label: t('admin.active') },
            { value: 'blocked', label: t('admin.blockedPlural') },
          ]}
        />
      </div>
      {users.error ? (
        <LoadError error={users.error} onRetry={users.reload} />
      ) : !data ? (
        <SkeletonRows rows={5} />
      ) : data.items.length === 0 ? (
        <EmptyState icon="search" title={t('admin.nobody')}>
          {t('admin.nobodyText')}
        </EmptyState>
      ) : (
        <>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>{t('admin.user')}</th>
                  <th className="hide-phone">{t('admin.registered')}</th>
                  <th className="hide-phone">{t('admin.lastLogin')}</th>
                  <th>{t('admin.status')}</th>
                  <th className="actions">
                    <span className="visually-hidden">{t('common.actions')}</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((u) => (
                  <tr key={u.id}>
                    <td>
                      <span className="table__title">{u.display_name}</span>{' '}
                      {u.role === 'admin' && <span className="tag">{t('admin.adminTag')}</span>}
                      <span className="table__sub">{u.email}</span>
                    </td>
                    <td className="hide-phone muted">{formatShort(u.created_at)}</td>
                    <td className="hide-phone muted">{u.last_login_at ? relativeTime(u.last_login_at) : '—'}</td>
                    <td>
                      {u.status === 'blocked' ? (
                        <span className="tag tag--danger">{t('admin.blockedTag')}</span>
                      ) : u.email_verified ? (
                        <span className="tag tag--success">{t('admin.activeTag')}</span>
                      ) : (
                        <span className="tag">{t('admin.unverifiedTag')}</span>
                      )}
                    </td>
                    <td className="actions">
                      {u.id !== me.id && <Menu label={t('admin.userActions', { name: u.display_name })} items={actionsFor(u)} />}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pager page={page} pages={Math.max(1, Math.ceil(data.total / PAGE_SIZE))} onChange={setPage} />
        </>
      )}
    </>
  );
}

const DECK_FILTER_EMPTY = {
  '': 'admin.noPublic',
  false: 'admin.noCatalog',
  true: 'admin.noHidden',
};

function Decks() {
  const { t } = useI18n();
  const toast = useToast();
  const confirm = useConfirm();
  const [query, setQuery] = useState('');
  const [hidden, setHidden] = useState('');
  const [page, setPage] = useState(1);
  const q = useDebounced(query);
  const decks = useAsync(() => api.admin.decks({ q, hidden, page, size: PAGE_SIZE }), [q, hidden, page]);

  async function toggle(deck) {
    // скрыть — с причиной для журнала; вернуть — сразу
    let reason = '';
    if (!deck.is_hidden) {
      reason = await confirm({
        title: t('admin.hideTitle', { title: deck.title }),
        text: t('admin.hideText'),
        reasonLabel: t('admin.reason'),
        confirmLabel: t('admin.hide'),
      });
      if (reason === false) return;
    }
    try {
      const saved = await api.admin.moderateDeck(deck.id, { is_hidden: !deck.is_hidden, reason });
      decks.setData((current) => ({ ...current, items: current.items.map((d) => (d.id === saved.id ? saved : d)) }));
      toast.success(saved.is_hidden ? t('admin.hidden') : t('admin.unhidden'));
    } catch (e) {
      toast.error(e.message);
    }
  }

  async function remove(deck) {
    const reason = await confirm({
      title: t('admin.deleteTitle', { title: deck.title }),
      text: t('admin.deleteText', { name: deck.owner.display_name }),
      reasonLabel: t('admin.reason'),
      confirmLabel: t('common.delete'),
      danger: true,
    });
    if (reason === false) return;
    try {
      await api.admin.deleteDeck(deck.id, reason);
      decks.setData((current) => ({
        ...current,
        items: current.items.filter((d) => d.id !== deck.id),
        total: current.total - 1,
      }));
      toast.success(t('admin.deleted'));
    } catch (e) {
      toast.error(e.message);
    }
  }

  const data = decks.data;
  return (
    <>
      <div className="filters">
        <SearchBar
          value={query}
          onChange={(value) => {
            setQuery(value);
            setPage(1);
          }}
          placeholder={t('admin.findDecks')}
          label={t('admin.findDecksLabel')}
        />
        <Segmented
          label={t('admin.visibility')}
          value={hidden}
          onChange={(value) => {
            setHidden(value);
            setPage(1);
          }}
          options={[
            { value: '', label: t('admin.all') },
            { value: 'false', label: t('admin.inCatalog') },
            { value: 'true', label: t('admin.hiddenPlural') },
          ]}
        />
      </div>
      {decks.error ? (
        <LoadError error={decks.error} onRetry={decks.reload} />
      ) : !data ? (
        <SkeletonRows rows={5} />
      ) : data.items.length === 0 ? (
        <EmptyState icon={q ? 'search' : 'deck'} title={q ? t('admin.nothing') : t(DECK_FILTER_EMPTY[hidden])} />
      ) : (
        <>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>{t('admin.deck')}</th>
                  <th className="n">{t('admin.cards')}</th>
                  <th>{t('admin.status')}</th>
                  <th className="actions">
                    <span className="visually-hidden">{t('common.actions')}</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((deck) => (
                  <tr key={deck.id}>
                    <td>
                      <Link className="table__title" to={`/decks/${deck.id}`}>
                        {deck.title}
                      </Link>
                      <span className="table__sub">
                        {deck.owner.display_name} · {t('admin.changed', { date: formatShort(deck.updated_at) })}
                      </span>
                    </td>
                    <td className="n">{deck.card_count}</td>
                    <td>
                      {deck.is_hidden ? (
                        <span className="tag tag--danger">{t('admin.hiddenTag')}</span>
                      ) : (
                        <span className="tag tag--success">{t('admin.catalogTag')}</span>
                      )}
                    </td>
                    <td className="actions">
                      <Button size="sm" variant="ghost" icon={deck.is_hidden ? 'eye' : 'eye-off'} onClick={() => toggle(deck)}>
                        {deck.is_hidden ? t('admin.restore') : t('admin.hide')}
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        danger
                        icon="trash"
                        onClick={() => remove(deck)}
                        aria-label={t('admin.deleteDeck', { title: deck.title })}
                        title={t('common.delete')}
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pager page={page} pages={Math.max(1, Math.ceil(data.total / PAGE_SIZE))} onChange={setPage} />
        </>
      )}
    </>
  );
}

function Journal() {
  const { t } = useI18n();
  const [page, setPage] = useState(1);
  const actions = useAsync(() => api.admin.actions({ page, size: PAGE_SIZE }), [page]);
  if (actions.error) return <LoadError error={actions.error} onRetry={actions.reload} />;
  if (!actions.data) return <SkeletonRows rows={5} height={36} />;
  if (!actions.data.items.length) {
    return (
      <EmptyState icon="list" title={t('admin.journalEmpty')}>
        {t('admin.journalEmptyText')}
      </EmptyState>
    );
  }
  return (
    <>
      <div className="table-wrap">
        <table className="table">
          <thead>
            <tr>
              <th>{t('admin.when')}</th>
              <th>{t('admin.what')}</th>
            </tr>
          </thead>
          <tbody>
            {actions.data.items.map((a) => (
              <tr key={a.id}>
                <td className="muted nowrap">{relativeTime(a.created_at)}</td>
                <td>
                  <b>{a.admin?.display_name ?? t('admin.someAdmin')}</b> {t(`admin.action.${a.action}`)}: «{a.target_label}»
                  {a.reason && <span className="muted">{t('admin.reasonIs', { reason: a.reason })}</span>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Pager page={page} pages={Math.max(1, Math.ceil(actions.data.total / PAGE_SIZE))} onChange={setPage} />
    </>
  );
}

const TABS = [
  { id: 'overview', label: 'admin.tab.overview', Content: Overview },
  { id: 'users', label: 'admin.tab.users', Content: Users },
  { id: 'decks', label: 'admin.tab.decks', Content: Decks },
  { id: 'journal', label: 'admin.tab.journal', Content: Journal },
];

export default function Admin() {
  const { t } = useI18n();
  useTitle(t('admin.title'));
  // открытая вкладка — в адресе (?tab=users), чтобы после обновления страницы остаться на ней
  const [params, setParams] = useSearchParams();
  const current = TABS.find((tab) => tab.id === params.get('tab')) ?? TABS[0];
  const { Content } = current;
  return (
    <Page wide title={t('admin.title')}>
      <Tabs
        label={t('admin.sections')}
        tabs={TABS.map((tab) => ({ id: tab.id, label: t(tab.label) }))}
        value={current.id}
        onChange={(id) => setParams(id === 'overview' ? {} : { tab: id }, { replace: true })}
      >
        <Content />
      </Tabs>
    </Page>
  );
}
