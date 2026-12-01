// Кнопки ответа при повторении.
// quality — оценка для сервера (0–5, как в SM-2), key — имя подсказки в ответе сервера
// (previews.again …: «через сколько вернётся»), hotkey — клавиша на клавиатуре,
// label — ключ надписи в словаре (src/i18n/texts/study.js): надпись на языке интерфейса.

export const GOOD = 4; // «Помню» / «Хорошо»

// Четыре кнопки, как в Anki (включаются в профиле)
export const FOUR_BUTTONS = [
  { quality: 1, key: 'again', label: 'grade.again', hotkey: '1' },
  { quality: 3, key: 'hard', label: 'grade.hard', hotkey: '2' },
  { quality: 4, key: 'good', label: 'grade.good', hotkey: '3' },
  { quality: 5, key: 'easy', label: 'grade.easy', hotkey: '4' },
];

// Две кнопки (по умолчанию): «Не помню» — то же, что «Снова», «Помню» — то же, что «Хорошо»
export const TWO_BUTTONS = [
  { quality: 1, key: 'again', label: 'grade.forgot', hotkey: '1' },
  { quality: 4, key: 'good', label: 'grade.remembered', hotkey: '2' },
];

/** Набор кнопок по настройке пользователя (users.answer_buttons: 2 или 4). */
export const buttonsFor = (count) => (count === 4 ? FOUR_BUTTONS : TWO_BUTTONS);
