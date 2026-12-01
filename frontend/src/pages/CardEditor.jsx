import { useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import * as api from '../api/endpoints';
import { useConfirm } from '../components/Dialog';
import { FormulaToolbar } from '../components/FormulaToolbar';
import { CardFace } from '../components/MathText';
import { Alert, Button, FieldLabel, Page, PageError, PageLoader, cx } from '../components/ui';
import { useToast } from '../context/ToastContext';
import { useAsync } from '../hooks/useAsync';
import { useForm } from '../hooks/useForm';
import { useTitle, useUnsavedWarning } from '../hooks/misc';
import { useI18n } from '../i18n/I18nProvider';
import { renderMarkdown } from '../lib/markdown';

const EMPTY = { front: '', back: '' };
const MAX_LENGTH = 5000;

/** Поле одной стороны карточки: панель формул, текст, ошибки в формулах. */
function SideEditor({ id, label, value, onChange, error, inputRef, placeholder }) {
  const { t } = useI18n();
  const mathErrors = useMemo(() => renderMarkdown(value).errors, [value]);
  const hasProblems = Boolean(error) || mathErrors.length > 0;
  return (
    <div className={cx('field', error && 'has-error')}>
      <FieldLabel htmlFor={id} aside={`${value.length} / ${MAX_LENGTH}`}>
        {label}
      </FieldLabel>
      <div>
        <FormulaToolbar textareaRef={inputRef} value={value} onChange={onChange} />
        <textarea
          id={id}
          ref={inputRef}
          className="field__input side-editor__input"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          placeholder={placeholder}
          maxLength={MAX_LENGTH}
          rows={5}
          spellCheck
          aria-invalid={hasProblems}
          aria-describedby={hasProblems ? `${id}-problems` : undefined}
        />
      </div>
      <div id={`${id}-problems`}>
        {error && <p className="field__error">{error}</p>}
        {mathErrors.map((e, i) => (
          <p key={i} className="field__error">
            {t('editor.formulaError', { tex: e.tex.slice(0, 40), message: e.message })}
          </p>
        ))}
      </div>
    </div>
  );
}

export default function CardEditor() {
  const { t } = useI18n();
  const { deckId, cardId } = useParams();
  const editing = Boolean(cardId);
  const navigate = useNavigate();
  const toast = useToast();
  const confirm = useConfirm();
  const deck = useAsync(() => api.decks.get(deckId), [deckId]);
  const existing = useAsync(() => (cardId ? api.cards.get(cardId) : Promise.resolve(null)), [cardId]);
  const form = useForm(EMPTY);
  const { reset } = form;
  // последнее сохранённое содержимое — чтобы понять, есть ли несохранённые правки
  const [saved, setSaved] = useState(EMPTY);
  const [count, setCount] = useState(0);
  const frontRef = useRef(null);
  const backRef = useRef(null);
  useTitle(editing ? t('editor.edit') : t('editor.new'));

  useEffect(() => {
    const initial = existing.data ? { front: existing.data.front, back: existing.data.back } : EMPTY;
    reset(initial);
    setSaved(initial);
  }, [existing.data, reset]);

  const dirty = form.values.front !== saved.front || form.values.back !== saved.back;
  useUnsavedWarning(dirty);

  const change = (field) => (value) => form.change(field)(value);

  async function save(addAnother) {
    const v = form.values;
    const valid = form.validate({
      front: !v.front.trim() && t('editor.needQuestion'),
      back: !v.back.trim() && t('editor.needAnswer'),
    });
    if (!valid) return;
    const result = await form.submit((values) =>
      editing ? api.cards.update(cardId, values) : api.decks.addCard(deckId, values),
    );
    if (!result) return;
    if (editing) {
      setSaved(v);
      toast.success(t('editor.saved'));
      navigate(`/decks/${deckId}`);
      return;
    }
    setCount((n) => n + 1);
    toast.success(t('editor.added'));
    if (addAnother) {
      reset(EMPTY);
      setSaved(EMPTY);
      frontRef.current?.focus();
    } else {
      setSaved(v);
      navigate(`/decks/${deckId}`);
    }
  }

  async function cancel() {
    if (dirty) {
      const ok = await confirm({
        title: t('editor.leaveTitle'),
        text: t('editor.leaveText'),
        confirmLabel: t('editor.leave'),
        danger: true,
      });
      if (!ok) return;
    }
    navigate(`/decks/${deckId}`);
  }

  async function remove() {
    const ok = await confirm({
      title: t('deck.deleteCardTitle'),
      text: t('deck.deleteCardText'),
      confirmLabel: t('common.delete'),
      danger: true,
    });
    if (!ok) return;
    try {
      await api.cards.remove(cardId);
      setSaved(form.values);
      toast.success(t('deck.cardDeleted'));
      navigate(`/decks/${deckId}`);
    } catch (e) {
      toast.error(e.message);
    }
  }

  const onKeyDown = (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') {
      event.preventDefault();
      save(!editing);
    }
  };

  if (deck.error) return <PageError error={deck.error} onRetry={deck.reload} />;
  if (existing.error) return <PageError error={existing.error} onRetry={existing.reload} />;
  if (!deck.data || (editing && !existing.data)) return <PageLoader />;
  if (!deck.data.can_edit) {
    return <PageError error={{ status: 403, message: t('editor.onlyAuthor') }} />;
  }

  return (
    <Page
      wide
      crumb={{ label: deck.data.title, to: `/decks/${deckId}` }}
      title={editing ? t('editor.edit') : t('editor.new')}
      description={!editing && count ? t('editor.addedNow', { n: count }) : null}
    >
      <div className="editor" onKeyDown={onKeyDown}>
        <div className="editor__form">
          {form.general && <Alert kind="error">{form.general}</Alert>}
          <SideEditor
            id="card-front"
            label={t('common.question')}
            value={form.values.front}
            onChange={change('front')}
            error={form.errors.front}
            inputRef={frontRef}
            placeholder={t('editor.questionPlaceholder')}
          />
          <SideEditor
            id="card-back"
            label={t('common.answer')}
            value={form.values.back}
            onChange={change('back')}
            error={form.errors.back}
            inputRef={backRef}
            placeholder={t('editor.answerPlaceholder')}
          />
          <div className="row">
            {editing ? (
              <Button variant="primary" loading={form.busy} onClick={() => save(false)}>
                {t('common.save')}
              </Button>
            ) : (
              <>
                <Button variant="primary" icon="plus" loading={form.busy} onClick={() => save(true)}>
                  {t('editor.add')}
                </Button>
                <Button disabled={form.busy} onClick={() => save(false)}>
                  {t('editor.addClose')}
                </Button>
              </>
            )}
            <Button variant="ghost" onClick={cancel}>
              {t('common.cancel')}
            </Button>
            <span className="muted small hide-phone">
              <kbd>Ctrl</kbd> + <kbd>Enter</kbd> {editing ? t('editor.ctrlEnterSaves') : t('editor.ctrlEnterAdds')}
            </span>
            {editing && (
              <Button variant="ghost" danger icon="trash" className="ml-auto" onClick={remove}>
                {t('common.delete')}
              </Button>
            )}
          </div>
          <Alert title={t('editor.howTo')}>
            {t('editor.howTo1')} <code>$…$</code>
            {t('editor.howTo2')} <code>$$…$$</code>
            {t('editor.howTo3')} <b>{t('editor.bold')}</b>, <i>{t('editor.italic')}</i>, <code>{t('editor.code')}</code>{' '}
            {t('editor.howTo4')}{' '}
            <a className="plain-link" href="https://katex.org/docs/supported.html" target="_blank" rel="noopener noreferrer">
              {t('editor.katexDocs')}
            </a>
            .
          </Alert>
        </div>

        <div className="editor__preview">
          <h2 className="h3">{t('editor.preview')}</h2>
          <CardFace side="front" source={form.values.front} label={t('common.question')} />
          <CardFace side="back" source={form.values.back} label={t('common.answer')} />
        </div>
      </div>
    </Page>
  );
}
