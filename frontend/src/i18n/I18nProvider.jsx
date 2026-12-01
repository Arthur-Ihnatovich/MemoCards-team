// Язык интерфейса для компонентов: const { t, lang, setLang } = useI18n();
//   t('study.showAnswer')            → «Показать ответ» / «Паказаць адказ» / «Show answer»
//   t('n.cards', { count: 5 })       → «5 карточек» / «5 картак» / «5 cards»
// Смена языка перерисовывает все компоненты, которые используют useI18n.
import { createContext, useCallback, useContext, useMemo, useState } from 'react';
import { request } from '../api/client';
import { applyLanguage, DEFAULT_LANGUAGE, detectLanguage, getLanguage, hasSavedLanguage, translate } from './core';

const I18nContext = createContext(null);

/** Сервер ставит cookie lang на год, а если человек вошёл — запоминает язык и в профиле. */
function saveOnServer(lang) {
  request('/api/language', { method: 'PUT', body: { language: lang }, credentials: 'include' }).catch(() => {
    /* не сохранилось на сервере — выбор всё равно остался в этом браузере */
  });
}

export function I18nProvider({ children }) {
  const [lang, setLangState] = useState(() => {
    const initial = detectLanguage();
    applyLanguage(initial, { remember: false });
    return initial;
  });

  const setLang = useCallback((next) => {
    applyLanguage(next);
    setLangState(next);
    saveOnServer(next);
  }, []);

  /**
   * После входа: у аккаунта есть свой язык (из профиля). Если в этом браузере язык уже выбирали,
   * главнее он — и профиль получает его. Если нет (первый вход с этого устройства) — берём язык профиля.
   */
  const syncWithProfile = useCallback(
    (profileLang) => {
      if (!profileLang || profileLang === getLanguage()) return;
      if (hasSavedLanguage()) saveOnServer(getLanguage());
      else setLang(profileLang);
    },
    [setLang],
  );

  const value = useMemo(
    () => ({ lang, setLang, syncWithProfile, t: (key, params) => translate(lang, key, params) }),
    [lang, setLang, syncWithProfile],
  );
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

// Без провайдера (например, в тестах отдельного компонента) — русский язык
const FALLBACK = {
  lang: DEFAULT_LANGUAGE,
  setLang: () => {},
  syncWithProfile: () => {},
  t: (key, params) => translate(DEFAULT_LANGUAGE, key, params),
};

export const useI18n = () => useContext(I18nContext) ?? FALLBACK;
