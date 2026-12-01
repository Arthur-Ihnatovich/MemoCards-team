import { createContext, useCallback, useContext, useEffect, useId, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { useI18n } from '../i18n/I18nProvider';
import { Button, Field } from './ui';

// Открытые диалоги лежат стопкой: Esc и Tab обрабатывает только верхний
// (например, подтверждение поверх окна выбора карточки).
const openDialogs = [];

const FOCUSABLE =
  'a[href], button:not([disabled]), input:not([disabled]), textarea:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])';

/**
 * Модальное окно. bare — без заголовка и рамок внутри (поиск Ctrl+K).
 * Фокус переходит в окно и не уходит из него по Tab; после закрытия возвращается туда, где был.
 */
export function Dialog({ open, title, onClose, children, footer, wide, bare }) {
  const { t } = useI18n();
  const panelRef = useRef(null);
  const titleId = useId();
  // onClose храним в ref: родители часто передают новую функцию при каждой отрисовке,
  // и без ref эффект ниже перезапускался бы — фокус прыгал бы в первое поле при каждом сообщении чата
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  useEffect(() => {
    if (!open) return undefined;
    const token = {};
    openDialogs.push(token);
    const previous = document.activeElement;
    const isTop = () => openDialogs[openDialogs.length - 1] === token;

    const onKey = (event) => {
      if (!isTop()) return;
      if (event.key === 'Escape') {
        event.preventDefault();
        onCloseRef.current?.();
        return;
      }
      if (event.key !== 'Tab' || !panelRef.current) return;
      // ловушка фокуса: Tab ходит по кругу внутри окна, не уходит на страницу под ним
      const items = [...panelRef.current.querySelectorAll(FOCUSABLE)];
      if (!items.length) return;
      const first = items[0];
      const last = items[items.length - 1];
      const inside = panelRef.current.contains(document.activeElement);
      if (event.shiftKey && (document.activeElement === first || !inside)) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && (document.activeElement === last || !inside)) {
        event.preventDefault();
        first.focus();
      }
    };

    document.addEventListener('keydown', onKey);
    document.body.style.overflow = 'hidden';
    // фокус на первое поле или кнопку внутри окна (крестик «Закрыть» пропускаем)
    const timer = setTimeout(() => {
      panelRef.current?.querySelector('input, textarea, select, button:not(.dialog__close)')?.focus();
    }, 0);

    return () => {
      clearTimeout(timer);
      document.removeEventListener('keydown', onKey);
      openDialogs.splice(openDialogs.indexOf(token), 1);
      if (!openDialogs.length) document.body.style.overflow = '';
      previous?.focus?.();
    };
  }, [open]);

  if (!open) return null;
  return createPortal(
    <div className="dialog-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose?.()}>
      <div
        className={`dialog${wide ? ' dialog--wide' : ''}`}
        role="dialog"
        aria-modal="true"
        aria-labelledby={bare ? undefined : titleId}
        aria-label={bare ? title : undefined}
        ref={panelRef}
      >
        {bare ? (
          children
        ) : (
          <>
            <div className="dialog__head">
              <h2 className="dialog__title" id={titleId}>
                {title}
              </h2>
              {onClose && (
                <Button
                  variant="ghost"
                  size="sm"
                  icon="x"
                  className="dialog__close"
                  onClick={onClose}
                  aria-label={t('common.close')}
                />
              )}
            </div>
            <div className="dialog__body">{children}</div>
            {footer && <div className="dialog__foot">{footer}</div>}
          </>
        )}
      </div>
    </div>,
    document.body,
  );
}

// ---------- подтверждение действий ----------
// const ok = await confirm({ title, text, confirmLabel, danger })            → true / false
// const reason = await confirm({ ..., reasonLabel: 'Причина' })              → текст причины или false («Отмена»)
const ConfirmContext = createContext(null);

export function ConfirmProvider({ children }) {
  const { t } = useI18n();
  const [request, setRequest] = useState(null);
  const [reason, setReason] = useState('');

  const confirm = useCallback(
    (options) =>
      new Promise((resolve) => {
        setReason('');
        setRequest({ ...options, resolve });
      }),
    [],
  );

  const close = (confirmed) => {
    if (!confirmed) request?.resolve(false);
    else request?.resolve(request.reasonLabel ? reason.trim() : true);
    setRequest(null);
  };

  return (
    <ConfirmContext.Provider value={confirm}>
      {children}
      <Dialog
        open={Boolean(request)}
        title={request?.title ?? t('common.confirmTitle')}
        onClose={() => close(false)}
        footer={
          <>
            <Button variant="ghost" onClick={() => close(false)}>
              {t('common.cancel')}
            </Button>
            <Button variant={request?.danger ? 'danger' : 'primary'} type="submit" form="confirm-form">
              {request?.confirmLabel ?? t('common.confirm')}
            </Button>
          </>
        }
      >
        <form
          id="confirm-form"
          className="stack stack--tight"
          onSubmit={(event) => {
            event.preventDefault();
            close(true);
          }}
        >
          {request?.text && <p>{request.text}</p>}
          {request?.reasonLabel && (
            <Field
              label={request.reasonLabel}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              maxLength={300}
              autoComplete="off"
            />
          )}
        </form>
      </Dialog>
    </ConfirmContext.Provider>
  );
}

export const useConfirm = () => useContext(ConfirmContext);
