// Каркас в духе документации Anki. Каждый пункт навигации есть ровно в одном месте:
//   меню слева — разделы (Сегодня, Каталог, Сообщения, Профиль) и ваши колоды и группы под заголовками
//                «Колоды» и «Группы» (заголовок ведёт на страницу раздела);
//   шапка — логотип, поиск (Ctrl+K), соединение, язык, тема и аватар с кнопкой «Выйти».
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, NavLink, Outlet, useLocation, useMatch, useNavigate } from 'react-router-dom';
import * as api from '../api/endpoints';
import { useAppearance } from '../context/AppearanceContext';
import { useAuth } from '../context/AuthContext';
import { useRealtime } from '../context/RealtimeContext';
import { useAsync } from '../hooks/useAsync';
import { useMediaQuery } from '../hooks/misc';
import { LANGUAGES } from '../i18n/core';
import { useI18n } from '../i18n/I18nProvider';
import { Dialog } from './Dialog';
import { ErrorBoundary } from './ErrorBoundary';
import { Icon } from './Icon';
import { Menu } from './Menu';
import { Avatar, Button, cx } from './ui';

const THEMES = {
  light: { next: 'dark', icon: 'sun' },
  dark: { next: 'system', icon: 'moon' },
  system: { next: 'light', icon: 'monitor' },
};

// ширина, ниже которой меню слева прячется и выезжает по кнопке ☰ (как $bp-desktop в стилях)
const NARROW = '(max-width: 1023px)';

export function Brand({ to = '/today' }) {
  const { t } = useI18n();
  return (
    <Link to={to} className="brand" aria-label={t('shell.home')}>
      <Icon name="logo" />
      MemoCards
    </Link>
  );
}

function ThemeButton() {
  const { t } = useI18n();
  const { mode, setMode } = useAppearance();
  const name = THEMES[mode] ? mode : 'system';
  const label = t(`shell.theme.${name}`);
  return (
    <button type="button" className="icon-btn" onClick={() => setMode(THEMES[name].next)} title={label} aria-label={label}>
      <Icon name={THEMES[name].icon} />
    </button>
  );
}

/**
 * Выбор языка интерфейса (задание 7/2): значок глобуса и код языка в шапке на всех страницах,
 * в том числе до входа. Выбор запоминается в cookie lang (её ставит сервер) и в профиле.
 */
function LanguageButton() {
  const { t, lang, setLang } = useI18n();
  return (
    <Menu
      label={t('shell.language')}
      trigger={({ toggle, open }) => (
        <button
          type="button"
          className="icon-btn lang-btn"
          onClick={toggle}
          title={t('shell.language')}
          aria-label={`${t('shell.language')}: ${LANGUAGES.find((l) => l.code === lang)?.label}`}
          aria-haspopup="menu"
          aria-expanded={open}
        >
          <Icon name="globe" />
          <span className="lang-btn__code">{lang.toUpperCase()}</span>
        </button>
      )}
      items={LANGUAGES.map((language) => ({
        label: language.label,
        icon: language.code === lang ? 'check' : 'blank',
        // название языка — на самом этом языке, чтобы человек нашёл свой, даже не понимая текущий
        lang: language.code,
        onClick: () => setLang(language.code),
      }))}
    />
  );
}

function Topbar({ onMenu, menuOpen, menuDot, onSearch, children, brandTo }) {
  const { t } = useI18n();
  return (
    <header className="topbar">
      <a className="skip-link" href="#main">
        {t('shell.skipLink')}
      </a>
      <div className="topbar__row">
        <div className="topbar__left">
          {onMenu && (
            <button
              type="button"
              className="icon-btn below-desktop-only"
              onClick={onMenu}
              aria-label={menuDot ? t('shell.menuUnread') : t('shell.menu')}
              aria-expanded={menuOpen}
              aria-controls="sidebar"
            >
              <Icon name="menu" />
              {/* меню на телефоне спрятано, и счётчики групп не видно: точка подсказывает, что есть новое */}
              {menuDot && <span className="icon-btn__dot" />}
            </button>
          )}
          <Brand to={brandTo} />
        </div>
        {onSearch && (
          <button type="button" className="searchbox" onClick={onSearch} aria-label={t('shell.searchButton')}>
            <Icon name="search" />
            <span>{t('shell.searchPlaceholder')}</span>
            <kbd>Ctrl K</kbd>
          </button>
        )}
        <div className="topbar__right">{children}</div>
      </div>
    </header>
  );
}

