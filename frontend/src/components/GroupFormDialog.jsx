import { useEffect, useRef } from 'react';
import * as api from '../api/endpoints';
import { useToast } from '../context/ToastContext';
import { useForm } from '../hooks/useForm';
import { useI18n } from '../i18n/I18nProvider';
import { Dialog } from './Dialog';
import { Alert, Button, Field } from './ui';

const EMPTY = { name: '', subject: '', description: '' };

/** Создание (group = null) или настройки учебной группы. */
export function GroupFormDialog({ open, group, onClose, onSaved }) {
  const { t } = useI18n();
  const toast = useToast();
  const form = useForm(EMPTY);
  const { reset } = form;
  // группу читаем через ref: пока окно открыто, она может обновиться по WebSocket,
  // и форма не должна из-за этого сбрасываться посреди ввода
  const groupRef = useRef(group);
  groupRef.current = group;

  useEffect(() => {
    if (!open) return;
    const g = groupRef.current;
    reset(g ? { name: g.name, subject: g.subject ?? '', description: g.description ?? '' } : EMPTY);
  }, [open, reset]);

  async function submit(event) {
    event.preventDefault();
    if (!form.validate({ name: form.values.name.trim().length < 2 && t('common.minChars', { n: 2 }) })) return;
    const saved = await form.submit((values) => (group ? api.groups.update(group.id, values) : api.groups.create(values)));
    if (saved) {
      toast.success(group ? t('groupForm.saved') : t('groupForm.created'));
      onSaved(saved);
    }
  }

  return (
    <Dialog
      open={open}
      title={group ? t('groupForm.settings') : t('groupForm.new')}
      onClose={onClose}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            {t('common.cancel')}
          </Button>
          <Button variant="primary" type="submit" form="group-form" loading={form.busy}>
            {group ? t('common.save') : t('deckForm.create')}
          </Button>
        </>
      }
    >
      <form id="group-form" className="form" onSubmit={submit} noValidate>
        {form.general && <Alert kind="error">{form.general}</Alert>}
        <Field
          label={t('groupForm.name')}
          value={form.values.name}
          onChange={form.change('name')}
          error={form.errors.name}
          maxLength={80}
          placeholder={t('groupForm.namePlaceholder')}
          autoComplete="off"
        />
        <Field
          label={t('groupForm.subject')}
          value={form.values.subject}
          onChange={form.change('subject')}
          error={form.errors.subject}
          maxLength={60}
          placeholder={t('groupForm.subjectPlaceholder')}
          autoComplete="off"
        />
        <Field
          as="textarea"
          label={t('groupForm.description')}
          value={form.values.description}
          onChange={form.change('description')}
          error={form.errors.description}
          maxLength={1000}
          rows={3}
          placeholder={t('groupForm.descriptionPlaceholder')}
        />
      </form>
    </Dialog>
  );
}
