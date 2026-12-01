import { useEffect, useRef } from 'react';
import * as api from '../api/endpoints';
import { useToast } from '../context/ToastContext';
import { useForm } from '../hooks/useForm';
import { useI18n } from '../i18n/I18nProvider';
import { Dialog } from './Dialog';
import { Alert, Button, Field, FieldLabel, Segmented } from './ui';

const EMPTY = { title: '', description: '', visibility: 'private', tags: '' };

/** Создание (deck = null) или редактирование колоды. */
export function DeckFormDialog({ open, deck, onClose, onSaved }) {
  const { t } = useI18n();
  const toast = useToast();
  const form = useForm(EMPTY);
  const { reset } = form;
  // колоду читаем через ref, чтобы форма заполнялась только в момент открытия окна
  const deckRef = useRef(deck);
  deckRef.current = deck;

  useEffect(() => {
    if (!open) return;
    const d = deckRef.current;
    reset(d ? { title: d.title, description: d.description, visibility: d.visibility, tags: d.tags.join(', ') } : EMPTY);
  }, [open, reset]);

  async function submit(event) {
    event.preventDefault();
    const v = form.values;
    if (!form.validate({ title: !v.title.trim() && t('deckForm.nameRequired') })) return;
    const payload = {
      title: v.title.trim(),
      description: v.description.trim(),
      visibility: v.visibility,
      tags: v.tags
        .split(',')
        .map((tag) => tag.trim())
        .filter(Boolean),
    };
    const saved = await form.submit(() => (deck ? api.decks.update(deck.id, payload) : api.decks.create(payload)));
    if (saved) {
      toast.success(deck ? t('deckForm.saved') : t('deckForm.created'));
      onSaved(saved);
    }
  }

  return (
    <Dialog
      open={open}
      title={deck ? t('deckForm.titleEdit') : t('deckForm.titleNew')}
      onClose={onClose}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            {t('common.cancel')}
          </Button>
          <Button variant="primary" type="submit" form="deck-form" loading={form.busy}>
            {deck ? t('common.save') : t('deckForm.create')}
          </Button>
        </>
      }
    >
      <form id="deck-form" className="form" onSubmit={submit} noValidate>
        {form.general && <Alert kind="error">{form.general}</Alert>}
        <Field
          label={t('deckForm.name')}
          value={form.values.title}
          onChange={form.change('title')}
          error={form.errors.title}
          maxLength={120}
          placeholder={t('deckForm.namePlaceholder')}
          autoComplete="off"
        />
        <Field
          as="textarea"
          label={t('deckForm.description')}
          value={form.values.description}
          onChange={form.change('description')}
          error={form.errors.description}
          maxLength={2000}
          rows={3}
          placeholder={t('deckForm.descriptionPlaceholder')}
        />
        <Field
          label={t('deckForm.tags')}
          value={form.values.tags}
          onChange={form.change('tags')}
          error={form.errors.tags}
          placeholder={t('deckForm.tagsPlaceholder')}
          hint={t('deckForm.tagsHint')}
          autoComplete="off"
        />
        <div className="field">
          <FieldLabel as="span" id="deck-visibility-label" hintId="deck-visibility-hint" hint={t('deckForm.accessHint')}>
            {t('deckForm.access')}
          </FieldLabel>
          <Segmented
            labelledBy="deck-visibility-label"
            describedBy="deck-visibility-hint"
            value={form.values.visibility}
            onChange={form.change('visibility')}
            options={[
              { value: 'private', label: t('deckForm.onlyMe'), icon: 'lock' },
              { value: 'public', label: t('deckForm.inCatalog'), icon: 'globe' },
            ]}
          />
        </div>
      </form>
    </Dialog>
  );
}