/**
 * Меню слева. На широком экране всегда видно; на узком выезжает по ☰,
 * закрывается крестиком, кликом мимо и клавишей Esc. Закрытое узкое меню помечено inert —
 * его ссылки не попадают в обход клавишей Tab.
 */
function Sidebar({ open, onClose, children }) {
  const { t } = useI18n();
  const narrow = useMediaQuery(NARROW);
  const closeRef = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    closeRef.current?.focus();
    const onKey = (event) => event.key === 'Escape' && onClose();
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  return (
    <>
      {open && <div className="sidebar-backdrop" onClick={onClose} />}
      <aside
        id="sidebar"
        className={cx('sidebar', open && 'is-open')}
        aria-label={t('shell.menu')}
        inert={narrow && !open ? '' : undefined}
      >
        <button
          ref={closeRef}
          type="button"
          className="icon-btn sidebar__close below-desktop-only"
          onClick={onClose}
          aria-label={t('shell.closeMenu')}
        >
          <Icon name="x" />
        </button>
        {children}
      </aside>
    </>
  );
}

/** Меню слева закрывается при переходе на другую страницу. */
function useSidebar() {
  const location = useLocation();
  const [open, setOpen] = useState(false);
  const close = useCallback(() => setOpen(false), []);
  useEffect(() => setOpen(false), [location.pathname]);
  return { open, setOpen, close };
}

function SearchDialog({ open, onClose, decks = [], groups = [] }) {
  const { t } = useI18n();
  const navigate = useNavigate();
  const [query, setQuery] = useState('');
  const [index, setIndex] = useState(0);

  useEffect(() => {
    if (open) {
      setQuery('');
      setIndex(0);
    }
  }, [open]);

  const items = useMemo(() => {
    const q = query.trim().toLowerCase();
    const result = [];
    decks
      .filter((d) => !q || d.title.toLowerCase().includes(q))
      .slice(0, 6)
      .forEach((d) => result.push({ group: t('quick.decks'), icon: 'deck', label: d.title, to: `/decks/${d.id}` }));
    groups
      .filter((g) => !q || g.name.toLowerCase().includes(q))
      .slice(0, 4)
      .forEach((g) => result.push({ group: t('quick.groups'), icon: 'users', label: g.name, to: `/groups/${g.id}` }));
    if (q) {
      // полнотекстовый поиск (задание 7/3): по всем колодам, карточкам и сообщениям — на отдельной странице
      result.push({
        group: t('quick.everywhere'),
        icon: 'search',
        label: t('quick.searchFor', { q: query.trim() }),
        to: `/search?q=${encodeURIComponent(query.trim())}`,
      });
    }
    return result;
  }, [query, decks, groups, t]);

  const go = (item) => {
    onClose();
    navigate(item.to);
  };

  const onKeyDown = (event) => {
    if (event.key === 'ArrowDown') {
      event.preventDefault();
      setIndex((i) => Math.min(items.length - 1, i + 1));
    } else if (event.key === 'ArrowUp') {
      event.preventDefault();
      setIndex((i) => Math.max(0, i - 1));
    } else if (event.key === 'Enter' && items[index]) {
      event.preventDefault();
      go(items[index]);
    }
  };

  let lastGroup = null;
  return (
    <Dialog open={open} onClose={onClose} title={t('quick.title')} bare>
      <div className="search">
        <div className="search__input">
          <Icon name="search" />
          <input
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setIndex(0);
            }}
            onKeyDown={onKeyDown}
            placeholder={t('quick.placeholder')}
            role="combobox"
            aria-label={t('quick.title')}
            aria-expanded={items.length > 0}
            aria-controls="search-results"
            aria-activedescendant={items[index] ? `search-item-${index}` : undefined}
          />
          <kbd>Esc</kbd>
        </div>
        <div className="search__results" id="search-results" role="listbox" aria-label={t('quick.results')}>
          {items.length === 0 && <div className="search__empty">{t('quick.start')}</div>}
          {items.map((item, i) => {
            const header = item.group !== lastGroup ? item.group : null;
            lastGroup = item.group;
            return (
              <div key={`${item.to}-${i}`} role="presentation">
                {header && (
                  <div className="search__group" role="presentation">
                    {header}
                  </div>
                )}
                <button
                  type="button"
                  id={`search-item-${i}`}
                  role="option"
                  aria-selected={i === index}
                  tabIndex={-1}
                  className={cx('search__item', i === index && 'active')}
                  onMouseEnter={() => setIndex(i)}
                  onClick={() => go(item)}
                >
                  <Icon name={item.icon} />
                  {item.label}
                </button>
              </div>
            );
          })}
        </div>
      </div>
    </Dialog>
  );
}

