// Базовые элементы интерфейса. Внешний вид — в styles/components/*.scss
//
// Правила кнопок (одни на всё приложение, см. README → «Словарь действий»):
//   primary — одно главное действие экрана («Учить», «Новая колода», «Сохранить»);
//   обычная — второстепенные действия («Импорт», «Квиз», «Скопировать себе»);
//   ghost   — тихие действия в строках таблиц и списков («Изменить», «Назад»);
//   ghost + danger — удаление в строках: кнопка краснеет при наведении.
import { forwardRef, useEffect, useId, useLayoutEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { fileUrl } from '../api/config';
import { useI18n } from '../i18n/I18nProvider';
import { initials } from '../lib/format';
import { Icon } from './Icon';

export const cx = (...classes) => classes.filter(Boolean).join(' ');

/**
 * Кнопка. variant: primary | ghost | danger (красная рамка); без variant — обычная, с рамкой.
 * danger — у ghost-кнопки: краснеет при наведении (удалить, исключить).
 * to — кнопка-ссылка. Ссылку нельзя «выключить», поэтому с disabled рисуется обычная неактивная кнопка.
 */
export const Button = forwardRef(function Button(
  { variant, size, icon, iconRight, loading, danger, to, className, children, type = 'button', disabled, ...rest },
  ref,
) {
  const classes = cx(
    'btn',
    variant && `btn--${variant}`,
    size && `btn--${size}`,
    !children && icon && 'btn--icon',
    danger && 'is-danger',
    loading && 'is-loading',
    className,
  );
  const content = (
    <>
      {icon && <Icon name={icon} />}
      {children}
      {iconRight && <Icon name={iconRight} />}
    </>
  );
  if (to && !disabled) {
    return (
      <Link ref={ref} to={to} className={classes} {...rest}>
        {content}
      </Link>
    );
  }
  // disabled стоит после {...rest}: пока идёт загрузка, кнопку нельзя нажать ещё раз
  return (
    <button ref={ref} type={type} className={classes} {...rest} disabled={disabled || loading} aria-busy={loading || undefined}>
      {content}
    </button>
  );
});

/** Нижний край видимой области: край окна или прокручиваемого блока вокруг (например, тела диалога). */
function visibleBottom(element) {
  let bottom = window.innerHeight;
  for (let node = element.parentElement; node; node = node.parentElement) {
    const { overflowY } = getComputedStyle(node);
    if (overflowY !== 'visible') bottom = Math.min(bottom, node.getBoundingClientRect().bottom);
  }
  return bottom;
}

/**
 * Значок «i» с подсказкой. Текст всплывает при наведении мыши, при фокусе с клавиатуры
 * и по нажатию на телефоне; Esc и нажатие мимо прячут его.
 * id — у текста подсказки: поле ссылается на него через aria-describedby,
 * и экранный диктор читает подсказку вместе с полем.
 */
export function InfoTip({ id, children, label }) {
  const { t } = useI18n();
  const ownId = useId();
  const tipId = id ?? ownId;
  const [open, setOpen] = useState(false);
  const boxRef = useRef(null);
  const bubbleRef = useRef(null);

  // пока подсказка открыта, её закрывают Esc и нажатие в любом другом месте страницы
  useEffect(() => {
    if (!open) return undefined;
    const onKey = (event) => event.key === 'Escape' && setOpen(false);
    const onPointer = (event) => !boxRef.current?.contains(event.target) && setOpen(false);
    document.addEventListener('keydown', onKey);
    document.addEventListener('pointerdown', onPointer);
    return () => {
      document.removeEventListener('keydown', onKey);
      document.removeEventListener('pointerdown', onPointer);
    };
  }, [open]);

  // Подсказка начинается под значком. Если справа ей не хватает места (узкий экран),
  // сдвигаем её влево ровно настолько, чтобы она не вылезала за край окна.
  // Если не хватает места снизу (низ экрана или диалога), показываем её над значком.
  useLayoutEffect(() => {
    const bubble = bubbleRef.current;
    if (!open || !bubble) return;
    bubble.style.setProperty('--shift', '0px');
    bubble.dataset.place = 'below';
    const rect = bubble.getBoundingClientRect();
    const overflow = rect.right - (document.documentElement.clientWidth - 8);
    if (overflow > 0) bubble.style.setProperty('--shift', `${-Math.min(overflow, rect.left - 8)}px`);
    if (rect.bottom > visibleBottom(bubble)) bubble.dataset.place = 'above';
  }, [open]);

  return (
    <span className="infotip" ref={boxRef} onMouseEnter={() => setOpen(true)} onMouseLeave={() => setOpen(false)}>
      <button
        type="button"
        className="infotip__btn"
        aria-label={label ?? t('common.hint')}
        aria-describedby={tipId}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onClick={() => setOpen(true)}
      >
        <Icon name="info" />
      </button>
      <span ref={bubbleRef} id={tipId} role="tooltip" className={cx('infotip__bubble', open && 'is-open')}>
        {children}
      </span>
    </span>
  );
}

/**
 * Подпись поля: текст, значок «i» с подсказкой (hint) и справа — мелкая приписка (aside),
 * например счётчик символов. as="span" — для подписи над переключателем, у которого нет <label>.
 */
export function FieldLabel({ as: Tag = 'label', htmlFor, id, hint, hintId, aside, children }) {
  return (
    <div className="field__label">
      <Tag id={id} htmlFor={Tag === 'label' ? htmlFor : undefined}>
        {children}
      </Tag>
      {hint && <InfoTip id={hintId}>{hint}</InfoTip>}
      {aside && <span className="field__aside">{aside}</span>}
    </div>
  );
}

/** Поле формы: подпись (с подсказкой «i»), ввод, ошибка. as = input | textarea | select */
export const Field = forwardRef(function Field(
  { label, error, hint, as: Tag = 'input', aside, className, children, type, ...rest },
  ref,
) {
  const { t } = useI18n();
  const id = useId();
  const [shown, setShown] = useState(false);
  const isPassword = type === 'password';
  // диктор читает у поля и ошибку, и подсказку
  const describedBy = cx(error && `${id}-error`, hint && `${id}-hint`) || undefined;
  return (
    <div className={cx('field', error && 'has-error', className)}>
      {label && (
        <FieldLabel htmlFor={id} hint={hint} hintId={`${id}-hint`} aside={aside}>
          {label}
        </FieldLabel>
      )}
      <div className="field__control">
        <Tag
          ref={ref}
          id={id}
          className="field__input"
          type={isPassword ? (shown ? 'text' : 'password') : type}
          aria-invalid={Boolean(error)}
          aria-describedby={describedBy}
          {...rest}
        >
          {children}
        </Tag>
        {isPassword && (
          <button type="button" className="field__toggle" onClick={() => setShown((v) => !v)} aria-pressed={shown}>
            {shown ? t('common.hide') : t('common.show')}
          </button>
        )}
      </div>
      {error && (
        <p className="field__error" id={`${id}-error`} role="alert">
          {error}
        </p>
      )}
    </div>
  );
});

/** Плашка-подсказка, как Note / Warning в документации. kind: error | success | warning. onClose — кнопка «скрыть». */
export function Alert({ kind, title, children, icon, onClose }) {
  const { t } = useI18n();
  const iconName = icon ?? (kind === 'error' || kind === 'warning' ? 'warning' : kind === 'success' ? 'check' : 'info');
  return (
    <div className={cx('callout', kind && `callout--${kind}`)} role={kind === 'error' ? 'alert' : 'status'}>
      <Icon name={iconName} />
      <div>
        {title && <div className="callout__title">{title}</div>}
        {children}
      </div>
      {onClose && (
        <button type="button" className="callout__close" onClick={onClose} aria-label={t('common.hide')}>
          <Icon name="x" />
        </button>
      )}
    </div>
  );
}

/** Пустое состояние: значок, заголовок, пояснение и кнопки-действия. */
export function EmptyState({ icon = 'info', title, children, action }) {
  return (
    <div className="empty">
      <div className="empty__icon">
        <Icon name={icon} />
      </div>
      <div className="empty__title">{title}</div>
      {children && <p className="empty__text">{children}</p>}
      {action}
    </div>
  );
}

export function Skeleton({ width = '100%', height = 16 }) {
  return <span className="skeleton" style={{ width, height }} aria-hidden />;
}

export function SkeletonRows({ rows = 4, height = 44 }) {
  const { t } = useI18n();
  return (
    <div className="stack stack--tight" aria-busy="true" aria-label={t('common.loading')}>
      {Array.from({ length: rows }, (_, i) => (
        <Skeleton key={i} height={height} />
      ))}
    </div>
  );
}

export function PageLoader({ label }) {
  const { t } = useI18n();
  return (
    <div className="page-loader" role="status">
      <span className="spinner" />
      {label ?? t('common.loading')}
    </div>
  );
}

/** Не загрузилась часть страницы (статистика, список): сообщение и «Повторить». */
export function LoadError({ error, onRetry }) {
  const { t } = useI18n();
  return (
    <Alert kind="error" title={error?.status === 404 ? t('common.notFound') : t('common.loadFailed')}>
      <p>{error?.message ?? t('common.tryAgain')}</p>
      {onRetry && (
        <Button size="sm" icon="refresh" className="mt-2" onClick={onRetry}>
          {t('common.retry')}
        </Button>
      )}
    </Alert>
  );
}

/** Не загрузилась вся страница: то же сообщение и путь на главную. */
export function PageError({ error, onRetry }) {
  const { t } = useI18n();
  return (
    <div className="page-error">
      <LoadError error={error} onRetry={onRetry} />
      <div className="row">
        <Button variant="ghost" icon="arrow-left" to="/today">
          {t('common.toHome')}
        </Button>
      </div>
    </div>
  );
}

/**
 * Аватарка: картинка (src — адрес с сервера, /api/uploads/…) или инициалы, если картинки нет.
 * online — зелёная точка «в сети».
 */
export function Avatar({ name, src, size, online }) {
  const [broken, setBroken] = useState(false);
  const url = !broken && fileUrl(src);
  return (
    <span className={cx('avatar', size && `avatar--${size}`, url && 'avatar--image')} aria-hidden>
      {url ? <img src={url} alt="" loading="lazy" onError={() => setBroken(true)} /> : initials(name)}
      {online && <i className="avatar__dot" />}
    </span>
  );
}

/**
 * Переключатель вариантов (радиокнопки). Стрелки ← → переключают вариант, как в обычной группе радиокнопок.
 * У варианта может быть иконка (icon) или цветной кружок (swatch: имя цвета из _tokens.scss, например «blue»).
 * labelledBy / describedBy — id подписи и подсказки, если они нарисованы рядом (FieldLabel).
 */
export function Segmented({ options, value, onChange, label, labelledBy, describedBy }) {
  const refs = useRef([]);
  const current = Math.max(
    0,
    options.findIndex((option) => option.value === value),
  );

  const onKeyDown = (event) => {
    const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[event.key];
    if (!step) return;
    event.preventDefault();
    const next = (current + step + options.length) % options.length;
    onChange(options[next].value);
    refs.current[next]?.focus();
  };

  return (
    <div
      className="segmented"
      role="radiogroup"
      aria-label={labelledBy ? undefined : label}
      aria-labelledby={labelledBy}
      aria-describedby={describedBy}
    >
      {options.map((option, index) => (
        <button
          key={option.value}
          ref={(el) => (refs.current[index] = el)}
          type="button"
          role="radio"
          aria-checked={value === option.value}
          tabIndex={index === current ? 0 : -1}
          className={value === option.value ? 'active' : undefined}
          onClick={() => onChange(option.value)}
          onKeyDown={onKeyDown}
        >
          {option.icon && <Icon name={option.icon} />}
          {option.swatch && <span className={`swatch swatch--${option.swatch}`} aria-hidden />}
          {option.label}
        </button>
      ))}
    </div>
  );
}

/** Число в цветах Anki: новые — синие, изучаемые — красные, к повторению — зелёные; ноль — серый. */
export function Count({ n, kind }) {
  return <span className={n ? `c-${kind}` : 'c-zero'}>{n}</span>;
}

/** Блок «На этой странице» справа (на широких экранах). */
function OnThisPage({ items }) {
  const { t } = useI18n();
  const [active, setActive] = useState(items[0]?.id);
  // строка из id разделов: эффект перезапускается, только когда меняется сам список разделов
  const ids = items.map((item) => item.id).join('|');

  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((e) => e.isIntersecting)
          .sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
        if (visible[0]) setActive(visible[0].target.id);
      },
      { rootMargin: '-120px 0px -60% 0px' },
    );
    ids.split('|').forEach((id) => {
      const el = document.getElementById(id);
      if (el) observer.observe(el);
    });
    return () => observer.disconnect();
  }, [ids]);

  return (
    <nav className="toc" aria-label={t('common.onThisPage')}>
      <div className="toc__title">
        <Icon name="list" />
        {t('common.onThisPage')}
      </div>
      {items.map((item) => (
        <a
          key={item.id}
          href={`#${item.id}`}
          className={active === item.id ? 'active' : undefined}
          aria-current={active === item.id ? 'location' : undefined}
        >
          {item.label}
        </a>
      ))}
    </nav>
  );
}

