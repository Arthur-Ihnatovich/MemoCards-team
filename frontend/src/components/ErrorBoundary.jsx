import { Component } from 'react';
import { t } from '../i18n/core';
import { logger } from '../lib/logger';
import { Button } from './ui';

/**
 * Ловит ошибки отрисовки страницы. Без него одна ошибка в любом компоненте
 * оставляет вместо всего приложения белый экран.
 * В каркасах (AppShell и др.) стоит с key={адрес страницы}: при переходе на другую страницу
 * он «забывает» ошибку и снова показывает содержимое.
 * Ошибка сразу уходит в журнал на сервер (задание 6/1) — вместе со списком компонентов,
 * в которых она случилась.
 */
export class ErrorBoundary extends Component {
  state = { error: null };

  static getDerivedStateFromError(error) {
    return { error };
  }

  componentDidCatch(error, info) {
    logger.error(`Ошибка отрисовки страницы: ${error?.message ?? error}`, {
      stack: error?.stack,
      componentStack: info.componentStack,
    });
  }

  render() {
    if (!this.state.error) return this.props.children;
    // класс-компонент не может вызвать useI18n, поэтому берём перевод напрямую (язык — текущий)
    return (
      <div className="crash" role="alert">
        <h1 className="h2">{t('crash.title')}</h1>
        <p className="muted">{t('crash.text')}</p>
        {import.meta.env.DEV && <pre>{String(this.state.error?.stack ?? this.state.error)}</pre>}
        <div className="row">
          <Button variant="primary" icon="refresh" onClick={() => window.location.reload()}>
            {t('crash.reload')}
          </Button>
          <Button variant="ghost" icon="arrow-left" to="/today">
            {t('common.toHome')}
          </Button>
        </div>
      </div>
    );
  }
}