/** Содержимое страницы: при ошибке отрисовки — сообщение вместо белого экрана. */
function PageOutlet() {
  const location = useLocation();
  return (
    <ErrorBoundary key={location.pathname}>
      <Outlet />
    </ErrorBoundary>
  );
}

export function AppShell() {
  const { t } = useI18n();
  const { user, isAdmin, logout } = useAuth();
  const { connection, unread, unreadTotal, directUnreadTotal } = useRealtime();
  const location = useLocation();
  const sidebar = useSidebar();
  const [searchOpen, setSearchOpen] = useState(false);
  // меню слева обновляется при каждом переходе — так новые колоды и группы сразу в нём
  const decks = useAsync(() => api.decks.mine(), [location.pathname]);
  const groups = useAsync(() => api.groups.mine(), [location.pathname]);

  useEffect(() => {
    const onKey = (event) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        setSearchOpen(true);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  return (
    <>
      <Topbar
        onMenu={() => sidebar.setOpen(true)}
        menuOpen={sidebar.open}
        menuDot={unreadTotal + directUnreadTotal > 0}
        onSearch={() => setSearchOpen(true)}
      >
        <span
          className={`status-dot status-dot--${connection}`}
          role="img"
          title={t(`shell.connection.${connection}`)}
          aria-label={t(`shell.connection.${connection}`)}
        />
        <LanguageButton />
        <ThemeButton />
        <Menu
          label={t('shell.userMenu')}
          trigger={({ toggle, open }) => (
            <button
              type="button"
              className="avatar-btn"
              onClick={toggle}
              aria-label={t('shell.userMenu')}
              aria-haspopup="menu"
              aria-expanded={open}
            >
              <Avatar name={user?.display_name} src={user?.avatar_url} />
            </button>
          )}
          items={[{ heading: user?.email }, { label: t('shell.logout'), icon: 'logout', danger: true, onClick: logout }]}
        />
      </Topbar>

      <div className="docs">
        <Sidebar open={sidebar.open} onClose={sidebar.close}>
          <nav className="side-nav" aria-label={t('nav.sections')}>
            <NavLink to="/today" className="side-nav__link">
              <Icon name="today" />
              <span>{t('nav.today')}</span>
            </NavLink>
            <NavLink to="/explore" className="side-nav__link">
              <Icon name="explore" />
              <span>{t('nav.explore')}</span>
            </NavLink>
            <NavLink to="/messages" className="side-nav__link">
              <Icon name="chat" />
              <span>{t('nav.messages')}</span>
              {directUnreadTotal > 0 && (
                <span className="badge-count" aria-label={t('nav.unreadCount', { n: directUnreadTotal })}>
                  {directUnreadTotal}
                </span>
              )}
            </NavLink>
            <NavLink to="/profile" className="side-nav__link">
              <Icon name="user" />
              <span>{t('nav.profile')}</span>
            </NavLink>
            {isAdmin && (
              <NavLink to="/admin" className="side-nav__link">
                <Icon name="shield" />
                <span>{t('nav.admin')}</span>
              </NavLink>
            )}
          </nav>

          <nav className="side-nav" aria-label={t('nav.decks')}>
            <div className="side-nav__title">
              {/* end: заголовок подсвечен только на самой странице «Колоды», а не внутри колоды */}
              <NavLink to="/decks" end>
                {t('nav.decks')}
              </NavLink>
              <Link to="/decks?new=1" className="icon-btn icon-btn--sm" title={t('nav.newDeck')} aria-label={t('nav.newDeck')}>
                <Icon name="plus" />
              </Link>
            </div>
            {decks.data?.length === 0 && <span className="side-nav__empty">{t('nav.noDecks')}</span>}
            {decks.data?.map((deck) => {
              const waiting = deck.due_count + deck.new_count;
              return (
                <NavLink key={deck.id} to={`/decks/${deck.id}`} className="side-nav__link">
                  <span>{deck.title}</span>
                  {waiting > 0 && (
                    <span
                      className="side-nav__count"
                      title={t('nav.waitingToday')}
                      aria-label={t('nav.waitingCount', { n: waiting })}
                    >
                      {waiting}
                    </span>
                  )}
                </NavLink>
              );
            })}
          </nav>

          <nav className="side-nav" aria-label={t('nav.groups')}>
            <div className="side-nav__title">
              <NavLink to="/groups" end>
                {t('nav.groups')}
              </NavLink>
              <Link to="/groups?new=1" className="icon-btn icon-btn--sm" title={t('nav.newGroup')} aria-label={t('nav.newGroup')}>
                <Icon name="plus" />
              </Link>
            </div>
            {groups.data?.length === 0 && <span className="side-nav__empty">{t('nav.noGroups')}</span>}
            {groups.data?.map((group) => {
              const count = unread[group.id] ?? group.unread_count;
              return (
                <NavLink key={group.id} to={`/groups/${group.id}`} className="side-nav__link">
                  <span>{group.name}</span>
                  {count > 0 && (
                    <span className="badge-count" aria-label={t('nav.unreadCount', { n: count })}>
                      {count}
                    </span>
                  )}
                </NavLink>
              );
            })}
          </nav>
        </Sidebar>

        <main className="docs__main" id="main" tabIndex={-1}>
          <PageOutlet />
        </main>
      </div>

      <SearchDialog open={searchOpen} onClose={() => setSearchOpen(false)} decks={decks.data} groups={groups.data} />
    </>
  );
}

/** Каркас для гостей: введение, вход, регистрация. Без меню слева: всё нужное — в шапке. */
export function GuestShell() {
  const { t } = useI18n();
  return (
    <>
      <Topbar brandTo="/">
        <LanguageButton />
        <ThemeButton />
        <Button size="sm" variant="ghost" to="/login">
          {t('shell.login')}
        </Button>
        {/* на телефоне не помещается: регистрация есть на самой странице и на странице входа */}
        <Button size="sm" variant="primary" to="/register" className="hide-phone">
          {t('shell.register')}
        </Button>
      </Topbar>
      <div className="docs">
        <main className="docs__main docs__main--center" id="main" tabIndex={-1}>
          <PageOutlet />
        </main>
      </div>
    </>
  );
}

/** Режим учёбы и квиза: только шапка, ничего не отвлекает. «Закончить» ведёт обратно к колоде. */
export function FocusShell() {
  const { t } = useI18n();
  const study = useMatch('/study/:deckId');
  const quiz = useMatch('/quiz/:deckId');
  const deckId = (study ?? quiz)?.params.deckId;
  return (
    <div className="focus">
      <Topbar>
        <ThemeButton />
        <Button size="sm" variant="ghost" icon="x" to={deckId ? `/decks/${deckId}` : '/today'}>
          {t(quiz ? 'quiz.exit' : 'shell.finish')}
        </Button>
      </Topbar>
      <main className="focus__main" id="main" tabIndex={-1}>
        <PageOutlet />
      </main>
    </div>
  );
}

/** Шапка без меню — для страницы 404 и ошибки входа. */
export function BareShell({ children }) {
  return (
    <div className="focus">
      <Topbar brandTo="/">
        <LanguageButton />
        <ThemeButton />
      </Topbar>
      <main className="docs__main" id="main" tabIndex={-1}>
        <div className="page">{children}</div>
      </main>
    </div>
  );
}
