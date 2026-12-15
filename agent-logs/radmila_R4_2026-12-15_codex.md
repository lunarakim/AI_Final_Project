# R4 — Numerical checks and integration
- Member: Radmila
- Tool: Codex
- Date: 2026-12-15
- Selected verbatim excerpts from the conversation and terminal. Synthetic inputs only.
- Local testing before commit.

## Codex

> Подтверждаешь запуск R4?

## User

> да.

## Codex

> Начинаю R4. Проверю состояние ветки и запущу текущие тесты. Затем независимо пересчитаю показатели по исходным строкам и проверю, как аналитика и графики ведут себя на граничных примерах. Коммит и push оставлю до отдельного подтверждения.

## Terminal excerpts — baseline and numerical probes

    202 passed in 5.67s

    valid: True
     ad_spend_change    cpa_change  roas_change  roas_change_pct
       -5.551115e-17 -2.775558e-17 1.776357e-15     1.776357e-16
    channel  roas  rank
          B  10.0     1
          A  10.0     2

    Large count validation True
    Impression totals: -4611686018427387904 expected: 13835058055282163712
    Grouped: [-9223372036854775808, 4611686018427387904]

## Codex

> Исходные 202 теста прошли. Новая проверка выявила ошибку на обычных денежных суммах. Расходы `0,10 + 0,20` и `0,30` дали крошечное ложное изменение и поменяли местами каналы с одинаковым ROAS. Ещё два крайних случая — отрицательный итог при переполнении счётчика и бесконечность в данных для JSON. Добавлю тесты, которые воспроизводят эти ошибки до исправления.

## Terminal excerpts — first regression tests

    tests\test_compare.py:130: in test_same_money_split_across_rows_means_no_change
        assert change[f"{metric}_change"] == 0
    E   assert np.float64(-5.551115123125783e-17) == 0

    9 failed, 100 passed, 1 warning in 2.55s

## Codex — code excerpt

```python
def _decimal_amounts(values: pd.Series) -> pd.Series:
    """Keep fractions of a cent until after summing, e.g. 0.10 + 0.20 equals 0.30."""
    if not np.isfinite(values).all():
        raise ValueError(f"Use finite amounts in '{values.name}'.")
    return values.astype(str).map(Decimal)
```

## Terminal excerpts — extra comparison checks

    109 passed in 2.48s

    tests\test_compare.py:156: in test_decrease_after_large_totals_stays_negative
        assert row.impressions_change.iloc[0] == -(2**62)
    E   assert np.uint64(13835058055282163712) == -(2 ** 62)

    4 failed, 45 passed, 1 warning in 0.96s

## Codex — code excerpt

```python
            # A large count can be stored as unsigned. Subtract as Python integers
            # so a decrease cannot wrap around to a huge positive number.
            before, after = a[metric], b[metric]
            change = (after.astype(object) - before.astype(object)).infer_objects()
```

## Terminal excerpts — after corrections

    113 passed in 2.68s

    synthetic.csv zero-spend and empty filters passed

    synthetic.xlsx zero-spend and empty filters passed
    Missing revenue blocked before analytics

    CSV inf passes data validator: True
    Analytics guard: Use finite amounts in 'ad_spend'.
    []

## Codex

> CSV и Excel с одинаковыми строками дали одинаковые показатели в Streamlit. Фильтры с нулевыми расходами и пустой выборкой тоже прошли проверку. Нашёл проблему на стороне загрузки — валидатор Лунары пропускает `inf` в расходах. Твоя аналитика теперь отклоняет такое значение. Модуль Лунары не меняю, а в памятку добавлю пример для воспроизведения.

## Terminal excerpts — independent checks, examples and full pytest

    Seed 20261215: independent checks passed for 30 synthetic tables, 2400 rows

    1 items passed all tests:
      22 tests in __init__
    22 tests in 1 items.
    22 passed and 0 failed.
    Test passed.

    ........................................................................ [ 32%]
    ........................................................................ [ 64%]
    ........................................................................ [ 96%]
    ........                                                                 [100%]
    224 passed in 6.88s
