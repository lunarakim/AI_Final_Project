# R1 — KPI calculations
- Member: Radmila
- Tool: Codex
- Date: 2026-12-15
- Selected verbatim excerpts, personal details omitted

## User

> Сначала суммируй исходные показатели, затем вычисляй коэффициенты. Не используй простое среднее процентов отдельных строк.
>
> Обработай деление на ноль и отсутствующие данные.
>
> Не подменяй отсутствующие показатели выдуманными числами.

## Codex

> Подтверждаешь план R1? В AGENTS.md и docs/codex/RADMILA.md команда просит согласовать план до кода. По CONTRACT.md реализую calculate_kpis и kpis_by в analytics/kpi.py, CTR и CVR верну долями, ROI оставлю только в пояснении. Проверю суммы, группировки, пропуски и нули в tests/test_kpi.py, затем запущу pytest. Коммит и push останутся на отдельное подтверждение.

## User

> Да, продолжай R1 по контракту

## Terminal excerpt

    .venv/Scripts/python -m pytest; git status -sb
    ...............                                                          [100%]
    15 passed in 0.14s
    ## radmila/analytics
    ?? analytics/kpi.py
    ?? tests/test_kpi.py

## Codex

> Все 15 тестов прошли с первого запуска. Отдельно проверил важный случай для Email. При нулевых расходах и пяти конверсиях CPA равен нулю, а ROAS вычислить нельзя. Сохраню фрагмент сессии с реальным выводом pytest и проверю итоговый статус Git.
