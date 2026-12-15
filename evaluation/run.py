"""Run from the repository root with python -m evaluation.run.

Use --check for input validation, --offline for rescoring, --fresh for a new
run. The default resumes interrupted runs, keeping errors as recorded outcomes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import re
from collections import Counter
from dataclasses import asdict
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

from agent.agent import AgentResponse, ask_agent
from agent.llm_client import LLMClient, LLMUnavailableError
from agent.tools import TOOL_SCHEMAS
from data.generate import generate_demo_dataset
from evaluation.metrics import score_response, summarize

_ROOT = Path(__file__).resolve().parent
_SYSTEMS = ("agent", "baseline")
_PROMPT = """Analyse the synthetic marketing CSV below without tools.
Answer in the language of the question. Use only the supplied data. Do not
infer causes. Ask for clarification if a metric or comparison period is unclear.
Return only a JSON object with status (ok, clarification, refusal) and answer
(a string with your answer, explanation and practical advice). Write facts as
one line per group, using CSV or KPI names, e.g. Group · roas — VALUE× · ctr — VALUE%.
Use decimal points, no thousands separators and ISO dates. Do not invent facts.
"""


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _save(path: Path, data) -> None:
    """An interrupted write must not corrupt a previous response."""
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    temp.replace(path)


def _load_inputs(root: Path) -> tuple[list[dict], dict]:
    paths = [root / name for name in ("questions.json", "reference_answers.json")]
    missing = [p.name for p in paths if not p.is_file()]
    if missing:
        raise ValueError("Нужны согласованные файлы Лунары в evaluation/: " + ", ".join(missing))
    questions, refs = map(_read, paths)
    if not isinstance(questions, list) or len(questions) != 30 or not isinstance(refs, dict):
        raise ValueError("Ожидаются список из 30 вопросов и словарь эталонов.")
    names = {schema["name"] for schema in TOOL_SCHEMAS}
    seen = set()
    for q in questions:
        if not isinstance(q, dict) or not all(isinstance(q.get(k), str) and q[k].strip()
                                              for k in ("id", "lang", "question", "category")):
            raise ValueError("Проверьте id, lang, question и category каждого вопроса.")
        key = q["id"]
        if key in seen or key not in refs or not isinstance(refs[key], dict):
            raise ValueError(f"Повторный id или нет эталона для {key}.")
        seen.add(key)
        ref = refs[key]
        tools, values = ref.get("expected_tools"), ref.get("expected_values")
        if (ref.get("expected_status") not in ("ok", "clarification", "refusal")
                or not isinstance(tools, list) or not all(isinstance(t, str) and t in names for t in tools)
                or not isinstance(values, dict) or not all(
                    k.strip() and type(v) in (float, int) and math.isfinite(v) for k, v in values.items())):
            raise ValueError(f"Проверьте статус, инструменты и числовые эталоны для {key}.")
    if seen != set(refs) or Counter(q["lang"] for q in questions) != {"en": 20, "ru": 10}:
        raise ValueError("Сверьте идентификаторы эталонов и языки вопросов (20 en, 10 ru).")
    return questions, refs


def _baseline(client: LLMClient, question: str, csv: str) -> dict:
    """Send the same rows as text, with no declarations, tools or reference answers."""
    raw = client.generate(f"{_PROMPT}\nCSV:\n{csv}\nQuestion: {question}")
    try:
        obj = json.loads(raw.strip().removeprefix("```json").removesuffix("```"))
        if (not isinstance(obj, dict) or obj.get("status") not in ("ok", "clarification", "refusal")
                or not isinstance(obj.get("answer"), str) or not obj["answer"].strip()):
            raise ValueError
        return asdict(AgentResponse(obj["answer"], obj["status"]))
    except ValueError:
        return {**asdict(AgentResponse("Некорректный формат ответа Gemini.", "error")), "raw": raw}


def _fingerprint(questions, csv, model):
    """Invalidate stale answers when model, inputs or generating code change."""
    digest = hashlib.sha256()
    for value in (questions, csv, model, version("google-genai"), _PROMPT):
        digest.update(json.dumps(value, sort_keys=True).encode())
    for folder in ("agent", "analytics", "data"):
        for path in sorted((_ROOT.parent / folder).glob("*.py")):
            digest.update(path.read_bytes())
    return digest.hexdigest()[:20]


def _cached_folder(cache: Path, run: str) -> Path:
    """Only accept locally generated run identifiers in cached pointers."""
    if not isinstance(run, str) or not re.fullmatch(r"[a-f0-9]{20}(-[0-9]{20})?", run):
        raise ValueError("Неверный идентификатор запуска в кеше.")
    folder = cache / run
    if folder.resolve().parent != cache.resolve():
        raise ValueError("Папка запуска должна находиться в кеше.")
    return folder


def _report(folder: Path, records: list[dict], refs: dict) -> dict:
    report = {}
    for system in _SYSTEMS:
        cases = [r for r in records if r["system"] == system]
        review_file = folder / f"{system}_review.json"
        if not review_file.exists():
            _save(review_file, {
                "rubric": "Два эксперта независимо оценивают корректность, полноту, ясность и "
                          "обоснованность ответа от 1 (плохо) до 5 (отлично). Пусто = не оценено.",
                "cases": [{"id": r["id"], "question": r["question"], "answer": r["response"]["answer"],
                           "reviewer_1": None, "reviewer_2": None, "notes": ""} for r in cases],
            })
        ratings = _read(review_file)["cases"]
        if [r["id"] for r in ratings] != [r["id"] for r in cases]:
            raise ValueError("Проверьте идентификаторы и порядок строк в форме оценок.")
        scores = {r["id"]: score_response(r["response"], refs[r["id"]], baseline=system == "baseline")
                  for r in cases}
        report[system] = summarize(list(scores.values()), ratings)
        report[system]["errors"] = [r["id"] for r in cases if r["response"]["status"] == "error"]
        report[system]["cases"] = scores
    _save(folder / "metrics.json", report)
    return report


def _run(root: Path, *, check=False, offline=False, fresh=False) -> Path | None:
    questions, refs = _load_inputs(root)
    if check:
        return None
    cache = root / "cache"
    if offline:
        if not (cache / "latest.json").exists():
            raise ValueError("Нет завершённого запуска для пересчёта.")
        folder = _cached_folder(cache, _read(cache / "latest.json")["run"])
        manifest = _read(folder / "manifest.json")
        if manifest["questions"] != questions:
            raise ValueError("Вопросы изменились. Нужен новый запуск.")
        records = _read(folder / "responses.json")
    else:
        df = generate_demo_dataset(seed=42)
        csv = df.to_csv(index=False, date_format="%Y-%m-%d", lineterminator="\n")
        client = LLMClient()
        fingerprint = _fingerprint(questions, csv, client.model)
        run = fingerprint
        pointer = cache / f"{fingerprint}.json"
        if fresh:
            run += "-" + datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
        elif pointer.exists():
            run = _read(pointer)["run"]
        folder = _cached_folder(cache, run)
        if not run.startswith(fingerprint):
            raise ValueError("Кеш относится к другому запуску.")
        folder.mkdir(parents=True, exist_ok=True)
        _save(pointer, {"run": run})
        if not (folder / "manifest.json").exists():
            _save(folder / "manifest.json", {
                "questions": questions, "model": client.model, "fingerprint": fingerprint,
                "seed": 42, "synthetic": True, "rows": len(df), "python": platform.python_version(),
                "google-genai": version("google-genai"), "created": datetime.now(timezone.utc).isoformat(),
            })
        records = []
        for i, q in enumerate(questions, 1):
            for system in _SYSTEMS:
                path = folder / f"{i:02d}_{system}.json"
                if not path.exists():
                    try:
                        response = (asdict(ask_agent(q["question"], df)) if system == "agent"
                                    else _baseline(client, q["question"], csv))
                    except LLMUnavailableError as exc:
                        response = asdict(AgentResponse(str(exc), "error"))
                    except Exception:
                        response = asdict(AgentResponse("Запрос не выполнен.", "error"))
                    _save(path, {"id": q["id"], "question": q["question"], "system": system,
                                 "response": response})
                records.append(_read(path))
                print(i, system, records[-1]["response"]["status"], flush=True)
        _save(folder / "responses.json", records)
        _save(cache / "latest.json", {"run": run})
    expected = [(q["id"], system, q["question"]) for q in questions for system in _SYSTEMS]
    if [(r["id"], r["system"], r["question"]) for r in records] != expected:
        raise ValueError("Сохранённые ответы не соответствуют вопросам.")
    _save(folder / "references.json", refs)
    _report(folder, records, refs)
    return folder


def _main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--check", action="store_true", help="Validate inputs without Gemini.")
    modes.add_argument("--offline", action="store_true", help="Rescore the last complete run without Gemini.")
    modes.add_argument("--fresh", action="store_true", help="Start a new live run and preserve earlier results.")
    try:
        folder = _run(_ROOT, **vars(parser.parse_args()))
    except (ValueError, OSError, LLMUnavailableError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    if folder:
        print(f"Результаты: {folder}")
        for system, report in _read(folder / "metrics.json").items():
            print(system, {k: v for k, v in report.items() if k != "cases"})
    else:
        print("Входные файлы проверены.")


if __name__ == "__main__":
    _main()
