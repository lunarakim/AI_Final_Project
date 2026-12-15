# T2 — Gemini tool declarations and dispatcher
- Member: Tomiris
- Tool: Codex
- Date: 2026-12-15
- Goal: Validate and route tool requests offline.
- Result: 177 tests passed locally. Analytics mocked in tests. No live Gemini call.

## Copied conversation excerpts and pytest output

**User**

Бро, делай дальше

**Codex**

Одобряешь план T2? В agent/tools.py опишу 8 инструментов для Gemini, разрешу вызов только этих функций, добавлю проверку аргументов, фильтры и преобразование результатов в JSON. В tests/test_tools.py проверю ошибки, пустые данные и вызовы функций без сети. Запущу pytest и сохраню журнал. AGENTS.md и TOMIRIS.md требуют согласовать план перед кодом.

**User**

Одобряю T2

**Codex**

В твоей ветке уже есть фильтры и сводка Лунары. Модули Радмилы пока доступны в её ветке. Я сверил с ними аргументы и сделаю так, чтобы до интеграции недоступные инструменты возвращали понятную ошибку. Подменять расчёты буду только в тестах.

**pytest**

```text
176 passed in 16.93s
```

**Codex**

Первый прогон прошёл — 176 тестов, включая 42 новых. SDK принял все восемь описаний локально. Заметил, что при ошибке в названии метрики клиент тоже советует проверить формат даты. Исправлю подсказки и добавлю тест на этот случай.

**pytest**

```text
177 passed in 13.44s
```
