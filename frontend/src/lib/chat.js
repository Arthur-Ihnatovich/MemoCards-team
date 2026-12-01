// Общая логика чата для групп и личных сообщений (без React).

/** Добавить или заменить сообщение (по client_id или id), сохраняя порядок по времени. */
export function mergeMessage(list, incoming) {
  const index = list.findIndex((m) => (incoming.client_id && m.client_id === incoming.client_id) || m.id === incoming.id);
  if (index !== -1) {
    const next = [...list];
    next[index] = { ...incoming, client_id: list[index].client_id ?? incoming.client_id };
    return next;
  }
  const next = [...list, incoming];
  next.sort((a, b) => new Date(a.created_at) - new Date(b.created_at));
  return next;
}

/** Временный id сообщения на клиенте: пока сервер не ответил, сообщение показано как «отправляется…». */
export const newClientId = () => `tmp-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;

/**
 * Вложение для отправки на сервер. В ленте вложение хранится «снимком» (как его вернёт сервер),
 * а серверу достаточно id: карточки или загруженного файла.
 */
export function attachmentPayload(attachment) {
  if (!attachment) return undefined;
  if (attachment.type === 'file') return { type: 'file', upload_id: attachment.upload_id };
  return { type: 'card', card_id: attachment.card_id };
}

/** Ответ POST /api/uploads → вложение-«снимок» в том же виде, в каком его пришлёт сервер в сообщении. */
export function uploadToAttachment(upload) {
  return {
    type: 'file',
    upload_id: upload.id,
    kind: upload.kind,
    name: upload.name,
    mime: upload.mime,
    size: upload.size,
    url: upload.url,
  };
}

/** Карточка из окна выбора → вложение-«снимок» (название колоды сервер подставит сам). */
export function cardToAttachment(card) {
  return { type: 'card', card_id: card.id, deck_id: card.deck_id, deck_title: '…', front: card.front, back: card.back };
}

/** Короткий текст последнего сообщения для списков (без формул и разметки). */
export function messagePreview(message, t) {
  if (!message) return '';
  if (message.deleted) return t('chat.deleted');
  if (message.kind === 'system') return systemText(message, t);
  if (message.body) return message.body;
  if (message.attachment?.type === 'file') return message.attachment.name;
  if (message.attachment?.type === 'card') return t('chat.cardFrom', { deck: message.attachment.deck_title });
  return '';
}

/** Системное сообщение группы на языке интерфейса: сервер присылает событие, фразу собираем здесь. */
export function systemText(message, t) {
  const event = message.attachment?.type === 'event' ? message.attachment : null;
  if (!event) return message.body; // старые сообщения — только готовым русским текстом
  // count — для форм числа: «1700 очков» в сообщении о победителе соревнования
  return t(`chat.event.${event.event}`, { name: event.name, group: event.group, deck: event.deck, count: event.score });
}
