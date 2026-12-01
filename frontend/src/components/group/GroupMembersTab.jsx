import * as api from '../../api/endpoints';
import { useToast } from '../../context/ToastContext';
import { useI18n } from '../../i18n/I18nProvider';
import { useConfirm } from '../Dialog';
import { Avatar, Button } from '../ui';

/** Код приглашения как его удобно диктовать: K7QX-MA2P. */
const formatCode = (code) => code.replace(/(.{4})(.{4})/, '$1-$2');

function InviteBox({ group, canRegenerate, onRegenerate }) {
  const { t } = useI18n();
  const toast = useToast();
  const link = `${window.location.origin}/join/${group.invite_code}`;
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(link);
      toast.success(t('members.copied'));
    } catch {
      toast.info(link); // буфер обмена недоступен (например, сайт открыт по http) — показываем ссылку
    }
  };
  return (
    <div className="invite-box">
      <h2 className="h3">{t('members.invite')}</h2>
      <p className="muted small">{t('members.inviteText')}</p>
      <div className="invite-box__code" aria-label={t('members.code', { code: group.invite_code.split('').join(' ') })}>
        {formatCode(group.invite_code)}
      </div>
      <div className="row">
        <Button size="sm" variant="primary" icon="link" onClick={copy}>
          {t('members.copyLink')}
        </Button>
        {canRegenerate && (
          <Button size="sm" variant="ghost" icon="refresh" onClick={onRegenerate}>
            {t('groups.newCode')}
          </Button>
        )}
      </div>
    </div>
  );
}

/** Вкладка «Участники»: кто в группе и онлайн, исключение, приглашение. */
export function GroupMembersTab({ group, online, userId, canModerate, onRegenerate, onChanged }) {
  const { t } = useI18n();
  const toast = useToast();
  const confirm = useConfirm();

  async function removeMember(member) {
    const ok = await confirm({
      title: t('members.removeTitle', { name: member.user.display_name }),
      text: t('members.removeText'),
      confirmLabel: t('members.remove'),
      danger: true,
    });
    if (!ok) return;
    try {
      await api.groups.removeMember(group.id, member.user.id);
      toast.success(t('members.removed', { name: member.user.display_name }));
      onChanged();
    } catch (e) {
      toast.error(e.message);
    }
  }

  return (
    <div>
      <div className="list members">
        {group.members.map((member) => {
          const isOnline = online.has(member.user.id);
          return (
            <div key={member.user.id} className="list__item">
              <Avatar name={member.user.display_name} src={member.user.avatar_url} size="sm" online={isOnline} />
              <div className="list__body">
                <span className="list__title">
                  {member.user.display_name}
                  {member.user.id === userId && <span className="muted">{t('members.youSuffix')}</span>}
                </span>
                <span className="list__meta">{isOnline ? t('members.online') : t('members.offline')}</span>
              </div>
              {member.role === 'owner' && <span className="tag">{t('groups.owner')}</span>}
              {member.user.id !== userId && (
                <Button
                  size="sm"
                  variant="ghost"
                  icon="chat"
                  to={`/messages/${member.user.id}`}
                  aria-label={t('dm.writeTo', { name: member.user.display_name })}
                  title={t('dm.write')}
                />
              )}
              {canModerate && member.role !== 'owner' && member.user.id !== userId && (
                <Button size="sm" variant="ghost" danger icon="x" onClick={() => removeMember(member)}>
                  {t('members.remove')}
                </Button>
              )}
            </div>
          );
        })}
      </div>
      <InviteBox group={group} canRegenerate={canModerate} onRegenerate={onRegenerate} />
    </div>
  );
}
