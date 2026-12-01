// Страница учебной группы: вкладки «Чат», «Колоды», «Соревнования», «Участники».
// Живая логика чата — в components/group/useGroupChat.js, вкладки — в components/group/*.
import { useCallback, useMemo, useState } from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import * as api from '../api/endpoints';
import { useConfirm } from '../components/Dialog';
import { GroupChatTab } from '../components/group/GroupChatTab';
import { GroupDecksTab } from '../components/group/GroupDecksTab';
import { GroupMembersTab } from '../components/group/GroupMembersTab';
import { GroupRoomsTab } from '../components/group/GroupRoomsTab';
import { useGroupChat } from '../components/group/useGroupChat';
import { GroupFormDialog } from '../components/GroupFormDialog';
import { Menu } from '../components/Menu';
import { ShareDeckDialog } from '../components/ShareDeckDialog';
import { Tabs } from '../components/Tabs';
import { Page, PageError, PageLoader } from '../components/ui';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { useAsync } from '../hooks/useAsync';
import { useTitle } from '../hooks/misc';
import { useI18n } from '../i18n/I18nProvider';

const TAB_IDS = ['chat', 'decks', 'rooms', 'members'];

export default function Group() {
  const { t } = useI18n();
  const { groupId } = useParams();
  const navigate = useNavigate();
  const toast = useToast();
  const confirm = useConfirm();
  const { user, isAdmin } = useAuth();
  const detail = useAsync(() => api.groups.get(groupId), [groupId]);
  const myDecks = useAsync(() => api.decks.mine(), []);
  const [editing, setEditing] = useState(false);
  const [sharing, setSharing] = useState(false);
  // открытая вкладка — в адресе (?tab=decks), чтобы ссылка вела сразу на неё
  const [params, setParams] = useSearchParams();
  const tab = TAB_IDS.includes(params.get('tab')) ? params.get('tab') : 'chat';
  const setTab = (id) => setParams(id === 'chat' ? {} : { tab: id }, { replace: true });
  useTitle(detail.data?.name ?? t('groups.group'));

  const reloadGroup = detail.reload;
  const leaveGroupPage = useCallback(
    (text) => {
      toast.info(text);
      navigate('/groups');
    },
    [toast, navigate],
  );
  const chat = useGroupChat(groupId, detail.data?.members, { onGroupChanged: reloadGroup, onGroupGone: leaveGroupPage });

  // колоды, из которых можно отправить карточку в чат: колоды группы и свои
  const pickableDecks = useMemo(() => {
    const result = [];
    const seen = new Set();
    for (const deck of detail.data?.decks ?? []) {
      seen.add(deck.id);
      result.push({ id: deck.id, title: deck.title, source: t('groups.deckOfGroup') });
    }
    for (const deck of myDecks.data ?? []) {
      if (!seen.has(deck.id)) result.push({ id: deck.id, title: deck.title, source: t('groups.myDeck') });
    }
    return result;
  }, [detail.data, myDecks.data, t]);

  if (detail.error) return <PageError error={detail.error} onRetry={detail.reload} />;
  if (!detail.data) return <PageLoader />;
  const group = detail.data;
  const isOwner = group.my_role === 'owner';
  const canModerate = isOwner || isAdmin;
  const onlineCount = group.members.filter((m) => chat.online.has(m.user.id)).length;

  async function regenerate() {
    const ok = await confirm({
      title: t('groups.newCodeTitle'),
      text: t('groups.newCodeText'),
      confirmLabel: t('groups.newCode'),
    });
    if (!ok) return;
    try {
      const { invite_code } = await api.groups.regenerateCode(group.id);
      detail.setData((g) => ({ ...g, invite_code }));
      toast.success(t('groups.newCodeReady'));
    } catch (e) {
      toast.error(e.message);
    }
  }

  async function leave() {
    const ok = await confirm({
      title: t('groups.leaveTitle', { name: group.name }),
      text: t('groups.leaveText'),
      confirmLabel: t('groups.leave'),
      danger: true,
    });
    if (!ok) return;
    try {
      await api.groups.leave(group.id);
      toast.success(t('groups.left'));
      navigate('/groups');
    } catch (e) {
      toast.error(e.message);
    }
  }

  async function removeGroup() {
    const ok = await confirm({
      title: t('groups.deleteTitle', { name: group.name }),
      text: t('groups.deleteText'),
      confirmLabel: t('groups.delete'),
      danger: true,
    });
    if (!ok) return;
    try {
      await api.groups.remove(group.id);
      toast.success(t('groups.deleted'));
      navigate('/groups');
    } catch (e) {
      toast.error(e.message);
    }
  }

  return (
    <Page
      wide
      crumb={{ label: t('groups.title'), to: '/groups' }}
      title={group.name}
      description={group.description || null}
      actions={
        <Menu
          label={t('groups.actions')}
          items={[
            isOwner && { label: t('groups.settings'), icon: 'edit', onClick: () => setEditing(true) },
            group.my_role && { label: t('groups.shareDeck'), icon: 'deck', onClick: () => setSharing(true) },
            canModerate && { label: t('groups.newInvite'), icon: 'refresh', onClick: regenerate },
            'separator',
            !isOwner && group.my_role && { label: t('groups.leaveGroup'), icon: 'logout', danger: true, onClick: leave },
            canModerate && { label: t('groups.delete'), icon: 'trash', danger: true, onClick: removeGroup },
          ]}
        />
      }
    >
      <p className="meta-line">
        {group.subject && <span>{group.subject}</span>}
        <span>{t('n.members', { count: group.members.length })}</span>
        <span>
          <i className="status-dot status-dot--online" aria-hidden /> {t('groups.online', { n: onlineCount })}
        </span>
      </p>

      <Tabs
        label={t('groups.sections')}
        value={tab}
        onChange={setTab}
        tabs={[
          { id: 'chat', label: t('groups.tab.chat') },
          { id: 'decks', label: t('groups.tab.decks', { n: group.decks.length }) },
          { id: 'rooms', label: t('groups.tab.rooms') },
          { id: 'members', label: t('groups.tab.members', { n: group.members.length }) },
        ]}
      >
        {tab === 'chat' && (
          <GroupChatTab group={group} chat={chat} userId={user.id} canModerate={canModerate} decks={pickableDecks} />
        )}
        {tab === 'decks' && (
          <GroupDecksTab
            group={group}
            userId={user.id}
            isOwner={isOwner}
            onShare={() => setSharing(true)}
            onChanged={detail.reload}
          />
        )}
        {tab === 'rooms' && <GroupRoomsTab group={group} userId={user.id} decks={pickableDecks} />}
        {tab === 'members' && (
          <GroupMembersTab
            group={group}
            online={chat.online}
            userId={user.id}
            canModerate={canModerate}
            onRegenerate={regenerate}
            onChanged={detail.reload}
          />
        )}
      </Tabs>

      <GroupFormDialog
        open={editing}
        group={group}
        onClose={() => setEditing(false)}
        onSaved={() => {
          setEditing(false);
          detail.reload();
        }}
      />
      <ShareDeckDialog open={sharing} group={group} onClose={() => setSharing(false)} onShared={detail.reload} />
    </Page>
  );
}
