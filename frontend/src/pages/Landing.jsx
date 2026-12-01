import { useState } from 'react';
import { MathText } from '../components/MathText';
import { Button, Page, Section } from '../components/ui';
import { useTitle } from '../hooks/misc';
import { useI18n } from '../i18n/I18nProvider';

// пробные карточки: текст — на языке интерфейса, формулы одинаковые на всех языках
const SAMPLES = [
  {
    deck: 'landing.sample1.deck',
    front: () => '$$\\lim_{x\\to 0}\\frac{\\sin x}{x}$$',
    back: (t) => `$$=1$$\n${t('landing.sample1.note')}`,
  },
  {
    deck: 'landing.sample2.deck',
    front: (t) => t('landing.sample2.front'),
    back: () => '$$P(H\\,|\\,A)=\\frac{P(H)\\,P(A\\,|\\,H)}{P(A)}$$',
  },
  {
    deck: 'landing.sample3.deck',
    front: (t) => `${t('landing.sample3.front')} $2\\times 2$`,
    back: () => '$$\\begin{vmatrix} a & b \\\\ c & d \\end{vmatrix}=ad-bc$$',
  },
];

export default function Landing() {
  const { t } = useI18n();
  useTitle(t('landing.title'));
  const [index, setIndex] = useState(0);
  const [shown, setShown] = useState(false);
  // что произойдёт с карточкой после ответа (так же работает настоящий экран повторения)
  const [outcome, setOutcome] = useState(null);
  const sample = SAMPLES[index];

  const answer = (key) => {
    setOutcome(key);
    setShown(false);
    setIndex((i) => (i + 1) % SAMPLES.length);
  };

  return (
    <Page title="MemoCards" description={t('landing.lead')}>
      <Section id="try" title={t('landing.try')}>
        <div className="demo-card">
          <div className="demo-card__deck">{t(sample.deck)}</div>
          <div className="demo-card__body">
            <MathText source={sample.front(t)} />
            {shown && (
              <>
                <hr />
                <MathText source={sample.back(t)} />
              </>
            )}
          </div>
          <div className="demo-card__foot">
            <div className="row row--center">
              {shown ? (
                <>
                  <Button onClick={() => answer('landing.forgot')}>{t('grade.forgot')}</Button>
                  <Button variant="primary" onClick={() => answer('landing.remembered')}>
                    {t('grade.remembered')}
                  </Button>
                </>
              ) : (
                <Button variant="primary" onClick={() => setShown(true)}>
                  {t('study.showAnswer')}
                </Button>
              )}
            </div>
            <p className="demo-card__hint" aria-live="polite">
              {t(outcome ?? 'landing.hint')}
            </p>
          </div>
        </div>
      </Section>

      <Section id="inside" title={t('landing.inside')}>
        <div className="intro-list">
          <div>
            <h3 className="h3">{t('landing.formulas.title')}</h3>
            <MathText source={t('landing.formulas.text')} />
          </div>
          <div>
            <h3 className="h3">{t('landing.review.title')}</h3>
            <p>{t('landing.review.text')}</p>
          </div>
          <div>
            <h3 className="h3">{t('landing.groups.title')}</h3>
            <p>{t('landing.groups.text')}</p>
          </div>
        </div>
        <div className="row mt-6">
          <Button variant="primary" to="/register">
            {t('landing.signUp')}
          </Button>
          <Button variant="ghost" to="/login">
            {t('landing.haveAccount')}
          </Button>
        </div>
      </Section>

      <p className="muted small mt-7">{t('landing.footer')}</p>
    </Page>
  );
}
