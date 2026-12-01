// Журнал браузера (задание 6/1): записи копятся и уходят на сервер пачкой, секреты вырезаются.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { flush, logger, pendingEntries, resetLoggerForTests, sanitize } from './logger';

describe('журнал браузера', () => {
  beforeEach(() => {
    resetLoggerForTests();
    vi.useFakeTimers();
    global.fetch = vi.fn(() => Promise.resolve({ ok: true }));
  });

  afterEach(() => {
    vi.useRealTimers();
    delete global.fetch;
    delete navigator.sendBeacon;
  });

  it('пароли и токены не попадают в журнал', () => {
    const clean = sanitize({ email: 'a@b.c', password: 'secret1', nested: { access_token: 'xyz', ok: 1 } });
    expect(clean).toEqual({ email: 'a@b.c', password: '[скрыто]', nested: { access_token: '[скрыто]', ok: 1 } });
  });

  it('обычные записи копятся и уходят одной пачкой через 5 секунд', () => {
    logger.info('открыл колоду');
    logger.warn('медленный ответ', { ms: 3200 });
    expect(fetch).not.toHaveBeenCalled();
    expect(pendingEntries()).toBe(2);

    vi.advanceTimersByTime(5000);
    expect(fetch).toHaveBeenCalledTimes(1);
    const [url, options] = fetch.mock.calls[0];
    expect(url).toMatch(/\/api\/logs$/);
    // text/plain: так браузер шлёт запрос на другой порт без предварительного OPTIONS
    expect(options.headers['Content-Type']).toBe('text/plain');
    const body = JSON.parse(options.body);
    expect(body.entries.map((e) => e.level)).toEqual(['info', 'warn']);
    expect(body.entries[1].context).toEqual({ ms: 3200 });
  });

  it('ошибка отправляется сразу, debug — только в консоль', () => {
    logger.debug('подробность для разработчика');
    logger.error('TypeError: x is undefined');
    expect(fetch).toHaveBeenCalledTimes(1);
    expect(JSON.parse(fetch.mock.calls[0][1].body).entries).toHaveLength(1);
  });

  it('при закрытии вкладки остаток уходит через sendBeacon', () => {
    navigator.sendBeacon = vi.fn(() => true);
    logger.info('последняя запись');
    flush({ beacon: true });
    expect(navigator.sendBeacon).toHaveBeenCalledTimes(1);
    expect(fetch).not.toHaveBeenCalled();
    expect(pendingEntries()).toBe(0);
  });
});
