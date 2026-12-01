// Подготовка перед каждым файлом тестов (подключается в vite.config.js → test.setupFiles).
import '@testing-library/jest-dom/vitest'; // проверки вида expect(кнопка).toBeDisabled()
import { cleanup } from '@testing-library/react';
import { afterEach } from 'vitest';

// после каждого теста убираем отрисованное, чтобы тесты не мешали друг другу
afterEach(() => {
  cleanup();
  localStorage.clear();
});

// В jsdom нет matchMedia (медиа-запросы) — подставляем простую заглушку «экран широкий, тема светлая»
if (!window.matchMedia) {
  window.matchMedia = (query) => ({
    matches: false,
    media: query,
    addEventListener() {},
    removeEventListener() {},
  });
}
