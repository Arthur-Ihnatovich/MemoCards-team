// Повторение карточек: видно вопрос → человек вспоминает → «Показать ответ» → «Не помню» или «Помню».
// Не вспомнил: карточка вернётся через минуту, в этой же сессии.
// Вспомнил: карточка придёт снова завтра, потом всё реже.
// Когда и что показать, решает сервер (app/core/sm2.py); клиент только держит очередь сессии.
import { useEffect, useRef, useState } from 'react';
import { useParams } from 'react-router-dom';
import * as api from '../api/endpoints';
import { MathText } from '../components/MathText';
import { Alert, Button, PageError, PageLoader, cx } from '../components/ui';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { useAsync } from '../hooks/useAsync';
import { useHotkeys, useTitle } from '../hooks/misc';
import { useI18n } from '../i18n/I18nProvider';
import { buttonsFor, GOOD } from '../lib/grades';

const QUEUE_LIMIT = 50;
const MAX_ELAPSED_MS = 3_600_000; // дольше часа над карточкой не считаем (сервер принимает до часа)
const INTRO_KEY = 'memocards.study-intro-seen';

// новые — синие, изучаемые (шаги обучения) — красные, к повторению — зелёные, как в Anki
const kindOf = (item) => (item.state === 'new' ? 'new' : item.state === 'review' ? 'review' : 'learn');

function readFlag(key) {
  try {
    return localStorage.getItem(key) === '1';
  } catch {
    return false;
  }
}

function saveFlag(key) {
  try {
    localStorage.setItem(key, '1');
  } catch {
    /* приватный режим — подсказка покажется ещё раз, не страшно */
  }
}

/**
 * Следующая карточка сессии. session = { main, waiting }:
 *   main    — очередь сервера по порядку (изучаемые, к повторению, новые);
 *   waiting — карточки на шаге обучения, которые вернутся позже: [{ item, dueAt }].
 */
function takeNext({ main, waiting }) {
  const now = Date.now();
  const sorted = [...waiting].sort((a, b) => a.dueAt - b.dueAt);
  // 1) у ждущей карточки подошёл срок — она первая (как в Anki)
  if (sorted.length && sorted[0].dueAt <= now) return { current: sorted[0].item, main, waiting: sorted.slice(1) };
  // 2) иначе — следующая по очереди
  if (main.length) return { current: main[0], main: main.slice(1), waiting: sorted };
  // 3) больше нечего учить — ждущую показываем раньше срока, а не заставляем ждать таймер
  if (sorted.length) return { current: sorted[0].item, main, waiting: sorted.slice(1) };
  return { current: null, main, waiting };
}

/** Разложить очередь сервера: изучаемые карточки, которым ещё рано, — в «ждущие». */
function startSession(cards) {
  const now = Date.now();
  const main = [];
  const waiting = [];
  for (const item of cards) {
    const dueAt = item.due_at ? Date.parse(item.due_at) : 0;
    if (kindOf(item) === 'learn' && dueAt > now) waiting.push({ item, dueAt });
    else main.push(item);
  }
  return takeNext({ main, waiting });
}

function SessionDone({ deck, queue, results, canEdit }) {
  const { t } = useI18n();
  if (deck.card_count === 0) {
    return (
      <div className="session-done">
        <h1 className="h2">{t('study.emptyDeck')}</h1>
        <div className="row row--center">
          {canEdit && (
            <Button variant="primary" icon="plus" to={`/decks/${deck.id}/cards/new`}>
              {t('study.addCard')}
            </Button>
          )}
          <Button variant="ghost" icon="arrow-left" to={`/decks/${deck.id}`}>
            {t('study.toDeck')}
          </Button>
        </div>
      </div>
    );
  }
  const total = results.length;
  const remembered = results.filter((q) => q >= 3).length;
  // новых в колоде больше, чем сервер дал на сегодня, — значит, упёрлись в дневной лимит
  const newLeftover = queue.new_count - queue.cards.filter((c) => c.state === 'new').length;
  return (
    <div className="session-done">
      <h1 className="h2">{t('study.done')}</h1>
      {total > 0 && <p>{t('study.sessionResult', { total, percent: Math.round((remembered / total) * 100) })}</p>}
      <p className="muted">
        {newLeftover > 0 ? t('study.newLeftover', { cards: t('n.cards', { count: newLeftover }) }) : t('study.comeBack')}
      </p>
      <div className="row row--center">
        <Button variant="primary" icon="arrow-left" to={`/decks/${deck.id}`}>
          {t('study.toDeck')}
        </Button>
        {deck.card_count >= 4 && (
          <Button icon="quiz" to={`/quiz/${deck.id}`}>
            {t('study.quizYourself')}
          </Button>
        )}
      </div>
    </div>
  );
}

