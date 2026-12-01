import { createContext, useCallback, useContext, useMemo, useState } from 'react';
import { Icon } from '../components/Icon';
import { useI18n } from '../i18n/I18nProvider';

const ToastContext = createContext(null);
let seq = 0;

/** Всплывающие уведомления в правом нижнем углу: toast.success('…'), toast.error('…'), toast.info('…'). */
export function ToastProvider({ children }) {
  const { t } = useI18n();
  const [items, setItems] = useState([]);

  const remove = useCallback((id) => setItems((list) => list.filter((t) => t.id !== id)), []);

  const push = useCallback(
    (kind, text) => {
      const id = ++seq;
      setItems((list) => [...list.slice(-3), { id, kind, text }]);
      // ошибку держим дольше — её важнее успеть прочитать
      setTimeout(() => remove(id), kind === 'error' ? 6000 : 3500);
    },
    [remove],
  );

  const toast = useMemo(
    () => ({
      success: (text) => push('success', text),
      error: (text) => push('error', text),
      info: (text) => push('info', text),
    }),
    [push],
  );

  return (
    <ToastContext.Provider value={toast}>
      {children}
      <div className="toasts" aria-live="polite">
        {items.map((item) => (
          // ошибки зачитываются экранным диктором сразу, остальное — когда он освободится
          <div key={item.id} className={`toast toast--${item.kind}`} role={item.kind === 'error' ? 'alert' : 'status'}>
            <span className="toast__mark" />
            <span>{item.text}</span>
            <button type="button" className="toast__close" onClick={() => remove(item.id)} aria-label={t('common.closeNotice')}>
              <Icon name="x" />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export const useToast = () => useContext(ToastContext);
