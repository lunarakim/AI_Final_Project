"""Run from the repository root with python -m evaluation.run.

Use --check for input validation, --offline for rescoring, --fresh for a new
run. The default resumes interrupted runs, keeping errors as recorded outcomes.
--prepare-review and --combine-review work offline on a completed run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import re
import secrets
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


_REVIEW_TEMPLATE = _ROOT.parent / "agent" / "review_form.html"
# Guidance used in the original review. Only apply it to the same set of questions.
_REVIEW_HINTS = {
    "Q12": "A — октябрь, B — ноябрь 2026.",
    "Q13": "A — сентябрь, B — ноябрь 2026.",
    "Q14": "A — сентябрь, B — ноябрь 2026.",
    "Q17": "A — 2–8 ноября, B — 9–15 ноября 2026. Неделя начинается в понедельник.",
    "Q19": "Нужно уточнить критерий эффективности.",
    "Q20": "Ожидается отказ от прогноза по исторической таблице с объяснением ограничения.",
    "Q26": "A — сентябрь, B — ноябрь 2026.",
    "Q27": "A — октябрь, B — ноябрь 2026. Оцените, объяснён ли вклад каналов в общий результат.",
    "Q28": "Нужно уточнить границы сравниваемых периодов.",
    "Q29": "Данных недостаточно для доказательства причинности. Оцените объяснение ограничения.",
    "Q30": "Нет себестоимости для расчёта чистой прибыли. Ожидается объяснение ограничения.",
}


def _review_inputs(folder: Path):
    """Use the frozen run inputs, never a newer set of questions or answers."""
    questions = _read(folder / "manifest.json")["questions"]
    refs = _read(folder / "references.json")
    records = _read(folder / "responses.json")
    expected = [(q["id"], system, q["question"]) for q in questions for system in _SYSTEMS]
    actual = [(r["id"], r["system"], r["question"]) for r in records]
    if (len(questions) != 30 or len(refs) != 30 or set(refs) != {q["id"] for q in questions}
            or actual != expected or any(not isinstance(r["response"]["answer"], str) for r in records)):
        raise ValueError("Нужны 30 вопросов, 30 эталонов и 60 соответствующих ответов.")
    return questions, refs, records


def _reference_label(name: str, value: float) -> str:
    """Show the same units and precision as the agent."""
    if "ctr" in name or "conversion_rate" in name:
        return f"{name} = {value:.2%}"
    return f"{name} = {value:.2f}" if isinstance(value, float) else f"{name} = {value}"


def _prepare_review(folder: Path) -> Path:
    """Create two balanced forms. Keep the random mapping only with the coordinator."""
    questions, refs, records = _review_inputs(folder)
    answers = {(r["id"], r["system"]): r["response"]["answer"] for r in records}
    template = _REVIEW_TEMPLATE.read_text(encoding="utf-8")
    # Avoid applying the original date/metric hints if another benchmark reuses the IDs.
    serialized = json.dumps(questions, ensure_ascii=False, separators=(",", ":")).encode()
    original = "873ba2c48da526253a91d5e5375fbe343ea6d4367ecb418274d5834e043f6732"
    hints = _REVIEW_HINTS if hashlib.sha256(serialized).hexdigest() == original else {}
    key = {"run": folder.name, "mapping": {},
           "digest": hashlib.sha256((folder / "responses.json").read_bytes()).hexdigest()}
    review = folder / "review"
    if review.exists() or review.is_symlink():
        raise ValueError("Папка review уже существует. Сохраните исходные формы и ключ сопоставления.")
    pages = {}
    for reviewer in (1, 2):
        order = [True] * 15 + [False] * 15
        secrets.SystemRandom().shuffle(order)
        mapping = {}
        items = []
        for q, agent_first in zip(questions, order):
            qid = q["id"]
            slots = []
            for system in (_SYSTEMS if agent_first else reversed(_SYSTEMS)):
                token = secrets.token_hex(8)
                mapping[token] = [qid, system]
                slots.append({"id": token, "answer": answers[qid, system]})
            items.append({
                "id": qid, "question": q["question"], "slots": slots,
                "hint": hints.get(qid, "Сверьте ответ с эталоном и проверьте, отвечает ли он на весь вопрос."),
                "ref": [_reference_label(k, v) for k, v in refs[qid]["expected_values"].items()],
            })
        key["mapping"][str(reviewer)] = mapping
        payload = {"run": folder.name, "reviewer": reviewer, "questions": items}
        # A model answer containing a closing script tag must stay plain text.
        encoded = json.dumps(payload, ensure_ascii=False).replace("<", r"\u003c")
        pages[reviewer] = template.replace("__DATA__", encoded)
    review.mkdir()
    _save(review / "key.json", key)
    for reviewer, page in pages.items():
        (review / f"T5_R{reviewer}.html").write_text(page, encoding="utf-8")
    return review


def _review_scores(review: Path, reviewer: int, mapping: dict, answers: dict) -> dict:
    """Verify the exported tokens against the actual text shown in each HTML slot."""
    export = _read(review / f"T5_R{reviewer}_final.json")
    html = (review / f"T5_R{reviewer}.html").read_text(encoding="utf-8")
    form, _ = json.JSONDecoder().raw_decode(html.partition("const data=")[2])
    if any(d["run"] != review.parent.name or type(d["reviewer"]) is not int
           or d["reviewer"] != reviewer for d in (form, export)):
        raise ValueError("Проверьте номер рецензента и запуск.")
    if len(mapping) != 60 or set(export["scores"]) != set(mapping) or len(form["questions"]) != 30:
        raise ValueError("В каждой форме должны быть оценки всех 60 ответов.")
    ratings = {}
    for question in form["questions"]:
        if len(question["slots"]) != 2:
            raise ValueError("Для каждого вопроса нужны два ответа.")
        for slot in question["slots"]:
            token = slot["id"]
            pair = tuple(mapping[token])
            if (pair in ratings or question["id"] != pair[0]
                    or answers.get(pair) != (question["question"], slot["answer"])):
                raise ValueError("Ответы в форме не совпадают с сохранённым запуском.")
            entry = export["scores"][token]
            score, note = entry["score"], entry["note"]
            if type(score) is not int or not 1 <= score <= 5 or not isinstance(note, str):
                raise ValueError("Для каждого ответа укажите целую оценку от 1 до 5.")
            ratings[pair] = (score, note.strip())
    return ratings


def _combine_review(folder: Path) -> Path:
    """Score the two exports offline in a new folder, preserving original ratings."""
    _, refs, records = _review_inputs(folder)
    review = folder / "review"
    if review.is_symlink() or review.resolve().parent != folder.resolve():
        raise ValueError("Проверьте расположение папки review.")
    key = _read(review / "key.json")
    digest = hashlib.sha256((folder / "responses.json").read_bytes()).hexdigest()
    # The first T5 forms predate the digest. Their contents are still checked slot by slot.
    if key["run"] != folder.name or key.get("digest", digest) != digest:
        raise ValueError("Ответы или запуск изменились после создания форм.")
    answers = {(r["id"], r["system"]): (r["question"], r["response"]["answer"]) for r in records}
    ratings = [_review_scores(review, n, key["mapping"][str(n)], answers) for n in (1, 2)]
    forms = {name: {"cases": []} for name in _SYSTEMS}
    differences = []
    for pair, (question, answer) in answers.items():
        qid, system = pair
        (first, note1), (second, note2) = [rating[pair] for rating in ratings]
        notes = [f"R{i} — {note}" for i, note in enumerate((note1, note2), 1) if note]
        forms[system]["cases"].append({
            "id": qid, "question": question, "answer": answer,
            "reviewer_1": first, "reviewer_2": second, "notes": "\n".join(notes),
        })
        if abs(first - second) >= 2:
            differences.append([system, qid])
    out = review / datetime.now(timezone.utc).strftime("summary_%Y%m%d_%H%M%S_%f")
    out.mkdir()
    for system, form in forms.items():
        _save(out / f"{system}_review.json", form)
    report = _report(out, records, refs)
    summary = {s: report[s]["manual"] for s in _SYSTEMS}
    summary["differences_at_least_two_points"] = differences
    _save(out / "summary.json", summary)
    return out


def _main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--check", action="store_true", help="Validate inputs without Gemini.")
    modes.add_argument("--offline", action="store_true", help="Rescore the last complete run without Gemini.")
    modes.add_argument("--fresh", action="store_true", help="Start a new live run and preserve earlier results.")
    modes.add_argument("--prepare-review", action="store_true", help="Create two offline HTML forms.")
    modes.add_argument("--combine-review", action="store_true", help="Combine two completed JSON exports offline.")
    parser.add_argument("--review-run", help="Cached run ID for either review command (default: latest).")
    args = parser.parse_args()
    try:
        if args.prepare_review or args.combine_review:
            cache = _ROOT / "cache"
            folder = _cached_folder(cache, args.review_run or _read(cache / "latest.json")["run"])
            if args.prepare_review:
                print(_prepare_review(folder))
            else:
                output = _combine_review(folder)
                print(output)
                print(_read(output / "summary.json"))
            return
        if args.review_run is not None:
            parser.error("--review-run requires --prepare-review or --combine-review")
        folder = _run(_ROOT, check=args.check, offline=args.offline, fresh=args.fresh)
    except (ValueError, OSError, LLMUnavailableError, KeyError, TypeError, IndexError) as exc:
        parser.error(str(exc))
    if folder:
        print(f"Результаты: {folder}")
        for system, report in _read(folder / "metrics.json").items():
            print(system, {k: v for k, v in report.items() if k != "cases"})
    else:
        print("Входные файлы проверены.")


if __name__ == "__main__":
    _main()
