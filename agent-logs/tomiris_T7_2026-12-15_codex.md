# T7 — Ranking language and Gemini error handling
- Member: Tomiris
- Tool: Codex
- Date: 2026-12-15
- Goal: Reproduce the worst-CPA issue, clarify ranking directions and limit retries.
- Result: Live checks on synthetic data and offline tests passed. Local changes only.

## Copied conversation and terminal excerpts

**User**

Одобряю T7, бро, делай дальше

**Codex**

Начинаю T7. Сначала попробую воспроизвести ошибку с `worst CPA` на реальном Gemini и проверю, как SDK повторяет запросы. Затем внесу исправления в модуль агента и проверю их на русском и английском.

**Gemini before the prompt change, synthetic demo data**

```text
Which campaign has the worst CPA? clarification [('describe_dataset', {})] Which dates or periods should I compare?
```

**Codex**

Воспроизвёл ошибку на реальном Gemini. На вопрос `Which campaign has the worst CPA?` агент вызвал сводку и попросил даты. Уточню в инструкции разницу между рейтингом в текущей выборке и изменением за два периода. Для временных сбоев настрою один повтор через SDK, а при исчерпанной квоте сразу покажу причину.

**Gemini after the prompt change, synthetic demo data**

```text
У какой кампании худший CPA? ok [('rank_by_metric', {'top_n': 1, 'ascending': False, 'group_by': 'campaign', 'metric': 'cpa'})] Максимум · Brand Awareness · CPA — 158.75

Чтобы оценить эффективность привлечения, сравните стоимость клика и конверсию.
```

```text
Which campaign has the best CPA? ok [('rank_by_metric', {'metric': 'cpa', 'ascending': True, 'top_n': 1, 'group_by': 'campaign'})] Minimum · Newsletter · CPA — 8.17

Compare click costs and conversion rates to assess acquisition efficiency.
```

```text
Which campaign has the lowest CPA? ok [('rank_by_metric', {'group_by': 'campaign', 'top_n': 1, 'ascending': True, 'metric': 'cpa'})] Minimum · Newsletter · CPA — 8.17

Compare click costs and conversion rates to assess acquisition efficiency.
Почему CPA ухудшился? clarification [('describe_dataset', {})] Какие даты или периоды сравнить?
```

**Gemini with the updated client, synthetic demo data**

```text
Which campaign has the worst CPA? ok [('rank_by_metric', {'metric': 'cpa', 'top_n': 1, 'ascending': False, 'group_by': 'campaign'})] Maximum · Brand Awareness · CPA — 158.75

Compare click costs and conversion rates to assess acquisition efficiency.
У какого канала худший ROAS? ok [('rank_by_metric', {'top_n': 1, 'metric': 'roas', 'ascending': True, 'group_by': 'channel'})] Минимум · TikTok · ROAS — 0.98×

ROAS показывает выручку на единицу расходов. Перед изменением бюджета проверьте маржу.
Which campaign has the highest CPA? ok [('rank_by_metric', {'top_n': 1, 'group_by': 'campaign', 'ascending': False, 'metric': 'cpa'})] Maximum · Brand Awareness · CPA — 158.75

Compare click costs and conversion rates to assess acquisition efficiency.
```

**Codex**

Проверки с имитацией ошибок прошли. После `503` SDK повторил запрос и получил ответ, а после двух `504` остановился. При `400`, `403` и `429` повторов не было. На вопрос «Почему CPA ухудшился?» Gemini по-прежнему запросила периоды — здесь они нужны для сравнения.

**pytest**

```text
336 passed, 1 skipped in 22.68s
```
