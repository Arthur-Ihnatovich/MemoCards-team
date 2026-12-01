import { Link } from 'react-router-dom';
import { useI18n } from '../i18n/I18nProvider';
import { systemText } from '../lib/chat';
import { relativeTime } from '../lib/format';
import { plainPreview } from '../lib/markdown';

/** Последнее сообщение одной строкой: «Анна: производная синуса…». */
export function lastMessageText(message, t) {
  if (message.kind === 'system') return plainPreview(systemText(message, t), 80);
  const author = message.sender ? `${message.sender.display_name}: ` : '';
  const text = message.body ? plainPreview(message.body, 80) : (message.attachment?.name ?? t('groups.sharedCard'));
  return author + text;
}

/** Строка группы в списках («Сегодня», «Группы»): название, о группе, последнее сообщение, непрочитанные. */
export function GroupRow({ group, unread = 0 }) {
  const { t } = useI18n();
  const last = group.last_message;
  const about = [
    group.subject,
    t('n.members', { count: group.member_count }),
    group.online_count ? t('groups.online', { n: group.online_count }) : null,
  ]
    .filter(Boolean)
    .join(' · ');
  return (
    <div className="list__item list__item--link">
      <Link className="list__cover" to={`/groups/${group.id}`} aria-label={group.name} />
      <div className="list__body">
        <span className="list__title">
          {group.name} {group.my_role === 'owner' && <span className="tag">{t('groups.owner')}</span>}
        </span>
        <span className="list__meta">{about}</span>
        {last && (
          <span className="list__meta">
            {lastMessageText(last, t)} · {relativeTime(last.created_at)}
          </span>
        )}
      </div>
      {unread > 0 && (
        <span className="badge-count" aria-label={t('groups.unreadMessages', { n: unread })}>
          {unread}
        </span>
      )}
    </div>
  );
}
