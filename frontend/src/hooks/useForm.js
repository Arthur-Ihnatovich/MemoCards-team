import { useCallback, useState } from 'react';
import { splitApiError } from '../api/client';

/**
 * Состояние формы: значения, ошибки у полей, общая ошибка над формой, «идёт отправка».
 *
 *   const form = useForm({ email: '' });
 *   <Field value={form.values.email} onChange={form.change('email')} error={form.errors.email} />
 *   if (!form.validate({ email: !form.values.email && 'Введите почту' })) return;
 *   const saved = await form.submit((values) => api.users.update(values)); // null — если сервер вернул ошибку
 *
 * Ошибки сервера раскладываются сами: у полей ({ email: 'Уже занят' }) или одной строкой над формой.
 */
export function useForm(initial) {
  const [values, setValues] = useState(initial);
  const [errors, setErrors] = useState({});
  const [general, setGeneral] = useState(null);
  const [busy, setBusy] = useState(false);

  // change('email') подходит и для <input> (придёт событие), и для Segmented (придёт само значение)
  const change = (field) => (eventOrValue) => {
    const value = eventOrValue?.target ? eventOrValue.target.value : eventOrValue;
    setValues((current) => ({ ...current, [field]: value }));
    setErrors((current) => ({ ...current, [field]: undefined }));
    setGeneral(null);
  };

  const reset = useCallback((next) => {
    setValues(next);
    setErrors({});
    setGeneral(null);
  }, []);

  /** Проверка на клиенте: { поле: 'текст ошибки' | false }. Вернёт true, если ошибок нет. */
  const validate = (problems) => {
    const found = Object.fromEntries(Object.entries(problems).filter(([, message]) => message));
    setErrors(found);
    return Object.keys(found).length === 0;
  };

  async function submit(action) {
    setBusy(true);
    setGeneral(null);
    try {
      return await action(values);
    } catch (error) {
      const { fields, general: message } = splitApiError(error);
      setErrors(fields);
      setGeneral(message);
      return null;
    } finally {
      setBusy(false);
    }
  }

  return { values, setValues, errors, setErrors, general, setGeneral, busy, change, reset, validate, submit };
}
