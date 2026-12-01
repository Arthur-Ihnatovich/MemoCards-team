import { useI18n } from '../i18n/I18nProvider';
import { parseIsoDay, percent, weekday } from '../lib/format';

/** Распределение карточек, как «Количество карточек» в статистике Anki. Цвета те же, что у счётчиков. */
export function Breakdown({ stats }) {
  const { t } = useI18n();
  const total = Math.max(stats.total, 1);
  const parts = [
    { key: 'new', label: t('stats.new'), value: stats.new },
    { key: 'learning', label: t('stats.learning'), value: stats.learning },
    { key: 'mastered', label: t('stats.mastered'), value: stats.mastered },
  ];
  return (
    <div className="breakdown">
      <div className="breakdown__bar" role="img" aria-label={parts.map((p) => `${p.label}: ${p.value}`).join(', ')}>
        {parts.map((p) => (
          <span key={p.key} className={`bg-${p.key}`} style={{ flexGrow: p.value / total }} />
        ))}
      </div>
      <div className="breakdown__legend">
        {parts.map((p) => (
          <span key={p.key}>
            <i className={`bg-${p.key}`} />
            {p.label}: <b className="num">{p.value}</b>
          </span>
        ))}
        <span className="muted">{t('stats.accuracy', { value: percent(stats.accuracy) })}</span>
      </div>
    </div>
  );
}

/** Прогноз повторений на неделю, как «Будущие повторения» в Anki. */
export function ForecastBars({ forecast }) {
  const { t } = useI18n();
  const max = Math.max(1, ...forecast.map((d) => d.count));
  const label = (day, index) => (index === 0 ? t('stats.today') : weekday(parseIsoDay(day.date)));
  const summary = t('stats.forecast', { days: forecast.map((day, i) => `${label(day, i)} ${day.count}`).join(', ') });
  if (forecast.every((day) => day.count === 0)) {
    return <p className="muted small">{t('stats.noForecast')}</p>;
  }
  return (
    <div className="bars" role="img" aria-label={summary}>
      {forecast.map((day, index) => (
        <div className="bars__col" key={day.date}>
          <div
            className={`bars__bar${index === 0 ? ' is-today' : ''}`}
            style={{ height: `${Math.max(2, (day.count / max) * 82)}%` }}
          >
            <span className="bars__value">{day.count || ''}</span>
          </div>
          <span className="bars__label">{label(day, index)}</span>
        </div>
      ))}
    </div>
  );
}
