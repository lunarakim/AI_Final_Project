# T5 — Evaluation runner and baseline
- Member: Tomiris
- Tool: Codex
- Date: 2026-12-15
- Goal: Implement offline scoring, paired evaluation, caching and human review.
- Result: Offline tests passed. No live T5 evaluation. Awaiting questions and references.

## Copied conversation excerpts and terminal output

**Codex**

Одобряешь план T5? Реализую запуск агента и Gemini без инструментов на одинаковых вопросах, сохранение ответов и ошибок, автоматические метрики и форму для двух независимых оценок. Проверю код через pytest без сети. Полный прогон на 30 вопросах проведу, когда появятся оба файла Лунары. AGENTS.md и TOMIRIS.md требуют согласовать план до написания кода.

**User**

Одобряю T5

**Codex**

План T5 согласован. Сделаю так, чтобы при отсутствии файлов Лунары программа останавливалась до первого платного запроса. Для проверки самого механизма использую тестовые примеры без сети. В итоговую оценку проекта они не попадут.

**Input validation**

```text
usage: run.py [-h] [--check | --offline | --fresh]
run.py: error: Нужны согласованные файлы Лунары в evaluation/: questions.json, reference_answers.json
```

**Codex**

Все 53 теста в `tests/test_agent.py` прошли. В том числе проверил остановку и продолжение запуска, сохранение ошибок и пересчёт без ключа. На GitHub двух файлов Лунары всё ещё нет. Добавлю в отчёт общую для обеих систем проверку чисел по эталону, чтобы её можно было отличить от проверки агента по результатам его инструментов.

**pytest**

```text
322 passed, 1 skipped in 14.05s
```