/**
 * Страница-статья: заголовок, описание, кнопки действий и содержимое.
 * crumb — ссылка на родительский раздел ({ label, to }); есть только у вложенных страниц (колода, группа…).
 */
export function Page({ crumb, title, description, actions, toc, wide, children }) {
  return (
    <>
      <article className={cx('page', wide && 'page--wide')}>
        <header className="page-head">
          {crumb && (
            <div className="page-head__crumb">
              <Link to={crumb.to}>{crumb.label}</Link>
            </div>
          )}
          <div className="page-head__row">
            <h1 className="h1">{title}</h1>
            {actions && <div className="page-head__actions">{actions}</div>}
          </div>
          {description && <p className="page-head__desc">{description}</p>}
        </header>
        {children}
      </article>
      {toc && <OnThisPage items={toc} />}
    </>
  );
}

export function Section({ id, title, actions, children }) {
  return (
    <section id={id} className="section" aria-labelledby={id ? `${id}-title` : undefined}>
      <div className="section__head">
        <h2 className="h2" id={id ? `${id}-title` : undefined}>
          {title}
        </h2>
        {actions && <div className="row">{actions}</div>}
      </div>
      {children}
    </section>
  );
}

/** Постраничная навигация: «Назад · Страница 2 из 5 · Дальше». */
export function Pager({ page, pages, onChange }) {
  const { t } = useI18n();
  if (pages <= 1) return null;
  return (
    <nav className="pager" aria-label={t('common.pages')}>
      <Button size="sm" variant="ghost" icon="arrow-left" disabled={page <= 1} onClick={() => onChange(page - 1)}>
        {t('common.back')}
      </Button>
      <span>{t('common.pageOf', { page, pages })}</span>
      <Button size="sm" variant="ghost" iconRight="arrow-right" disabled={page >= pages} onClick={() => onChange(page + 1)}>
        {t('common.next')}
      </Button>
    </nav>
  );
}

