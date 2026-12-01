// Markdown + формулы. Формулы рендерит KaTeX прямо в браузере, сервер хранит исходный текст.
//   $…$   — формула в строке
//   $$…$$ — формула отдельным блоком
// HTML в тексте отключён (html: false), поэтому вставить <script> через карточку нельзя.
import MarkdownIt from 'markdown-it';
import katex from 'katex';
import { t } from '../i18n/core';

const md = new MarkdownIt({ html: false, linkify: true, breaks: true, typographer: false });

function escapeHtml(text) {
  return text.replace(/[&<>"']/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[ch]);
}

// правило разбора: встретили $ — пытаемся найти закрывающий
function mathInline(state, silent) {
  const { src, pos, posMax } = state;
  if (src.charCodeAt(pos) !== 0x24 /* $ */) return false;

  const display = src.charCodeAt(pos + 1) === 0x24;
  const opener = display ? 2 : 1;
  const start = pos + opener;
  let end = start;

  while (end < posMax) {
    end = src.indexOf(display ? '$$' : '$', end);
    if (end === -1) return false;
    if (src.charCodeAt(end - 1) === 0x5c /* \ */) {
      end += 1;
      continue;
    }
    break;
  }
  if (end < start || end + opener > posMax) return false;

  const content = src.slice(start, end);
  if (!content.trim()) return false;
  // «$5 и $10» — не формула: у inline-формулы нет пробелов по краям
  if (!display && (/^\s/.test(content) || /\s$/.test(content))) return false;

  if (!silent) {
    const token = state.push(display ? 'math_display' : 'math_inline', 'math', 0);
    token.content = content;
  }
  state.pos = end + opener;
  return true;
}

/**
 * Число после ^ и _ целиком в скобки: x^10 → x^{10}, a_12 → a_{12}, x^-1 → x^{-1}.
 * В LaTeX степень берёт только один символ, и $x^10$ рисуется как «x¹ и 0 рядом».
 * Так почти никто не задумывает, а писать скобки в чате неудобно. Поэтому помогаем.
 * Не трогаем: одну цифру (x^2 и так верно), скобки, которые человек поставил сам (x^{10}),
 * и \_ (это просто знак подчёркивания, а не индекс).
 */
export function groupNumbers(tex) {
  return tex.replace(/(?<!\\)([\^_])(\d{2,}|-\d+)/g, '$1{$2}');
}

function renderMath(content, displayMode, env) {
  try {
    // htmlAndMathml: картинка формулы + скрытая MathML-копия, которую читают экранные дикторы
    return katex.renderToString(groupNumbers(content), {
      displayMode,
      throwOnError: true,
      strict: false,
      output: 'htmlAndMathml',
    });
  } catch (error) {
    const message = String(error?.message ?? error).replace(/^KaTeX parse error:\s*/, '');
    if (env) (env.mathErrors ||= []).push({ tex: content, message });
    return `<span class="math-error" title="${escapeHtml(message)}">${escapeHtml(content)}</span>`;
  }
}

md.inline.ruler.after('escape', 'math', mathInline);
md.renderer.rules.math_inline = (tokens, idx, _opts, env) => renderMath(tokens[idx].content, false, env);
md.renderer.rules.math_display = (tokens, idx, _opts, env) => renderMath(tokens[idx].content, true, env);

// внешние ссылки открываются в новой вкладке
const defaultLink = md.renderer.rules.link_open || ((tokens, idx, opts, env, self) => self.renderToken(tokens, idx, opts));
md.renderer.rules.link_open = (tokens, idx, opts, env, self) => {
  tokens[idx].attrSet('target', '_blank');
  tokens[idx].attrSet('rel', 'noopener noreferrer');
  return defaultLink(tokens, idx, opts, env, self);
};

const cache = new Map();

/** Возвращает { html, errors } — errors: ошибки в формулах (для подсказки в редакторе). */
export function renderMarkdown(source = '') {
  if (cache.has(source)) return cache.get(source);
  const env = {};
  const html = md.render(source, env);
  const result = { html, errors: env.mathErrors ?? [] };
  if (cache.size > 500) cache.clear();
  cache.set(source, result);
  return result;
}

/** Текст без разметки — для коротких превью (последнее сообщение и т.п.). */
export function plainPreview(source = '', max = 90) {
  const text = source
    .replace(/```[\s\S]*?```/g, `[${t('common.codeWord')}]`)
    .replace(/\$\$[\s\S]+?\$\$|\$[^$\n]+?\$/g, `[${t('common.formulaWord')}]`)
    .replace(/[*_`#>]/g, '')
    .replace(/\s+/g, ' ')
    .trim();
  return text.length > max ? `${text.slice(0, max - 1)}…` : text;
}
