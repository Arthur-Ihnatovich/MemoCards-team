import { useState } from 'react';
import * as api from '../api/endpoints';
import { useToast } from '../context/ToastContext';
import { useAsync } from '../hooks/useAsync';
import { useI18n } from '../i18n/I18nProvider';
import { Dialog } from './Dialog';
import { Button, EmptyState, LoadError, SkeletonRows } from './ui';

/**
 * «Поделиться колодой с группой» — одно окно для двух мест:
 *   со страницы колоды (передан deck)  — выбираем группу;
 *   со страницы группы (передан group) — выбираем свою колоду.
 */
export function ShareDeckDialog({ open, onClose, deck, group, onShared }) {
  const { t } = useI18n();
  const toast = useToast();
  const pickGroup = Boolean(deck);
  const items = useAsync(() => {
    if (!open) return Promise.resolve(null);
    return pickGroup ? api.groups.mine() : api.decks.mine();
  }, [open, pickGroup]);
  const [busy, setBusy] = useState(null);
  const alreadyShared = new Set(pickGroup ? [] : group.decks.map((d) => d.id));

  async function share(item) {
    const target = pickGroup ? { group: item, deck } : { group, deck: item };
    setBusy(item.id);
    try {
      await api.groups.shareDeck(target.group.id, target.deck.id);
      toast.success(t('share.done', { deck: target.deck.title, group: target.group.name }));
      onShared?.();
      onClose();
    } catch (error) {
      toast.error(error.message);
    } finally {
      setBusy(null);
    }
  }

  let content;
  if (items.error) {
    content = <LoadError error={items.error} onRetry={items.reload} />;
  } else if (!items.data) {
    content = <SkeletonRows rows={2} height={56} />;
  } else if (items.data.length === 0) {
    content = pickGroup ? (
      <EmptyState
        icon="users"
        title={t('share.noGroups.title')}
        action={
          <Button variant="primary" icon="plus" to="/groups?new=1">
            {t('share.createGroup')}
          </Button>
        }
      >
        {t('share.noGroups.text')}
      </EmptyState>
    ) : (
      <EmptyState
        icon="deck"
        title={t('share.noDecks.title')}
        action={
          <Button variant="primary" icon="plus" to="/decks?new=1">
            {t('decks.new')}
          </Button>
        }
      >
        {t('share.noDecks.text')}
      </EmptyState>
    );
  } else {
    content = (
      <div className="list">
        {items.data.map((item) => (
          <div className="list__item" key={item.id}>
            <div className="list__body">
              <span className="list__title">{pickGroup ? item.name : item.title}</span>
              <span className="list__meta">
                {pickGroup
                  ? [item.subject, t('n.members', { count: item.member_count })].filter(Boolean).join(' · ')
                  : t('n.cards', { count: item.card_count })}
              </span>
            </div>
            {alreadyShared.has(item.id) ? (
              <span className="tag">{t('share.already')}</span>
            ) : (
              <Button size="sm" icon="users" loading={busy === item.id} onClick={() => share(item)}>
                {t('share.button')}
              </Button>
            )}
          </div>
        ))}
      </div>
    );
  }

  return (
    <Dialog open={open} title={pickGroup ? t('share.toGroup') : t('share.deck')} onClose={onClose}>
      <div className="stack">
        <p className="muted small">{t('share.hint')}</p>
        {content}
      </div>
    </Dialog>
  );
}
