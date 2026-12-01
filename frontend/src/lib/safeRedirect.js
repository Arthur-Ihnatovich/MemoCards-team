/**
 * Куда вернуть человека после входа: адрес из ?next=… — но только путь внутри этого сайта.
 *
 * Без проверки ссылка вида /login?next=//evil.example или /login?next=/\evil.example после входа
 * увела бы на чужой сайт (открытый редирект; в react-router 6 есть такая уязвимость с обратным слэшем).
 */
export function safeNext(value, fallback = '/today') {
  if (typeof value !== 'string' || !value.startsWith('/')) return fallback;
  if (value.startsWith('//') || value.includes('\\')) return fallback;
  return value;
}
