import { useEffect, useId, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import * as api from '../../api/endpoints';
import { useForm } from '../../hooks/useForm';
import { useI18n } from '../../i18n/I18nProvider';
import { Dialog } from '../Dialog';
import { Alert, Button, Field, FieldLabel, Segmented } from '../ui';

const QUESTION_COUNTS = [5, 10, 15, 20];
const SECONDS = [10, 15, 20, 30];

/** Окно «Новое соревнование»: колода, сколько вопросов и сколько секунд на ответ. */
export function NewRoomDialog({ open, group, decks, onClose }) {
  const { t } = useI18n();
  const navigate = useNavigate();
  const form = useForm({ deck_id: '', question_count: 10, seconds_per_question: 15 });
  const { reset } = form;
  const countLabel = useId();
  const secondsLabel = useId();
  // колоды читаем через ref: пока окно открыто, список может обновиться, а выбор сбрасываться не должен
  const decksRef = useRef(decks);
  decksRef.current = decks;

  useEffect(() => {
    if (open) reset({ deck_id: decksRef.current[0]?.id ?? '', question_count: 10, seconds_per_question: 15 });
  }, [open, reset]);

  async function submit(event) {
    event.preventDefault();
    if (!form.validate({ deck_id: !form.values.deck_id && t('rooms.noDecks') })) return;
    const room = await form.submit((values) => api.rooms.create(group.id, values));
    if (room) {
      onClose();
      navigate(`/rooms/${room.id}`);
    }
  }

  return (
    <Dialog
      open={open}
      title={t('rooms.new')}
      onClose={onClose}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            {t('common.cancel')}
          </Button>
          <Button variant="primary" type="submit" form="room-form" loading={form.busy} disabled={!decks.length}>
            {t('rooms.create')}
          </Button>
        </>
      }
    >
      <form id="room-form" className="form" onSubmit={submit} noValidate>
        {form.general && <Alert kind="error">{form.general}</Alert>}
        {decks.length ? (
          <Field
            as="select"
            label={t('rooms.deck')}
            hint={t('rooms.deckHint')}
            value={form.values.deck_id}
            onChange={form.change('deck_id')}
            error={form.errors.deck_id}
          >
            {decks.map((deck) => (
              <option key={deck.id} value={deck.id}>
                {deck.title} ({deck.source})
              </option>
            ))}
          </Field>
        ) : (
          <Alert kind="warning">{t('rooms.noDecks')}</Alert>
        )}
        <div className="field">
          <FieldLabel as="span" id={countLabel}>
            {t('rooms.questions')}
          </FieldLabel>
          <Segmented
            labelledBy={countLabel}
            value={form.values.question_count}
            onChange={form.change('question_count')}
            options={QUESTION_COUNTS.map((n) => ({ value: n, label: String(n) }))}
          />
        </div>
        <div className="field">
          <FieldLabel as="span" id={secondsLabel} hint={t('rooms.rules')}>
            {t('rooms.seconds')}
          </FieldLabel>
          <Segmented
            labelledBy={secondsLabel}
            value={form.values.seconds_per_question}
            onChange={form.change('seconds_per_question')}
            options={SECONDS.map((n) => ({ value: n, label: String(n) }))}
          />
        </div>
      </form>
    </Dialog>
  );
}
