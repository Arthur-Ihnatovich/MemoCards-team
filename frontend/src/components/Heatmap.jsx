// Тепловая карта активности: столбец — неделя (пн…вс), клетка — день.
import { useI18n } from '../i18n/I18nProvider';
import { formatDay, isoDay, monthShort, parseIsoDay } from '../lib/format';

function level(count) {
  if (!count) return 0;
  if (count < 5) return 1;
  if (count < 10) return 2;
  if (count < 20) return 3;
  return 4;
}

export function Heatmap({ days }) {
  const { t } = useI18n();
  if (!days?.length) return null;
  const counts = new Map(days.map((d) => [d.date, d.count]));
  const first = parseIsoDay(days[0].date);
  const last = parseIsoDay(days[days.length - 1].date);

  // начинаем с понедельника недели, в которую попал первый день
  const start = new Date(first);
  start.setDate(start.getDate() - ((start.getDay() + 6) % 7));

  const weeks = [];
  const months = [];
  for (let cursor = new Date(start); cursor <= last;) {
    const week = [];
    for (let i = 0; i < 7; i += 1) {
      const key = isoDay(cursor);
      week.push({ key, date: new Date(cursor), count: counts.get(key) ?? 0, outside: cursor < first || cursor > last });
      cursor.setDate(cursor.getDate() + 1);
    }
    const firstDay = week[0].date;
    const prevMonth = weeks.length ? weeks[weeks.length - 1][0].date.getMonth() : null;
    months.push(firstDay.getMonth() !== prevMonth ? monthShort(firstDay) : '');
    weeks.push(week);
  }
  // Первая неделя часто захватывает конец прошлого месяца. Если новый месяц начинается
  // через неделю-две, подпись первой колонки убираем, иначе «нояб» и «дек» слипаются (так делает и GitHub).
  if (months.slice(1, 3).some(Boolean)) months[0] = '';
  const todayKey = isoDay(new Date());
  // то, что видно глазами, — одной фразой для экранного диктора
  const total = days.reduce((sum, d) => sum + d.count, 0);
  const active = days.filter((d) => d.count > 0).length;
  const summary = t('heatmap.summary', { days: days.length, answers: t('n.answers', { count: total }), active });

  return (
    <div className="heatmap">
      <div className="heatmap__scroll">
        <div>
          <div className="heatmap__months" aria-hidden>
            {months.map((label, i) => (
              <span key={i}>{label}</span>
            ))}
          </div>
          <div className="heatmap__grid" role="img" aria-label={summary}>
            {weeks.map((week, i) => (
              <div className="heatmap__week" key={i}>
                {week.map((day) => (
                  <span
                    key={day.key}
                    className={`heatmap__day${day.outside ? ' is-future' : ''}${day.key === todayKey ? ' is-today' : ''}`}
                    data-level={level(day.count)}
                    title={t('heatmap.day', { day: formatDay(day.date), answers: t('n.answers', { count: day.count }) })}
                  />
                ))}
              </div>
            ))}
          </div>
        </div>
      </div>
      <div className="heatmap__legend" aria-hidden>
        {t('heatmap.less')}
        {[0, 1, 2, 3, 4].map((l) => (
          <span key={l} className="heatmap__day" data-level={l} />
        ))}
        {t('heatmap.more')}
      </div>
    </div>
  );
}
