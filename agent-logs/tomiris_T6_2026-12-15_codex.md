# T6 — Agent documentation and defence
- Member: Tomiris
- Tool: Codex
- Date: 2026-12-15
- Goal: Document the agent and prepare a Russian-language defence guide.
- Result: Local documentation and offline checks. The 30-question evaluation remains pending.

## Copied conversation and terminal excerpts

**User**

Подтверждаю commit и push T5, делай дальше

**Git**

```text
[tomiris/agent fe0b89c] T5: add paired agent and Gemini baseline evaluation with offline scoring
 4 files changed, 569 insertions(+)
```

**Codex**

Одобряешь план T6 и два новых файла в твоей папке agent/? В README.md опишу архитектуру, запуск и оценку, в DEFENSE_RU.md подготовлю речь, разбор функций и вопросы преподавателя с ответами. Сверю материалы с кодом и сохраню журнал T6. AGENTS.md требует согласовать план, а новые файлы не перечислены в TOMIRIS.md. Общие документы не трону.

**User**

Одобряю T6 и оба файла в agent/

**Codex**

В памятке для защиты разберу реальный вопрос про ROAS по шагам — от выбора функции до вывода числа. Отдельно покажу, как объяснить преподавателю разницу между успешным вызовом Gemini, пройденными тестами и оценкой качества на 30 вопросах.

**PowerShell**

```text
Links checked: 30
```

**Codex**

Проверил 30 локальных ссылок, оба JSON-примера и названия функций в памятке. Два демонстрационных теста прошли без сети. В памятке отдельно объяснил, почему на маленькой тестовой таблице лидирует Google Ads, а на полном синтетическом наборе — Email.

**pytest**

```text
322 passed, 1 skipped in 13.10s
```
