import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import * as api from '../api/endpoints';
import { useToast } from '../context/ToastContext';
import { useI18n } from '../i18n/I18nProvider';

/**
 * «Скопировать себе» чужую колоду — одно действие для каталога, страницы колоды и группы.
 * copying — id колоды, которая копируется сейчас (чтобы показать загрузку на нужной кнопке).
 */
export function useCopyDeck() {
  const { t } = useI18n();
  const navigate = useNavigate();
  const toast = useToast();
  const [copying, setCopying] = useState(null);

  async function copy(deck) {
    setCopying(deck.id);
    try {
      const created = await api.decks.copy(deck.id);
      toast.success(t('deck.copied'));
      navigate(`/decks/${created.id}`);
    } catch (error) {
      toast.error(error.message);
    } finally {
      setCopying(null);
    }
  }

  return { copy, copying };
}
