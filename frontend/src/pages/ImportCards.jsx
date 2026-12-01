import { useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { splitApiError } from '../api/client';
import * as api from '../api/endpoints';
import { Icon } from '../components/Icon';
import { MathText } from '../components/MathText';
import { Alert, Button, Field, Page, PageError, PageLoader } from '../components/ui';
import { useToast } from '../context/ToastContext';
import { useAsync } from '../hooks/useAsync';
import { useTitle } from '../hooks/misc';
import { useI18n } from '../i18n/I18nProvider';

// разделители и ключи их названий в словаре (src/i18n/texts/decks.js)
const SEPARATORS = ['auto', 'semicolon', 'tab', 'dash', 'pipe'];

const SHOWN_ERRORS = 8;
const SHOWN_ROWS = 60;

export default function ImportCards() {
  const { t } = useI18n();
  useTitle(t('import.title'));
  const { deckId } = useParams();
  const navigate = useNavigate();
  const toast = useToast();
  const deck = useAsync(() => api.decks.get(deckId), [deckId]);
  const [text, setText] = useState('');
  const [separator, setSeparator] = useState('auto');
  const [preview, setPreview] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(null); // 'check' | 'save' | null — какая кнопка сейчас работает

  async function run(dryRun) {
    setBusy(dryRun ? 'check' : 'save');
    setError(null);
    try {
      const result = await api.decks.importText(deckId, { text, separator, dry_run: dryRun });
      if (dryRun) {
        setPreview(result);
      } else {
        toast.success(t('import.added', { cards: t('n.cards', { count: result.created }) }));
        navigate(`/decks/${deckId}`);
      }
    } catch (e) {
      const { fields, general } = splitApiError(e);
      setError(general ?? Object.values(fields)[0]);
    } finally {
      setBusy(null);
    }
  }

  function loadFile(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      setText(String(reader.result));
      setPreview(null);
    };
    reader.readAsText(file, 'utf-8');
    event.target.value = '';
  }

  if (deck.error) return <PageError error={deck.error} onRetry={deck.reload} />;
  if (!deck.data) return <PageLoader />;

  return (
    <Page wide crumb={{ label: deck.data.title, to: `/decks/${deckId}` }} title={t('import.title')}>
      <div className="import">
        <div className="import__input stack">
          <Field
            as="textarea"
            label={t('import.text')}
            value={text}
            onChange={(e) => {
              setText(e.target.value);
              setPreview(null);
            }}
            placeholder={t('import.example')}
            rows={12}
            spellCheck={false}
            className="import__textarea"
            aside={text ? t('import.lines', { n: text.split('\n').length }) : null}
          />
          <Field
            as="select"
            label={t('import.separator')}
            value={separator}
            onChange={(e) => {
              setSeparator(e.target.value);
              setPreview(null);
            }}
          >
            {SEPARATORS.map((value) => (
              <option key={value} value={value}>
                {t(`import.sep.${value}`)}
              </option>
            ))}
          </Field>
          {error && <Alert kind="error">{error}</Alert>}
          <div className="row">
            <Button icon="eye" loading={busy === 'check'} disabled={!text.trim() || busy === 'save'} onClick={() => run(true)}>
              {t('import.check')}
            </Button>
            {preview?.items.length > 0 && (
              <Button
                variant="primary"
                icon="import"
                loading={busy === 'save'}
                disabled={busy === 'check'}
                onClick={() => run(false)}
              >
                {t('import.addCards', { cards: t('n.cards', { count: preview.items.length }) })}
              </Button>
            )}
            {/* настоящий <input type="file"> скрыт визуально, но доступен с клавиатуры: фокус рисуется на всей кнопке */}
            <label className="btn btn--ghost">
              <Icon name="clip" />
              {t('import.loadFile')}
              <input type="file" className="visually-hidden" accept=".txt,.csv,.tsv,text/plain" onChange={loadFile} />
            </label>
          </div>
        </div>

        <div className="import__preview">
          {!preview ? (
            <Alert title={t('import.how')}>
              <ol className="import__steps">
                <li>{t('import.step1')}</li>
                <li>{t('import.step2')}</li>
                <li>{t('import.step3')}</li>
              </ol>
            </Alert>
          ) : (
            <div className="stack">
              <p className="small muted">
                {t('import.found')} <b>{t('n.cards', { count: preview.items.length })}</b> ·{' '}
                {t('import.separatorIs', { name: preview.separator_label ?? t('import.separatorNone') })}
              </p>
              {preview.errors.length > 0 && (
                <Alert kind="warning" title={t('import.badLines', { n: preview.errors.length })}>
                  <ul className="import__errors">
                    {preview.errors.slice(0, SHOWN_ERRORS).map((e) => (
                      <li key={e.line}>
                        {t('import.lineError', { line: e.line, message: e.message, text: e.text.slice(0, 50) })}
                      </li>
                    ))}
                  </ul>
                  {preview.errors.length > SHOWN_ERRORS && (
                    <p className="mt-1">{t('import.andMore', { n: preview.errors.length - SHOWN_ERRORS })}</p>
                  )}
                </Alert>
              )}
              {preview.items.length > 0 && (
                <div className="table-wrap">
                  <table className="table table--cards">
                    <thead>
                      <tr>
                        <th className="n">{t('import.line')}</th>
                        <th>{t('common.question')}</th>
                        <th>{t('common.answer')}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {preview.items.slice(0, SHOWN_ROWS).map((item) => (
                        <tr key={item.line}>
                          <td className="n muted">{item.line}</td>
                          <td>
                            <MathText source={item.front} />
                          </td>
                          <td>
                            <MathText source={item.back} />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              {preview.items.length > SHOWN_ROWS && (
                <p className="muted small">{t('import.andMore', { n: preview.items.length - SHOWN_ROWS })}</p>
              )}
            </div>
          )}
        </div>
      </div>
    </Page>
  );
}
