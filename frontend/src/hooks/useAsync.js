import { useCallback, useEffect, useRef, useState } from 'react';

/**
 * Загрузка данных: { data, error, loading, reload, setData }.
 *   const deck = useAsync(() => api.decks.get(deckId), [deckId]);
 * Когда deps меняются, данные загружаются заново (как у useEffect).
 * Если ответ на старый запрос пришёл позже нового, он игнорируется.
 */
export function useAsync(fn, deps = []) {
  const [state, setState] = useState({ data: undefined, error: null, loading: true });
  const seq = useRef(0);

  const run = useCallback(
    () => {
      const id = ++seq.current;
      setState((s) => ({ ...s, loading: true, error: null }));
      return Promise.resolve()
        .then(fn)
        .then(
          (data) => {
            if (id === seq.current) setState({ data, error: null, loading: false });
            return data;
          },
          (error) => {
            if (id === seq.current) setState((s) => ({ ...s, error, loading: false }));
          },
        );
    },
    // список deps передаёт вызывающий, поэтому линтер не может проверить его сам —
    // проверка отключена только для этой строки
    deps, // eslint-disable-line react-hooks/exhaustive-deps
  );

  useEffect(() => {
    run();
  }, [run]);

  const setData = useCallback(
    (updater) => setState((s) => ({ ...s, data: typeof updater === 'function' ? updater(s.data) : updater })),
    [],
  );

  return { ...state, reload: run, setData };
}
