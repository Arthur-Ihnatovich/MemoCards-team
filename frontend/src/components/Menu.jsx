import { useCallback, useEffect, useRef, useState } from 'react';
import { useDismiss } from '../hooks/misc';
import { useI18n } from '../i18n/I18nProvider';
import { Icon } from './Icon';
import { Button, cx } from './ui';

/**
 * Выпадающее меню. items: [{ label, icon, onClick, danger } | 'separator' | { heading } | false].
 * Клавиатура: стрелки ↑ ↓, Home, End — по пунктам; Esc — закрыть и вернуться к кнопке.
 * trigger({ open, toggle }) — своя кнопка вместо «…»; у неё должен быть aria-haspopup="menu".
 */
export function Menu({ items, label: ownLabel, trigger, align = 'right' }) {
  const { t } = useI18n();
  const label = ownLabel ?? t('common.more');
  const [open, setOpen] = useState(false);
  const ref = useRef(null);
  const panelRef = useRef(null);
  const close = useCallback(() => setOpen(false), []);
  useDismiss(ref, close, open);

  const focusTrigger = () => ref.current?.querySelector('[aria-haspopup]')?.focus();

  // меню открылось — фокус на первый пункт, чтобы сразу ходить стрелками
  useEffect(() => {
    if (open) panelRef.current?.querySelector('[role="menuitem"]')?.focus();
  }, [open]);

  const onKeyDown = (event) => {
    const list = [...panelRef.current.querySelectorAll('[role="menuitem"]')];
    const index = list.indexOf(document.activeElement);
    const target = { ArrowDown: index + 1, ArrowUp: index - 1, Home: 0, End: list.length - 1 }[event.key];
    if (target !== undefined) {
      event.preventDefault();
      list[(target + list.length) % list.length]?.focus();
    } else if (event.key === 'Escape') {
      event.preventDefault();
      event.stopPropagation();
      setOpen(false);
      focusTrigger();
    } else if (event.key === 'Tab') {
      setOpen(false);
    }
  };

  return (
    <div className="menu" ref={ref}>
      {trigger ? (
        trigger({ open, toggle: () => setOpen((v) => !v) })
      ) : (
        <Button
          variant="ghost"
          icon="more"
          aria-label={label}
          aria-haspopup="menu"
          aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
        />
      )}
      {open && (
        <div
          className={cx('menu__panel', align === 'left' && 'menu__panel--left')}
          role="menu"
          aria-label={label}
          ref={panelRef}
          onKeyDown={onKeyDown}
        >
          {items.filter(Boolean).map((item, index) => {
            if (item === 'separator') return <div key={index} className="menu__sep" role="separator" />;
            if (item.heading) {
              return (
                <div key={index} className="menu__label">
                  {item.heading}
                </div>
              );
            }
            return (
              <button
                key={index}
                type="button"
                role="menuitem"
                tabIndex={-1}
                className={cx('menu__item', item.danger && 'menu__item--danger')}
                lang={item.lang}
                onClick={() => {
                  setOpen(false);
                  // фокус — обратно на кнопку меню: если пункт откроет диалог, после него фокус вернётся сюда
                  focusTrigger();
                  item.onClick();
                }}
              >
                {item.icon && <Icon name={item.icon} />}
                {item.label}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
