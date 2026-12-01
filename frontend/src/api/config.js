// Адрес backend. Берётся из VITE_API_URL (файл .env.local), иначе — сервер на этом же компьютере.
export const API_URL = (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');

/** Полный адрес файла с сервера: аватарки и вложения приходят как /api/uploads/<id>. */
export function fileUrl(path) {
  if (!path) return null;
  return /^https?:\/\//.test(path) ? path : `${API_URL}${path}`;
}
