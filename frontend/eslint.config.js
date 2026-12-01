// Проверка кода: npm run lint. Находит ошибки и подозрительные места в JavaScript и React
// (неиспользуемые переменные, нарушения правил хуков, опечатки в JSX).
import js from '@eslint/js';
import react from 'eslint-plugin-react';
import reactHooks from 'eslint-plugin-react-hooks';
import reactRefresh from 'eslint-plugin-react-refresh';
import globals from 'globals';

export default [
  { ignores: ['dist', 'coverage'] },
  {
    files: ['**/*.{js,jsx}'],
    languageOptions: {
      ecmaVersion: 2022,
      sourceType: 'module',
      globals: { ...globals.browser },
      parserOptions: { ecmaFeatures: { jsx: true } },
    },
    settings: { react: { version: '18.3' } },
    plugins: { react, 'react-hooks': reactHooks, 'react-refresh': reactRefresh },
    rules: {
      ...js.configs.recommended.rules,
      ...react.configs.recommended.rules,
      ...react.configs['jsx-runtime'].rules,
      ...reactHooks.configs.recommended.rules,
      // проект на JavaScript: типы пропсов не описываем (в TypeScript это делали бы типы)
      'react/prop-types': 'off',
      // кавычки «ёлочки» и апострофы в русском тексте JSX — это нормально
      'react/no-unescaped-entities': 'off',
      // файл с компонентом может экспортировать и вспомогательное (хук, константу) — тогда
      // при правке в dev-режиме страница просто перезагрузится целиком
      'react-refresh/only-export-components': 'off',
      'no-unused-vars': ['error', { varsIgnorePattern: '^_', argsIgnorePattern: '^_' }],
    },
  },
  {
    // конфиги и тесты выполняются в Node.js
    files: ['*.config.js', 'src/test/**', '**/*.test.{js,jsx}'],
    languageOptions: { globals: { ...globals.node } },
  },
];
