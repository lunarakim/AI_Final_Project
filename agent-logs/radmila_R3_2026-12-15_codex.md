# R3 — Plotly charts and Streamlit verification
- Member: Radmila
- Tool: Codex
- Date: 2026-12-15
- Selected conversation and terminal excerpts. The demo dataset is synthetic.
- Result at the end of testing: local changes only.

## User

> давай

## Codex

> Начинаю R3. Сверю функции графиков с контрактом и посмотрю, как Лунара вызывает их в Streamlit. Затем проверю цифры, пустые данные и отображение в Streamlit, не меняя `app.py`.

## Codex

> Подтверждаешь план R3? По AGENTS.md и docs/codex/RADMILA.md план нужно согласовать до кода. Реализую три функции Plotly из контракта для всех шести сценариев, проверю цифры, пустые данные и отображение в Streamlit. Подписи сделаю на английском под интерфейс Лунары. Коммит и push оставлю до отдельного подтверждения.

## User

> Да, продолжай R3

## Terminal excerpt

    174 passed in 3.93s

## Codex

> В интерфейсе Лунары уже есть выбор показателя и группировки. Поэтому одна функция построит и расходы по каналам, и ROAS по кампаниям, и сравнение конверсий. Для оценки эффективности добавлю в подсказки расходы, выручку и число конверсий, чтобы рядом с коэффициентом был виден масштаб кампании.

## Terminal excerpt

    Analytics stub: False / agent stub: True
    Exceptions: []
    Charts: 3

## Codex

> Streamlit распознал все три графика и переключился с заглушек на твою аналитику. При просмотре заметил, что последняя неделя демоданных содержит только один день. Отмечу неполные периоды на графике, чтобы короткую неделю не приняли за резкое падение выручки.

## Terminal excerpt

    .venv/Scripts/python -m pytest tests/test_charts.py -W error --tb=short
    ............................                                             [100%]
    28 passed in 1.31s

## Codex

> Все 28 новых тестов графиков прошли. Проверил и сами изображения. У группы с нулевой выручкой виден ROAS `0,00×`, а при нулевых расходах — `N/A`. Дальше проверю переключатели и фильтры в Streamlit и подготовлю интерактивный пример, который можно открыть без запуска Python.

## Terminal excerpts

    Streamlit: analytics enabled, demo overview with 3 figures, 14 weeks
    ['Monthly ad spend and revenue', 'ROAS by campaign', 'Weekly conversion rate']
    Streamlit: Email filter, 91 days and 451 conversions, one trend line
    Agent stub: True

    .venv/Scripts/python -m pytest --tb=short
    ........................................................................ [ 35%]
    ........................................................................ [ 71%]
    ..........................................................               [100%]
    202 passed in 10.92s

## Codex

> Весь проект прошёл 202 теста. В Streamlit я переключил недели на месяцы, выбрал сравнение кампаний и применил фильтр Email. Графики обновились, а сумма конверсий совпала с данными Лунары — 451. В отдельном HTML проверил отображение семи графиков. Сохраняю лог и сверяю изменения в Git.
