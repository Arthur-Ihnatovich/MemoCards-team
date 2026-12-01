// Все обращения к backend в одном месте. Описание API — Swagger: http://127.0.0.1:8000/docs
import { request } from './client';

/** Файл для отправки в теле запроса multipart/form-data (поле «file»). */
function fileForm(file, name) {
  const form = new FormData();
  form.append('file', file, name ?? file.name);
  return form;
}

export const auth = {
  register: (data) => request('/api/auth/register', { method: 'POST', body: data, auth: false }),
  login: (email, password) => request('/api/auth/login', { method: 'POST', body: { email, password }, auth: false }),
  logout: (refreshToken) => request('/api/auth/logout', { method: 'POST', body: { refresh_token: refreshToken }, auth: false }),
  me: () => request('/api/auth/me'),
  // подтверждение почты (задание 6/3): код из письма, повторная отправка, ссылка из письма
  verifyEmail: (code) => request('/api/auth/verify-email', { method: 'POST', body: { code } }),
  resendCode: () => request('/api/auth/verify-email/resend', { method: 'POST' }),
  verifyLink: (token) => request('/api/auth/verify-email/link', { method: 'POST', body: { token }, auth: false }),
};

export const users = {
  update: (data) => request('/api/users/me', { method: 'PATCH', body: data }),
  changePassword: (current_password, new_password) =>
    request('/api/users/me/password', { method: 'POST', body: { current_password, new_password } }),
  requestEmailChange: (newEmail, password) =>
    request('/api/users/me/email', { method: 'POST', body: { new_email: newEmail, password } }),
  confirmEmailChange: (code) => request('/api/users/me/email/confirm', { method: 'POST', body: { code } }),
  uploadAvatar: (blob) => request('/api/users/me/avatar', { method: 'PUT', upload: fileForm(blob, 'avatar.webp') }),
  deleteAvatar: () => request('/api/users/me/avatar', { method: 'DELETE' }),
};

export const uploads = {
  /** Загрузить файл для чата; в ответе id — его передают в сообщении: attachment { type: 'file', upload_id } */
  upload: (file) => request('/api/uploads', { method: 'POST', upload: fileForm(file) }),
};

// личные сообщения (задание 6/4)
export const dialogs = {
  list: () => request('/api/dialogs'),
  contacts: (q) => request('/api/dialogs/contacts', { query: { q } }),
  peer: (peerId) => request(`/api/dialogs/${peerId}`),
  messages: (peerId, before, beforeId) =>
    request(`/api/dialogs/${peerId}/messages`, { query: { before, before_id: beforeId, limit: 50 } }),
  send: (peerId, data) => request(`/api/dialogs/${peerId}/messages`, { method: 'POST', body: data }),
  markRead: (peerId) => request(`/api/dialogs/${peerId}/read`, { method: 'POST' }),
};

// полнотекстовый поиск (задание 7/3): params = { q, kind, author, tag, date_from, date_to, sort, page, size }
export const search = (params) => request('/api/search', { query: params });

export const messages = {
  /** Удалить сообщение — и в группе, и в личной переписке */
  remove: (messageId) => request(`/api/messages/${messageId}`, { method: 'DELETE' }),
};

export const decks = {
  mine: () => request('/api/decks'),
  create: (data) => request('/api/decks', { method: 'POST', body: data }),
  get: (id) => request(`/api/decks/${id}`),
  update: (id, data) => request(`/api/decks/${id}`, { method: 'PATCH', body: data }),
  remove: (id) => request(`/api/decks/${id}`, { method: 'DELETE' }),
  copy: (id) => request(`/api/decks/${id}/copy`, { method: 'POST' }),
  stats: (id) => request(`/api/decks/${id}/stats`),
  catalog: (params) => request('/api/decks/catalog', { query: params }),
  tags: () => request('/api/decks/tags'),
  cards: (id) => request(`/api/decks/${id}/cards`),
  addCard: (id, data) => request(`/api/decks/${id}/cards`, { method: 'POST', body: data }),
  importText: (id, data) => request(`/api/decks/${id}/import`, { method: 'POST', body: data }),
};

