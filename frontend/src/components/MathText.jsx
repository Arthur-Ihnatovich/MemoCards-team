import { useMemo } from 'react';
import { useI18n } from '../i18n/I18nProvider';
import { renderMarkdown } from '../lib/markdown';

/** Текст с Markdown и формулами ($…$, $$…$$). Рендер в браузере через KaTeX. */
export function MathText({ source, className = '', as: Tag = 'div' }) {
  const { html } = useMemo(() => renderMarkdown(source ?? ''), [source]);
  // HTML в Markdown отключён, KaTeX не выполняет скрипты — вставлять безопасно
  return <Tag className={`md ${className}`} dangerouslySetInnerHTML={{ __html: html }} />;
}

export function CardFace({ side = 'front', source, label, extra }) {
  const { t } = useI18n();
  return (
    <div className={`cardface cardface--${side}`}>
      <div className="cardface__label">
        <span>{label ?? (side === 'front' ? t('common.question') : t('common.answer'))}</span>
        {extra}
      </div>
      <div className="cardface__content">
        {source?.trim() ? <MathText source={source} /> : <span className="muted">{t('common.empty')}</span>}
      </div>
    </div>
  );
}
