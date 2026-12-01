import { useEffect, useRef, useState } from 'react';

export function useTitle(title) {
  useEffect(() => {
    document.title = title ? `${title} — MemoCards` : 'MemoCards';
  }, [title]);
}

const isTyping = (target) =>
  target instanceof HTMLElement && (target.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName));

// Enter и пробел на кнопке или ссылке должны нажимать именно её, а не горячую клавишу страницы
// (иначе Enter на кнопке «Не помню» засчитывался бы как «Помню»)
const isActivation = (event) =>
  (event.key === 'Enter' || event.key === ' ') &&
  event.target instanceof HTMLElement &&
  Boolean(event.target.closest('button, a, [role="button"], [role="menuitem"], [role="radio"], [role="tab"]'));

/**
 * Горячие клавиши страницы: { ' ': fn, '1': fn, Escape: fn }.
 * Не срабатывают: в полях ввода, на кнопках (Enter/пробел) и пока открыт диалог.
 * Одно нажатие = одно действие: зажатая клавиша не повторяет его.
 */
export function useHotkeys(map, enabled = true) {
  const ref = useRef(map);
  ref.current = map;

  useEffect(() => {
    if (!enabled) return undefined;
    const onKey = (event) => {
      if (event.ctrlKey || event.metaKey || event.altKey) return;
      if (isTyping(event.target) || isActivation(event)) return;
      if (document.querySelector('[aria-modal="true"]')) return;
      const handler = ref.current[event.key] ?? ref.current[event.code];
      if (!handler) return;
      event.preventDefault(); // и для повторов тоже, иначе зажатый пробел прокручивает страницу
      // зажатая клавиша шлёт keydown много раз подряд (event.repeat = true): реагируем только на первый
      if (!event.repeat) handler(event);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [enabled]);
}

/** Закрытие по клику вне элемента и по Esc. */
export function useDismiss(ref, onDismiss, active = true) {
  useEffect(() => {
    if (!active) return undefined;
    const onPointer = (event) => {
      if (ref.current && !ref.current.contains(event.target)) onDismiss();
    };
    const onKey = (event) => event.key === 'Escape' && onDismiss();
    document.addEventListener('pointerdown', onPointer);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('pointerdown', onPointer);
      document.removeEventListener('keydown', onKey);
    };
  }, [ref, onDismiss, active]);
}

/** Значение, которое обновляется с задержкой: пока человек печатает, поиск не дёргается на каждую букву. */
export function useDebounced(value, delay = 300) {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delay);
    return () => clearTimeout(timer);
  }, [value, delay]);
  return debounced;
}

/** true, если экран подходит под медиа-запрос, например '(max-width: 1023px)'. */
export function useMediaQuery(query) {
  const [matches, setMatches] = useState(() => window.matchMedia(query).matches);
  useEffect(() => {
    const media = window.matchMedia(query);
    const update = () => setMatches(media.matches);
    update();
    media.addEventListener('change', update);
    return () => media.removeEventListener('change', update);
  }, [query]);
  return matches;
}

/** Предупреждение браузера «Покинуть сайт? Изменения могут не сохраниться», пока active = true. */
export function useUnsavedWarning(active) {
  useEffect(() => {
    if (!active) return undefined;
    const onBeforeUnload = (event) => {
      event.preventDefault();
      event.returnValue = '';
    };
    window.addEventListener('beforeunload', onBeforeUnload);
    return () => window.removeEventListener('beforeunload', onBeforeUnload);
  }, [active]);
}
