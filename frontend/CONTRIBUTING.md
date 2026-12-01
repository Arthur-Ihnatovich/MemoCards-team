# Как мы работаем над MemoCards

Правила общие для обоих репозиториев и описаны в одном месте:
[`backend/CONTRIBUTING.md`](../backend/CONTRIBUTING.md) (на GitHub — файл `CONTRIBUTING.md`
в репозитории `backend`). Там же: доска задач, ветки, коммиты, pull request, ревью, релизы
и Definition of Done.

Документация проекта ведётся в `backend/docs/` ([оглавление](../backend/docs/README.md)).

Коротко для клиента:

- ветки `feature/…`, `fix/…`, `docs/…`, `chore/…` от свежего `main`, слияние через pull request
  с одобрением ревьюера (Squash and merge);
- перед pull request: `npm test`, `npm run lint`, `npm run format`, `npx vite build`;
- правила интерфейса и словарь действий — в [`README.md`](README.md), разделы «Дизайн» и «Словарь действий».
