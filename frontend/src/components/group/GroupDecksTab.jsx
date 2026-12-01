import { Link, useNavigate } from 'react-router-dom';
import * as api from '../../api/endpoints';
import { useToast } from '../../context/ToastContext';
import { useCopyDeck } from '../../hooks/useCopyDeck';
import { useI18n } from '../../i18n/I18nProvider';
import { useConfirm } from '../Dialog';
import { Menu } from '../Menu';
import { Button, EmptyState } from '../ui';

/** Вкладка «Колоды»: общие колоды группы. Убрать колоду может её автор или владелец группы. */
export function GroupDecksTab({ group, userId, isOwner, onShare, onChanged }) {
  const { t } = useI18n();
  const navigate = useNavigate();
  const toast = useToast();
  const confirm = useConfirm();
  const { copy } = useCopyDeck();

  async function unshare(deck) {
    const ok = await confirm({
      title: t('groupDecks.removeTitle', { title: deck.title }),
      text: t('groupDecks.removeText'),
      confirmLabel: t('groupDecks.remove'),
    });
    if (!ok) return;
    try {
      await api.groups.unshareDeck(group.id, deck.id);
      toast.success(t('groupDecks.removed'));
      onChanged();
    } catch (e) {
      toast.error(e.message);
    }
  }

  return (
    <div className="stack">
      <div className="row">
        <Button variant="primary" icon="deck" onClick={onShare}>
          {t('groups.shareDeck')}
        </Button>
      </div>
      {group.decks.length === 0 ? (
        <EmptyState icon="deck" title={t('groupDecks.empty.title')}>
          {t('groupDecks.empty.text')}
        </EmptyState>
      ) : (
        <div className="list">
          {group.decks.map((deck) => (
            <div className="list__item list__item--link" key={deck.id}>
              <Link className="list__cover" to={`/decks/${deck.id}`} aria-label={deck.title} />
              <div className="list__body">
                <span className="list__title">{deck.title}</span>
                <span className="list__meta">
                  {deck.owner.display_name} · {t('n.cards', { count: deck.card_count })}
                </span>
              </div>
              <Button size="sm" icon="play" to={`/study/${deck.id}`}>
                {t('decks.study')}
              </Button>
              <Menu
                label={t('groupDecks.actions', { title: deck.title })}
                items={[
                  { label: t('deck.quiz'), icon: 'quiz', onClick: () => navigate(`/quiz/${deck.id}`) },
                  deck.owner.id !== userId && { label: t('deck.copy'), icon: 'copy', onClick: () => copy(deck) },
                  (deck.owner.id === userId || isOwner) && 'separator',
                  (deck.owner.id === userId || isOwner) && {
                    label: t('groupDecks.removeFromGroup'),
                    icon: 'x',
                    danger: true,
                    onClick: () => unshare(deck),
                  },
                ]}
              />
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
