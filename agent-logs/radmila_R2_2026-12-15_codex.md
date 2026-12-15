# R2 — Comparisons, trends and recommendations
- Member: Radmila
- Tool: Codex
- Date: 2026-12-15
- Selected verbatim conversation and terminal excerpts. Synthetic dataset from commit da1a791.
- Local session, no commit or merge.

## User

> давай

## Codex

> Начинаю R2. Сначала проверю, что изменилось в `main`, и сверю с контрактом правила сравнения кампаний, расчёта трендов и рекомендаций. R3, коммит и push в эту сессию не входят.

## Codex

> Подтверждаешь план R2? В AGENTS.md и docs/codex/RADMILA.md команда просит согласовать план до кода. Сделаю рейтинги, сравнение двух периодов, тренды и вклад в изменение ROAS, рекомендации и тесты. Контракт не задаёт пороги. Предлагаю отмечать CPA более чем на 25% выше и ROAS более чем на 25% ниже общих показателей платных кампаний. Расходы без конверсий и ROAS ниже 1 покажу отдельно. Это будут подсказки для проверки.

## User

> Да, продолжай с этими порогами

## Codex

> В `main` пока нет общей схемы, зато в ветке Лунары уже есть синтетический набор из 1 167 строк. Проверю на нём R2 без изменения её файлов. Отдельно разберу пример из тестов команды, где Email принёс 150 выручки при нулевых расходах. Его ROAS не определён, но выручка входит в общий результат.

## Terminal excerpt

    .venv/Scripts/python -m pytest -W error
    .............................................................            [100%]
    61 passed in 0.41s

## Terminal excerpt

    .venv/Scripts/python -m pytest -k decimal_rounding -W error --tb=short
    FF                                                                       [100%]

    FAILED tests/test_recommendations.py::test_decimal_rounding_at_thresholds[1.1-1.65-2.75]
    FAILED tests/test_recommendations.py::test_decimal_rounding_at_thresholds[1.64-2.46-4.1]
    2 failed, 61 deselected in 0.15s

## Codex

> Нашёл ошибку в первой версии рекомендаций. При расходах 1,10 и выручке 1,65 Python получил ROAS `1.4999999999999998` вместо `1.5`. Из-за этого сработало лишнее предупреждение. Два новых теста воспроизвели ошибку для ROAS и CPA. Исправлю сравнение с порогом и сохраню этот случай в логе для защиты.

## Codex — code excerpt

```python
def _below(value: float, limit: float) -> bool:
    """Ignore tiny floating-point errors at an exact threshold (e.g. 1.65 / 1.10)."""
    return value < limit and not isclose(value, limit, rel_tol=1e-12)
```

## Terminal excerpt

    ..                                                                       [100%]
    2 passed, 61 deselected in 0.05s
    ...............................................................          [100%]
    63 passed in 0.37s

## Terminal excerpt

    Independent CSV check passed for 5 channels. Total ROAS change: -0.356235
    Paid benchmarks: 31.102991 2.461239
    Independent Decimal check passed for 6 campaigns, 3 flags

## Codex

> После исправления оба теста на границе 25% прошли. Всего прошли 63 теста. Дополнительно я проверил все шесть кампаний независимым расчётом с `Decimal`. Он подтвердил три предупреждения — два для Brand Awareness и одно для New Collection. Сохраняю лог R2 и проверяю список файлов.


## R2 follow-up — shared schema integration

### Codex

> Обновлю `radmila/analytics` из `main`, подключу общую схему в R1 и R2 и запущу тесты всего проекта. Перед коммитом покажу изменения и результаты. Саму ветку `main` не трону.

### Terminal excerpts

    Validated rows, warnings: 1167 0 ROAS: 2.461239
    Grouping checks: ['channel', 'campaign', 'date', 'week', 'month']
    ROAS change: -0.356235 Recommendations: 3

    [radmila/analytics 03340bb] Merge origin/main into radmila/analytics for the shared data schema

    ........................................................................ [ 41%]
    ........................................................................ [ 82%]
    ..............................                                           [100%]
    174 passed in 4.04s
