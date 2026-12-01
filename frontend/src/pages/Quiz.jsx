import { useCallback, useEffect, useRef, useState } from 'react';
import { useBlocker, useParams } from 'react-router-dom';
import * as api from '../api/endpoints';
import { Dialog, useConfirm } from '../components/Dialog';
import { Icon } from '../components/Icon';
import { MathText } from '../components/MathText';
import { Alert, Button, PageLoader, cx } from '../components/ui';
import { useHotkeys, useTitle, useUnsavedWarning } from '../hooks/misc';
import { useI18n } from '../i18n/I18nProvider';

const KEYS = ['1', '2', '3', '4'];
const QUIZ_SIZE = 10;

/** Итог одной фразой: ключ в словаре по доле верных ответов. */
export function verdictKey(score, total) {
  const share = total ? score / total : 0;
  if (share === 1) return 'quiz.verdict.all';
  if (share >= 0.8) return 'quiz.verdict.good';
  if (share >= 0.5) return 'quiz.verdict.some';
  return 'quiz.verdict.bad';
}

function Result({ quiz, onRetry }) {
  const { t } = useI18n();
  return (
    <div className="quiz">
      <header>
        <p className="muted small">{t('quiz.of', { deck: quiz.deck.title })}</p>
        <h1 className="h1">{t('quiz.result', { score: quiz.score, total: quiz.total })}</h1>
        <p className="page-head__desc">{t(verdictKey(quiz.score, quiz.total))}</p>
      </header>
      <div className="row">
        <Button variant="primary" icon="refresh" onClick={onRetry}>
          {t('quiz.new')}
        </Button>
        <Button icon="play" to={`/study/${quiz.deck.id}`}>
          {t('quiz.studyDeck')}
        </Button>
        <Button variant="ghost" icon="arrow-left" to={`/decks/${quiz.deck.id}`}>
          {t('quiz.toDeck')}
        </Button>
      </div>
      <div className="table-wrap">
        <table className="table table--cards">
          <thead>
            <tr>
              <th className="n">
                <span className="visually-hidden">{t('quiz.isCorrect')}</span>
              </th>
              <th>{t('common.question')}</th>
              <th>{t('quiz.yourAnswer')}</th>
              <th>{t('quiz.rightAnswer')}</th>
            </tr>
          </thead>
          <tbody>
            {quiz.items.map((item) => (
              <tr key={item.id}>
                <td className={cx('n', item.is_correct ? 'result-ok' : 'result-bad')}>
                  <Icon
                    name={item.is_correct ? 'check' : 'x'}
                    size={16}
                    title={item.is_correct ? t('quiz.correct') : t('quiz.wrong')}
                  />
                </td>
                <td>
                  <MathText source={item.prompt} />
                </td>
                <td className={item.is_correct ? 'result-ok' : 'result-bad'}>
                  {item.chosen_index == null ? (
                    <span className="muted">{t('quiz.noAnswer')}</span>
                  ) : (
                    <MathText source={item.options[item.chosen_index]} />
                  )}
                </td>
                <td>
                  {item.is_correct ? <span className="muted">—</span> : <MathText source={item.options[item.correct_index]} />}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default function Quiz() {
  const { t } = useI18n();
  const { deckId } = useParams();
  const confirm = useConfirm();
  const [quiz, setQuiz] = useState(null);
  const [error, setError] = useState(null);
  const [submitError, setSubmitError] = useState(null);
  const [answers, setAnswers] = useState({});
  const [position, setPosition] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  // для какой колоды квиз уже создан: StrictMode в разработке вызывает эффект дважды,
  // а второй одинаковый квиз на сервере не нужен
  const startedFor = useRef(null);
  const advanceTimer = useRef(null);
  useTitle(t('quiz.title'));

  const start = useCallback(async () => {
    setQuiz(null);
    setError(null);
    setSubmitError(null);
    setAnswers({});
    setPosition(0);
    try {
      setQuiz(await api.quizzes.create(deckId, QUIZ_SIZE));
    } catch (e) {
      setError(e);
    }
  }, [deckId]);

  useEffect(() => {
    if (startedFor.current === deckId) return;
    startedFor.current = deckId;
    start();
  }, [deckId, start]);

  const item = quiz?.items[position];
  const finished = Boolean(quiz?.finished_at);
  const answered = quiz ? quiz.items.filter((i) => answers[i.id] != null).length : 0;
  const hasUnsavedAnswers = answered > 0 && !finished;
  useUnsavedWarning(hasUnsavedAnswers);
  const blocker = useBlocker(hasUnsavedAnswers);
  useEffect(() => {
    if (finished && blocker.state === 'blocked') blocker.proceed();
  }, [finished, blocker]);
  useEffect(() => () => clearTimeout(advanceTimer.current), []);

  function goTo(nextPosition) {
    clearTimeout(advanceTimer.current);
    advanceTimer.current = null;
    setPosition(nextPosition);
  }

  function choose(optionIndex) {
    if (!item || finished || submitting || advanceTimer.current !== null) return;
    setSubmitError(null);
    setAnswers((a) => ({ ...a, [item.id]: optionIndex }));
    // Пока видна подсветка ответа, повторный клик не должен пропустить следующий вопрос.
    if (position < quiz.items.length - 1) advanceTimer.current = setTimeout(() => goTo(position + 1), 200);
  }

  async function submit() {
    if (submitting) return;
    goTo(position);
    const left = quiz.items.length - answered;
    if (left > 0 && !submitError) {
      const ok = await confirm({
        title: t('quiz.finishTitle'),
        text: t('quiz.finishText', { n: left }),
        confirmLabel: t('quiz.finish'),
      });
      if (!ok) return;
    }
    setSubmitting(true);
    try {
      const payload = Object.entries(answers).map(([item_id, chosen_index]) => ({ item_id, chosen_index }));
      const result = await api.quizzes.submit(quiz.id, payload).catch((e) => {
        // Сервер мог принять ответы до обрыва связи. Забираем уже готовый результат этой попытки.
        if (e.code === 'quiz_finished') return api.quizzes.get(quiz.id);
        throw e;
      });
      setQuiz(result);
    } catch (e) {
      setSubmitError(e);
    } finally {
      setSubmitting(false);
    }
  }

  useHotkeys(
    {
      1: () => choose(0),
      2: () => choose(1),
      3: () => choose(2),
      4: () => choose(3),
      ArrowLeft: () => goTo(Math.max(0, position - 1)),
      ArrowRight: () => goTo(Math.min(quiz.items.length - 1, position + 1)),
    },
    Boolean(item) && !finished && !submitting,
  );

  if (error) {
    const notEnough = error.code === 'not_enough_cards';
    return (
      <div className="quiz">
        <Alert kind={notEnough ? 'warning' : 'error'} title={notEnough ? t('quiz.unavailable') : t('quiz.failed')}>
          {error.message}
          {notEnough && <p>{t('quiz.addCards')}</p>}
        </Alert>
        <div className="row">
          {!notEnough && (
            <Button variant="primary" icon="refresh" onClick={start}>
              {t('common.retry')}
            </Button>
          )}
          <Button variant="ghost" icon="arrow-left" to={`/decks/${deckId}`}>
            {t('quiz.toDeck')}
          </Button>
        </div>
      </div>
    );
  }
  if (!quiz) return <PageLoader label={t('quiz.preparing')} />;
  if (finished) return <Result quiz={quiz} onRetry={start} />;

  return (
    <div className="quiz">
      <div className="quiz__progress" aria-hidden>
        <span style={{ width: `${(answered / quiz.items.length) * 100}%` }} />
      </div>
      <div className="quiz__meta">
        <span>{t('quiz.of', { deck: quiz.deck.title })}</span>
        <span aria-live="polite">{t('quiz.questionOf', { n: position + 1, total: quiz.items.length })}</span>
      </div>

      <div className="quiz__prompt">
        <MathText source={item.prompt} />
      </div>

      <div className="choices" role="radiogroup" aria-label={t('quiz.options')}>
        {item.options.map((option, i) => (
          <button
            key={i}
            type="button"
            role="radio"
            aria-checked={answers[item.id] === i}
            disabled={submitting}
            className={cx('choice', answers[item.id] === i && 'is-chosen')}
            onClick={() => choose(i)}
          >
            <span className="choice__key" aria-hidden>
              {KEYS[i]}
            </span>
            <MathText source={option} className="choice__text" />
          </button>
        ))}
      </div>

      {submitError && (
        <Alert kind="error" title={t('quiz.submitFailed')}>
          {submitError.message}
        </Alert>
      )}

      <div className="quiz__nav">
        <div className="quiz-dots" role="group" aria-label={t('quiz.questions')}>
          {quiz.items.map((q, i) => (
            <button
              key={q.id}
              type="button"
              className={cx(i === position && 'is-current', answers[q.id] != null && 'is-answered')}
              onClick={() => goTo(i)}
              aria-label={t(answers[q.id] != null ? 'quiz.questionAnswered' : 'quiz.questionN', { n: i + 1 })}
              aria-current={i === position ? 'step' : undefined}
            />
          ))}
        </div>
        <div className="row">
          <Button size="sm" variant="ghost" icon="arrow-left" disabled={position === 0} onClick={() => goTo(position - 1)}>
            {t('common.back')}
          </Button>
          <Button variant="primary" loading={submitting} onClick={submit}>
            {submitError ? t('quiz.retrySubmit') : t('quiz.finishCount', { done: answered, total: quiz.items.length })}
          </Button>
        </div>
      </div>
      <p className="muted small hide-phone">
        {t('quiz.keysHint1')} <kbd>1</kbd>–<kbd>4</kbd> {t('quiz.keysHint2')} <kbd>←</kbd> <kbd>→</kbd> {t('quiz.keysHint3')}
      </p>
      <Dialog
        open={blocker.state === 'blocked'}
        title={t('quiz.leaveTitle')}
        onClose={blocker.reset}
        footer={
          <>
            <Button onClick={blocker.reset}>{t('quiz.stay')}</Button>
            <Button variant="danger" onClick={blocker.proceed}>
              {t('quiz.exit')}
            </Button>
          </>
        }
      >
        <p>{t('quiz.leaveText')}</p>
      </Dialog>
    </div>
  );
}