export const cards = {
  get: (id) => request(`/api/cards/${id}`),
  update: (id, data) => request(`/api/cards/${id}`, { method: 'PATCH', body: data }),
  remove: (id) => request(`/api/cards/${id}`, { method: 'DELETE' }),
};

export const study = {
  summary: () => request('/api/study/summary'),
  activity: (days = 182) => request('/api/study/activity', { query: { days } }),
  queue: (deckId, limit = 50) => request(`/api/study/decks/${deckId}/queue`, { query: { limit } }),
  review: (cardId, quality, elapsedMs) =>
    request('/api/study/reviews', { method: 'POST', body: { card_id: cardId, quality, elapsed_ms: elapsedMs } }),
  undo: (reviewId) => request('/api/study/reviews/undo', { method: 'POST', query: { review_id: reviewId } }),
};

export const quizzes = {
  create: (deckId, size = 10) => request('/api/quizzes', { method: 'POST', body: { deck_id: deckId, size } }),
  get: (id) => request(`/api/quizzes/${id}`),
  submit: (id, answers) => request(`/api/quizzes/${id}/submit`, { method: 'POST', body: { answers } }),
};

export const groups = {
  mine: () => request('/api/groups'),
  create: (data) => request('/api/groups', { method: 'POST', body: data }),
  get: (id) => request(`/api/groups/${id}`),
  update: (id, data) => request(`/api/groups/${id}`, { method: 'PATCH', body: data }),
  remove: (id) => request(`/api/groups/${id}`, { method: 'DELETE' }),
  preview: (code) => request(`/api/groups/invite/${encodeURIComponent(code)}`),
  join: (code) => request('/api/groups/join', { method: 'POST', body: { code } }),
  leave: (id) => request(`/api/groups/${id}/leave`, { method: 'POST' }),
  removeMember: (id, userId) => request(`/api/groups/${id}/members/${userId}`, { method: 'DELETE' }),
  regenerateCode: (id) => request(`/api/groups/${id}/invite-code`, { method: 'POST' }),
  shareDeck: (id, deckId) => request(`/api/groups/${id}/decks`, { method: 'POST', body: { deck_id: deckId } }),
  unshareDeck: (id, deckId) => request(`/api/groups/${id}/decks/${deckId}`, { method: 'DELETE' }),
  // before + beforeId — первое уже загруженное сообщение: сервер вернёт те, что раньше него
  messages: (id, before, beforeId) =>
    request(`/api/groups/${id}/messages`, { query: { before, before_id: beforeId, limit: 50 } }),
  sendMessage: (id, data) => request(`/api/groups/${id}/messages`, { method: 'POST', body: data }),
  markRead: (id) => request(`/api/groups/${id}/read`, { method: 'POST' }),
  deleteMessage: (messageId) => request(`/api/messages/${messageId}`, { method: 'DELETE' }),
};

// соревнования в группе (ход игры идёт по WebSocket, см. pages/Room.jsx)
export const rooms = {
  list: (groupId) => request(`/api/groups/${groupId}/rooms`),
  create: (groupId, data) => request(`/api/groups/${groupId}/rooms`, { method: 'POST', body: data }),
  leaderboard: (groupId) => request(`/api/groups/${groupId}/leaderboard`),
  get: (id) => request(`/api/rooms/${id}`),
  join: (id) => request(`/api/rooms/${id}/join`, { method: 'POST' }),
  leave: (id) => request(`/api/rooms/${id}/leave`, { method: 'POST' }),
  start: (id) => request(`/api/rooms/${id}/start`, { method: 'POST' }),
};

export const admin = {
  stats: () => request('/api/admin/stats'),
  users: (params) => request('/api/admin/users', { query: params }),
  updateUser: (id, data) => request(`/api/admin/users/${id}`, { method: 'PATCH', body: data }),
  decks: (params) => request('/api/admin/decks', { query: params }),
  moderateDeck: (id, data) => request(`/api/admin/decks/${id}`, { method: 'PATCH', body: data }),
  deleteDeck: (id, reason) => request(`/api/admin/decks/${id}`, { method: 'DELETE', query: { reason } }),
  actions: (params) => request('/api/admin/actions', { query: params }),
};