/** Список колод как на главном экране Anki: Колода | Новые | Изучаемые | К повторению. */
export function DeckTable({ rows }) {
  const { t } = useI18n();
  // на телефоне в заголовке не помещаются полные слова — показываем сокращение, полное — в подсказке
  const head = (full, short) => (
    <>
      <span className="hide-phone">{t(full)}</span>
      <abbr className="only-phone" title={t(full)}>
        {t(short)}
      </abbr>
    </>
  );
  return (
    <div className="table-wrap">
      <table className="table table--decks">
        <thead>
          <tr>
            <th>{t('decks.table.deck')}</th>
            <th className="n">{head('decks.table.new', 'decks.table.newShort')}</th>
            <th className="n">{head('decks.table.learn', 'decks.table.learnShort')}</th>
            <th className="n">{head('decks.table.review', 'decks.table.reviewShort')}</th>
            <th className="actions hide-phone">
              <span className="visually-hidden">{t('common.actions')}</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.id}>
              <td>
                <Link className="table__title" to={`/decks/${row.id}`}>
                  {row.title}
                </Link>
                {row.sub && <span className="table__sub">{row.sub}</span>}
              </td>
              <td className="n">
                <Count n={row.newCount} kind="new" />
              </td>
              <td className="n">
                <Count n={row.learnCount} kind="learn" />
              </td>
              <td className="n">
                <Count n={row.reviewCount} kind="review" />
              </td>
              <td className="actions hide-phone">
                <Button
                  size="sm"
                  variant="ghost"
                  icon="play"
                  to={`/study/${row.id}`}
                  aria-label={t('decks.studyDeck', { title: row.title })}
                  title={t('decks.study')}
                />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
