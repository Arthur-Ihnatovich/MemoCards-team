import { useId, useRef } from 'react';
import { cx } from './ui';

/**
 * Вкладки внутри страницы (группа: Чат / Колоды / Участники; админка).
 * tabs: [{ id, label }], value — id открытой вкладки, children — её содержимое.
 * Клавиатура как у обычных вкладок: ← → переключают, Home / End — первая и последняя.
 */
export function Tabs({ tabs, value, onChange, label, children }) {
  const baseId = useId();
  const refs = useRef([]);
  const current = Math.max(
    0,
    tabs.findIndex((tab) => tab.id === value),
  );

  const onKeyDown = (event) => {
    const last = tabs.length - 1;
    const target = { ArrowRight: current + 1, ArrowLeft: current - 1, Home: 0, End: last }[event.key];
    if (target === undefined) return;
    event.preventDefault();
    const next = (target + tabs.length) % tabs.length;
    onChange(tabs[next].id);
    refs.current[next]?.focus();
  };

  return (
    <>
      <div className="tabs" role="tablist" aria-label={label}>
        {tabs.map((tab, index) => (
          <button
            key={tab.id}
            ref={(el) => (refs.current[index] = el)}
            id={`${baseId}-tab-${tab.id}`}
            type="button"
            role="tab"
            aria-selected={index === current}
            aria-controls={`${baseId}-panel`}
            tabIndex={index === current ? 0 : -1}
            className={cx('tabs__tab', index === current && 'active')}
            onClick={() => onChange(tab.id)}
            onKeyDown={onKeyDown}
          >
            {tab.label}
          </button>
        ))}
      </div>
      <div role="tabpanel" id={`${baseId}-panel`} aria-labelledby={`${baseId}-tab-${tabs[current].id}`}>
        {children}
      </div>
    </>
  );
}