export default function Study() {
  const { t } = useI18n();
  const { deckId } = useParams();
  const { user } = useAuth();
  const toast = useToast();
  const queue = useAsync(() => api.study.queue(deckId, QUEUE_LIMIT), [deckId]);
  const [session, setSession] = useState(null); // { current, main, waiting }
  const [shown, setShown] = useState(false);
  const [results, setResults] = useState([]); // оценки за сессию
  const [answered, setAnswered] = useState([]); // номера ответов этой вкладки для отмены
  const [busy, setBusy] = useState(false);
  const [introSeen, setIntroSeen] = useState(() => readFlag(INTRO_KEY));
  const shownAt = useRef(Date.now());
  useTitle(queue.data ? queue.data.deck.title : t('study.title'));

  useEffect(() => {
    if (!queue.data) return;
    setSession(startSession(queue.data.cards));
    setShown(false);
  }, [queue.data]);

  const current = session?.current;
  // с какого момента человек думает над карточкой (сервер хранит это для статистики)
  useEffect(() => {
    shownAt.current = Date.now();
  }, [current]);

  // очередь кончилась, а сервер отдал полную порцию — может быть ещё: догружаем
  const { reload, loading } = queue;
  const batchFull = (queue.data?.cards.length ?? 0) >= QUEUE_LIMIT;
  useEffect(() => {
    if (session && !session.current && batchFull && !loading) reload();
  }, [session, batchFull, loading, reload]);

  const buttons = buttonsFor(user.answer_buttons);

  async function grade(quality) {
    if (!current || !shown || busy) return;
    setBusy(true);
    try {
      const elapsed = Math.min(Date.now() - shownAt.current, MAX_ELAPSED_MS);
      const result = await api.study.review(current.card.id, quality, elapsed);
      setResults((r) => [...r, quality]);
      setAnswered((a) => [...a, result.review_id]);
      if (result.is_leech && !current.is_leech) {
        toast.info(t('study.leechToast'));
      }
      setSession((s) => {
        // шаг обучения — карточка вернётся в этой сессии через due_in_seconds
        const waiting = result.again
          ? [...s.waiting, { item: result.again, dueAt: Date.now() + result.due_in_seconds * 1000 }]
          : s.waiting;
        return takeNext({ main: s.main, waiting });
      });
      setShown(false);
    } catch (e) {
      toast.error(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function undo() {
    if (!answered.length || busy) return;
    setBusy(true);
    try {
      const restored = await api.study.undo(answered.at(-1));
      const id = restored.card.id;
      setResults((r) => r.slice(0, -1));
      setAnswered((a) => a.slice(0, -1));
      setSession((s) => {
        // карточка возвращается на экран; та, что была на экране, — обратно в начало очереди
        const back = s.current && s.current.card.id !== id ? [s.current] : [];
        return {
          current: restored,
          main: [...back, ...s.main.filter((item) => item.card.id !== id)],
          waiting: s.waiting.filter((w) => w.item.card.id !== id),
        };
      });
      setShown(false);
      toast.info(t('study.undone'));
    } catch (e) {
      toast.error(e.message);
      if (e.code === 'review_changed') {
        // Другая вкладка изменила карточку. Начинаем с её актуального состояния на сервере.
        setAnswered([]);
        setResults([]);
        setSession(null);
        reload();
      }
    } finally {
      setBusy(false);
    }
  }

  // Пробел и Enter только открывают ответ, оценку ставят клавишами 1–2 (1–4) или кнопкой.
  // Если бы второй пробел ставил «Помню», случайное двойное нажатие пролистывало бы карточку,
  // а человек даже не успел бы прочитать ответ.
  const keymap = {
    ' ': () => setShown(true),
    Enter: () => setShown(true),
    KeyZ: undo, // по коду клавиши — работает и в русской раскладке
  };
  buttons.forEach((b) => {
    keymap[b.hotkey] = () => grade(b.quality);
  });
  useHotkeys(keymap, Boolean(session));

  if (queue.error) {
    return (
      <div className="study-message">
        <PageError error={queue.error} onRetry={queue.reload} />
      </div>
    );
  }
  if (!session || (loading && !current)) return <PageLoader />;

  const deck = queue.data.deck;
  const canEdit = deck.owner.id === user.id;
  if (!current) return <SessionDone deck={deck} queue={queue.data} results={results} canEdit={canEdit} />;

  const remaining = [current, ...session.main, ...session.waiting.map((w) => w.item)];
  const counts = { new: 0, learn: 0, review: 0 };
  remaining.forEach((item) => {
    counts[kindOf(item)] += 1;
  });
  const kind = kindOf(current);
  const total = results.length + remaining.length;
  const two = buttons.length === 2;
  const previews = current.previews;

  const closeIntro = () => {
    saveFlag(INTRO_KEY);
    setIntroSeen(true);
  };

  return (
    <div className="reviewer">
      <div
        className="reviewer__progress"
        role="progressbar"
        aria-label={t('study.progress')}
        aria-valuemin={0}
        aria-valuemax={total}
        aria-valuenow={results.length}
      >
        <span style={{ width: `${total ? (results.length / total) * 100 : 0}%` }} />
      </div>

      <div className="reviewer__deck">
        <span>{deck.title}</span>
        {current.is_leech && (
          <span className="tag tag--danger" title={t('study.leechTitle')}>
            {t('study.leechTag')}
          </span>
        )}
      </div>

      {!introSeen && (
        <div className="reviewer__intro">
          <Alert title={t('study.introTitle')} onClose={closeIntro}>
            <p>{t('study.intro1')}</p>
            <p>{t('study.intro2')}</p>
          </Alert>
        </div>
      )}

      <div className="reviewer__card" aria-live="polite">
        <MathText source={current.card.front} />
        {shown && (
          <>
            <hr />
            <MathText source={current.card.back} />
          </>
        )}
      </div>

      <div className="reviewer__bar">
        <div className="reviewer__bar-inner">
          <div className="reviewer__side">
            <Button
              size="sm"
              variant="ghost"
              icon="undo"
              onClick={undo}
              disabled={!answered.length || busy}
              aria-label={t('study.undoLast')}
              title={t('study.undoLastKey')}
            >
              <span className="hide-phone">{t('study.undo')}</span>
            </Button>
          </div>

          <div className="reviewer__center">
            <p className="reviewer__counts">
              <span className="visually-hidden">
                {t('study.remaining', { new: counts.new, learn: counts.learn, review: counts.review })}
              </span>
              <span aria-hidden>
                <span className={cx('c-new', kind === 'new' && 'is-current')}>{counts.new}</span>
                {' + '}
                <span className={cx('c-learn', kind === 'learn' && 'is-current')}>{counts.learn}</span>
                {' + '}
                <span className={cx('c-review', kind === 'review' && 'is-current')}>{counts.review}</span>
              </span>
            </p>

            {shown ? (
              <div className="answer-buttons" role="group" aria-label={t('study.didYouRemember')}>
                {buttons.map((b) => (
                  <div className={cx('answer', two && 'answer--wide')} key={b.quality}>
                    {/* над кнопкой — через сколько карточка вернётся, как в Anki */}
                    <span className="answer__time">{previews[b.key]}</span>
                    <Button
                      variant={b.quality === GOOD ? 'primary' : undefined}
                      disabled={busy}
                      onClick={() => grade(b.quality)}
                      aria-label={t('study.returnsIn', { label: t(b.label), time: previews[b.key] })}
                      title={t('study.key', { key: b.hotkey })}
                    >
                      {t(b.label)}
                    </Button>
                  </div>
                ))}
              </div>
            ) : (
              <Button variant="primary" onClick={() => setShown(true)}>
                {t('study.showAnswer')}
              </Button>
            )}

            {/* подсказка по клавишам — только на компьютере */}
            <p className="reviewer__keys hide-phone">
              {!shown ? (
                <span>
                  <kbd>{t('study.space')}</kbd> {t('study.showAnswerHint')}
                </span>
              ) : (
                <>
                  {buttons.map((b) => (
                    <span key={b.hotkey}>
                      <kbd>{b.hotkey}</kbd> {t(b.label).toLowerCase()}
                    </span>
                  ))}
                  <span>
                    <kbd>Z</kbd> {t('study.undoHint')}
                  </span>
                </>
              )}
            </p>
          </div>

          <div className="reviewer__side">
            {canEdit && (
              <Button
                size="sm"
                variant="ghost"
                icon="edit"
                to={`/decks/${deck.id}/cards/${current.card.id}/edit`}
                aria-label={t('study.editCard')}
                title={t('study.editCard')}
              >
                <span className="hide-phone">{t('study.edit')}</span>
              </Button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
