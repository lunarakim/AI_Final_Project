# T4 — Analytics integration
- Member: Tomiris
- Tool: Codex
- Date: 2026-12-15
- Goal: Check real tools through the UI integration module and Gemini.
- Result: Local merge 68da60d. Synthetic demo data only. Selected live runs below are not evaluation scores.

## Copied conversation excerpts

**Codex**

T3 отправлена, хеш ea7b021 проверен. Одобряешь план T4? Волью origin/main в локальную tomiris/agent отдельным merge-коммитом, проверю все восемь инструментов с аналитикой Радмилы, задам Gemini пять согласованных вопросов на синтетических данных, исправлю ошибки в нашей части и запущу pytest. AGENTS.md требует согласовать план и коммит. Отправку T4 согласуем отдельно.

**User**

Одобряю T4 и локальный merge

## Copied terminal excerpts from separate live requests

Gemini 3.6 Flash

```text
Gemini API 504 DEADLINE_EXCEEDED
Какой канал имеет самый высокий ROAS? error [] Gemini не ответил вовремя. Повторите запрос позже.
```

Gemini 3.8 Flash

```text
Gemini API 503 UNAVAILABLE
Какая кампания наиболее эффективна? error [('describe_dataset', {}, True)] Ошибка сервиса Gemini. Повторите запрос позже.
```

Gemini 3.1 Flash-Lite before label handling was fixed

```text
Plan {"status":"ok","facts":[{"call":1,"row":0,"fields":["channel","roas"]}]}
Exception ValueError
Какой канал имеет самый высокий ROAS? error [('describe_dataset', {}, True), ('rank_by_metric', {'metric': 'roas', 'start_date': '2026-09-01', 'end_date': '2026-11-30', 'group_by': 'channel'}, True)] Не удалось проверить ответ. Переформулируйте вопрос.
```

Gemini 3.1 Flash-Lite after label handling was fixed

```text
Какая кампания наиболее эффективна? clarification [] По какому показателю сравнить результаты — ROAS, CPA или конверсия?
Какой канал имеет самый высокий ROAS? ok [('rank_by_metric', {'group_by': 'channel', 'metric': 'roas'}, True)] Максимум · Email · ROAS — 8.98×

ROAS показывает выручку на единицу расходов. Перед изменением бюджета проверьте маржу.
```

```text
Какие кампании требуют оптимизации? ok [('generate_recommendations', {}, True)] Brand Awareness · расходы — 37622.80 · выручка — 14170.64 · ROAS — 0.38× · Проверьте атрибуцию выручки и цели кампании.

Brand Awareness · CPA — 158.75 · Сравните стоимость клика и конверсию по каналам.

New Collection · CPA — 46.97 · Сравните стоимость клика и конверсию по каналам.

ROAS показывает выручку на единицу расходов. Перед изменением бюджета проверьте маржу.
Какие данные необходимы для ответа на вопрос, если информации недостаточно? clarification [] Уточните показатель и период анализа.
```

**Codex**

После смены модели прошли 312 тестов, один пропущен. В реальном ответе на вопрос о снижении эффективности Gemini сама выбрала октябрь и первую половину ноября. Теперь агент показывает даты из таблицы, но выбор периодов всё ещё требует внимания. Проверю ответ с явно заданными месяцами.

Gemini 3.1 Flash-Lite after revising the period instruction

```text
Почему рекламные расходы могли стать менее эффективными? clarification [] Какие даты или периоды сравнить?
Сравни ROAS за сентябрь и ноябрь 2026 года. Какие каналы внесли наибольший отрицательный вклад в изменение? ok [('roas_change_contribution', {'group_by': 'channel', 'period_a': ['2026-09-01', '2026-09-30'], 'period_b': ['2026-11-01', '2026-11-30']}, True), ('describe_dataset', {'start_date': '2026-09-01', 'end_date': '2026-09-30'}, True), ('describe_dataset', {'start_date': '2026-11-01', 'end_date': '2026-11-30'}, True)] Даты в данных за периоды A (2026-09-01 – 2026-09-30) · B (2026-11-01 – 2026-11-30)

Facebook · вклад в изменение ROAS — -0.26 · ROAS A — 2.71× · ROAS B — 1.93×

Email · вклад в изменение ROAS — -0.08 · ROAS A — 9.54× · ROAS B — 8.19×

Google Ads · вклад в изменение ROAS — -0.03 · ROAS A — 3.58× · ROAS B — 3.86×

Отрицательный вклад снижает общий ROAS. Сравните долю расходов и ROAS группы.
```

**pytest**

```text
312 passed, 1 skipped in 17.60s
```
