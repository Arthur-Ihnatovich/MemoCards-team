// Панель формул: вставляет LaTeX-шаблон в позицию курсора.
// Если курсор не внутри $…$, шаблон оборачивается в $…$ автоматически.
// «|» в шаблоне — где окажется курсор после вставки.
// С клавиатуры: Tab — на панель, ← → — между кнопками, Enter — вставить.
import { useMemo, useRef, useState } from 'react';
import katex from 'katex';
import { useI18n } from '../i18n/I18nProvider';

// insert — что вставить внутри формулы; outside — вне формулы, если нужен другой вид
// (степень без основания «$^{2}$» не нарисуется, поэтому снаружи вставляем «$x^{2}$»);
// title — ключ подсказки в словаре (src/i18n/texts/decks.js)
const SNIPPETS = [
  { tex: '\\frac{a}{b}', insert: '\\frac{|}{}', title: 'formula.fraction' },
  { tex: '\\sqrt{x}', insert: '\\sqrt{|}', title: 'formula.root' },
  { tex: 'x^{n}', insert: '^{|}', outside: 'x^{|}', title: 'formula.power' },
  { tex: 'x_{i}', insert: '_{|}', outside: 'x_{|}', title: 'formula.index' },
  { tex: '\\sum', insert: '\\sum_{i=1}^{n} |', title: 'formula.sum' },
  { tex: '\\int', insert: '\\int_{a}^{b} | \\,dx', title: 'formula.integral' },
  { tex: '\\lim', insert: '\\lim_{x \\to |}', title: 'formula.limit' },
  {
    tex: '\\begin{pmatrix}a&b\\\\c&d\\end{pmatrix}',
    insert: '\\begin{pmatrix} | & \\\\  & \\end{pmatrix}',
    title: 'formula.matrix',
  },
  { tex: '\\vec{v}', insert: '\\vec{|}', title: 'formula.vector' },
  { tex: '\\infty', insert: '\\infty', title: 'formula.infinity' },
  { tex: '\\le', insert: '\\le ', title: 'formula.le' },
  { tex: '\\ne', insert: '\\ne ', title: 'formula.ne' },
  { tex: '\\to', insert: '\\to ', title: 'formula.arrow' },
  { tex: '\\cdot', insert: '\\cdot ', title: 'formula.times' },
];

const GREEK = [
  'alpha',
  'beta',
  'gamma',
  'delta',
  'varepsilon',
  'lambda',
  'mu',
  'pi',
  'sigma',
  'varphi',
  'omega',
  'Delta',
  'Sigma',
  'Omega',
];

/** Стоит ли курсор внутри формулы: считаем знаки $ до него (экранированный \$ не считается). */
export function insideMath(text, position) {
  let count = 0;
  for (let i = 0; i < position; i += 1) {
    if (text[i] === '$' && text[i - 1] !== '\\') count += 1;
  }
  return count % 2 === 1;
}

/** Вставить шаблон в поле: выделенный текст попадает на место «|». */
export function insertSnippet(textarea, value, snippet, onChange) {
  const start = textarea?.selectionStart ?? value.length;
  const end = textarea?.selectionEnd ?? value.length;
  const selected = value.slice(start, end);
  const inside = insideMath(value, start);
  const template = inside ? snippet.insert : (snippet.outside ?? snippet.insert);
  let piece = template.includes('|') ? template.replace('|', selected || '|') : template + selected;
  if (!inside) piece = `$${piece}$`;
  const caret = piece.indexOf('|');
  const clean = piece.replace('|', '');
  const next = value.slice(0, start) + clean + value.slice(end);
  onChange(next);
  // после перерисовки React возвращаем курсор в поле — внутрь шаблона
  setTimeout(() => {
    if (!textarea) return;
    textarea.focus();
    const position = start + (caret === -1 ? clean.length : caret);
    textarea.setSelectionRange(position, position);
  }, 0);
}

function Glyph({ tex }) {
  const html = useMemo(() => katex.renderToString(tex, { throwOnError: false }), [tex]);
  return <span aria-hidden dangerouslySetInnerHTML={{ __html: html }} />;
}

export function FormulaToolbar({ textareaRef, value, onChange }) {
  const { t } = useI18n();
  // «блуждающий» tabindex: в панель попадаем одним Tab, дальше ходим стрелками
  const [active, setActive] = useState(0);
  const refs = useRef([]);
  const add = (snippet) => insertSnippet(textareaRef.current, value, snippet, onChange);

  const onKeyDown = (event) => {
    const last = SNIPPETS.length - 1;
    const target = { ArrowRight: active + 1, ArrowLeft: active - 1, Home: 0, End: last }[event.key];
    if (target === undefined) return;
    event.preventDefault();
    const next = Math.min(last, Math.max(0, target));
    setActive(next);
    refs.current[next]?.focus();
  };

  return (
    <div className="formula-bar" role="toolbar" aria-label={t('formula.toolbar')}>
      {SNIPPETS.map((s, index) => (
        <button
          key={s.title}
          ref={(el) => (refs.current[index] = el)}
          type="button"
          className="formula-bar__btn"
          title={t(s.title)}
          aria-label={t(s.title)}
          tabIndex={index === active ? 0 : -1}
          onMouseDown={(e) => e.preventDefault()} // фокус и выделение остаются в поле ввода
          onClick={() => add(s)}
          onKeyDown={onKeyDown}
          onFocus={() => setActive(index)}
        >
          <Glyph tex={s.tex} />
        </button>
      ))}
      <select
        className="formula-bar__select"
        value=""
        aria-label={t('formula.greek')}
        onChange={(e) => e.target.value && add({ insert: `\\${e.target.value} ` })}
      >
        <option value="">α β γ…</option>
        {GREEK.map((letter) => (
          <option key={letter} value={letter}>
            {letter}
          </option>
        ))}
      </select>
    </div>
  );
}
