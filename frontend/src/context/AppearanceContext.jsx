// Внешний вид приложения: тема и цвет оформления (Профиль → Оформление).
//   тема  — светлая / тёмная / как в системе  → атрибут <html data-theme="light|dark">
//   цвет  — синий / вишнёвый                 → атрибут <html data-skin="blue|cherry">
// Цвета для каждого сочетания заданы CSS-переменными: синий — в styles/_tokens.scss,
// вишнёвый (палитра из Figma-прототипов напарника) — в styles/_skins.scss и styles/_cherry.scss.
// Выбор хранится в localStorage этого браузера. Те же правила повторены в index.html,
// чтобы нужные цвета включились ещё до загрузки приложения.
import { createContext, useContext, useEffect, useMemo, useState } from 'react';

const AppearanceContext = createContext(null);

const THEME_KEY = 'memocards.theme';
const SKIN_KEY = 'memocards.skin';
const THEMES = ['light', 'dark', 'system'];
export const SKINS = ['blue', 'cherry'];

// раньше оформления назывались «Классика» и «Роза» — сохранённый выбор переводим в новые названия
const OLD_NAMES = { classic: 'blue', rose: 'cherry' };

function readSetting(key, allowed, fallback) {
  try {
    const saved = localStorage.getItem(key);
    const value = OLD_NAMES[saved] ?? saved;
    return allowed.includes(value) ? value : fallback;
  } catch {
    return fallback; // приватный режим браузера — localStorage недоступен
  }
}

function saveSetting(key, value) {
  try {
    localStorage.setItem(key, value);
  } catch {
    /* не сохранилось — не страшно, выбор действует до перезагрузки */
  }
}

export function AppearanceProvider({ children }) {
  const [mode, setMode] = useState(() => readSetting(THEME_KEY, THEMES, 'system'));
  const [skin, setSkin] = useState(() => readSetting(SKIN_KEY, SKINS, 'blue'));

  useEffect(() => {
    const media = window.matchMedia('(prefers-color-scheme: dark)');
    const apply = () => {
      const root = document.documentElement;
      const dark = mode === 'dark' || (mode === 'system' && media.matches);
      root.dataset.theme = dark ? 'dark' : 'light';
      root.dataset.skin = skin;
      // цвет панели браузера на телефоне — как фон страницы в текущем оформлении
      const pageColor = getComputedStyle(root).getPropertyValue('--page').trim();
      document.querySelector('meta[name="theme-color"]')?.setAttribute('content', pageColor);
    };
    apply();
    media.addEventListener('change', apply);
    saveSetting(THEME_KEY, mode);
    saveSetting(SKIN_KEY, skin);
    return () => media.removeEventListener('change', apply);
  }, [mode, skin]);

  const value = useMemo(() => ({ mode, setMode, skin, setSkin }), [mode, skin]);
  return <AppearanceContext.Provider value={value}>{children}</AppearanceContext.Provider>;
}

export const useAppearance = () => useContext(AppearanceContext);
