"""Offline checks for the Gemini client. Never use local credentials."""

from __future__ import annotations

import json
from unittest.mock import Mock

import pytest
from google.genai import errors, types
from google.genai.client import Client as SDKClient

from agent import agent, llm_client
from agent.agent import ask_agent
from agent.llm_client import LLMClient, LLMUnavailableError, httpx
from evaluation import metrics, run


@pytest.fixture(autouse=True)
def sdk(monkeypatch, tmp_path):
    for name in ("GEMINI_API_KEY", "GEMINI_MODEL", "GOOGLE_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(llm_client, "_ENV_FILE", tmp_path / ".env")
    factory = Mock()
    monkeypatch.setattr(llm_client.genai, "Client", factory)
    return factory


def test_settings_priority(sdk, monkeypatch):
    llm_client._ENV_FILE.write_text("GEMINI_API_KEY=file\nGEMINI_MODEL=file-model\n")
    assert LLMClient().model == "file-model"
    assert sdk.call_args.kwargs["api_key"] == "file"
    monkeypatch.setenv("GEMINI_API_KEY", "environment")
    monkeypatch.setenv("GEMINI_MODEL", "env-model")
    assert LLMClient().model == "env-model"
    assert sdk.call_args.kwargs["api_key"] == "environment"
    assert LLMClient("explicit", "chosen").model == "chosen"
    assert sdk.call_args.kwargs["api_key"] == "explicit"


@pytest.mark.parametrize("key", [None, "", "  ", 123])
def test_missing_or_invalid_key(sdk, key):
    with pytest.raises(LLMUnavailableError, match="GEMINI_API_KEY"):
        LLMClient(key)
    sdk.assert_not_called()


def test_blank_model(sdk):
    with pytest.raises(LLMUnavailableError, match="GEMINI_MODEL"):
        LLMClient("test", " ")
    sdk.assert_not_called()


def test_generate(sdk):
    request = sdk.return_value.models.generate_content
    request.return_value.text = " OK "
    assert LLMClient("test").generate("ping") == "OK"
    request.assert_called_once_with(model="gemini-3.1-flash-lite", contents="ping")


@pytest.mark.parametrize("prompt", ["", " ", None, 42])
def test_invalid_prompt(sdk, prompt):
    with pytest.raises(LLMUnavailableError, match="Введите"):
        LLMClient("test").generate(prompt)
    sdk.return_value.models.generate_content.assert_not_called()


@pytest.mark.parametrize("reply", [None, "", " "])
def test_empty_reply(sdk, reply):
    sdk.return_value.models.generate_content.return_value.text = reply
    with pytest.raises(LLMUnavailableError, match="не вернул"):
        LLMClient("test").generate("ping")


@pytest.mark.parametrize("code, expected", [
    (400, "ключ"), (401, "доступа"), (403, "доступа"),
    (404, "GEMINI_MODEL"), (429, "лимит"), (503, "позже"), (504, "вовремя"),
])
def test_api_error(sdk, code, expected):
    details = {"error": {"message": "private", "details": [{"reason": "API_KEY_INVALID"}]}}
    sdk.return_value.models.generate_content.side_effect = errors.APIError(code, details)
    with pytest.raises(LLMUnavailableError, match=expected) as caught:
        LLMClient("test").generate("ping")
    assert "private" not in str(caught.value)


@pytest.mark.parametrize("error, expected", [
    (httpx.ReadTimeout("private"), "вовремя"),
    (httpx.ConnectError("private"), "интернет"),
    (ValueError("private"), "настройки"),
])
def test_connection_error(sdk, error, expected):
    sdk.return_value.models.generate_content.side_effect = error
    with pytest.raises(LLMUnavailableError, match=expected) as caught:
        LLMClient("test").generate("ping")
    assert "private" not in str(caught.value)


@pytest.mark.parametrize("code, english, russian", [
    (403, "access denied", "Нет доступа"),
    (404, "GEMINI_MODEL", "GEMINI_MODEL"),
    (429, "quota", "лимит"),
    (503, "service error", "сервиса"),
    (504, "timed out", "вовремя"),
])
def test_agent_translates_provider_errors(code, english, russian, sdk, sample_df, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    sdk.return_value.models.generate_content.side_effect = errors.APIError(
        code, {"error": {"message": "private"}}
    )
    for question, expected in [("Which campaign?", english), ("Какая кампания?", russian)]:
        reply = ask_agent(question, sample_df)
        assert reply.status == "error" and expected in reply.answer
        assert "private" not in reply.answer


@pytest.mark.parametrize("codes, status", [
    ([503, 200], "clarification"), ([504, 504], "error"),
    ([429], "error"), ([403], "error"), ([400], "error"),
])
def test_bounded_sdk_retries_without_network(codes, status, sdk, sample_df, monkeypatch):
    """Run the installed SDK against an in-memory transport, never an API endpoint."""
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    seen = []

    def respond(request):
        code = codes[len(seen)]
        seen.append(code)
        if code != 200:
            return httpx.Response(code, json={"error": {"code": code, "message": "private"}})
        text = json.dumps({"status": "clarification", "reason": "metric"})
        return httpx.Response(200, json={"candidates": [
            {"content": {"role": "model", "parts": [{"text": text}]}}
        ]})

    def offline_client(**kwargs):
        options = kwargs["http_options"]
        options.client_args = {"transport": httpx.MockTransport(respond), "trust_env": False}
        return SDKClient(**kwargs)

    sdk.side_effect = offline_client
    reply = ask_agent("Which campaign is best?", sample_df)
    assert seen == codes
    assert reply.status == status and "private" not in reply.answer


def _calls(*requests):
    return types.Content(role="model", parts=[
        types.Part(function_call=types.FunctionCall(id=str(i), name=name, args=args))
        for i, (name, args) in enumerate(requests)
    ])


def _answer(**plan):
    return types.Content(role="model", parts=[types.Part(text=json.dumps(plan))])


@pytest.fixture
def turn(monkeypatch):
    factory = Mock()
    monkeypatch.setattr(agent, "LLMClient", factory)
    return factory.return_value._agent_turn


def test_sdk_config_and_signature(sdk, sample_df, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    request = sdk.return_value.models.generate_content
    first = _calls(("describe_dataset", {}))
    first.parts[0].thought_signature = b"signature"
    final = _answer(status="ok", facts=[{"call": 0, "fields": ["rows", "clicks"]}])
    request.side_effect = [types.GenerateContentResponse(candidates=[types.Candidate(content=t)])
                           for t in (first, final)]
    response = ask_agent("How many clicks?", sample_df)
    assert response.status == "ok" and "295" in response.answer
    cfg = request.call_args.kwargs["config"]
    assert cfg.automatic_function_calling.disable
    assert cfg.http_options.timeout == 120_000
    assert len(cfg.tools[0].function_declarations) == 8
    assert request.call_args.kwargs["contents"][1].parts[0].thought_signature == b"signature"
    assert "signature" not in json.dumps(response.tool_calls)


def test_multi_round_ranking(turn, sample_df, monkeypatch):
    rank = {"metric": "roas", "group_by": "channel", "top_n": 1}
    dispatch = Mock(side_effect=[
        {"ok": True, "result": {"channels": ["Google Ads"]}},
        {"ok": True, "result": [{"channel": "Google Ads", "roas": 3.375, "ctr": 0.05}]},
    ])
    monkeypatch.setattr(agent, "dispatch_tool", dispatch)
    turn.side_effect = [
        _calls(("describe_dataset", {})), _calls(("rank_by_metric", rank)),
        _answer(status="ok", facts=[{"call": 1, "row": 0, "fields": ["roas", "ctr"]}],
                answer="Fake campaign 999"),
    ]
    history = [{"role": "user", "content": "Покажи каналы"}, {"role": "assistant", "content": "Уточните KPI"}]
    reply = ask_agent("Где выше ROAS?", sample_df, history)
    assert reply.status == "ok" and len(reply.tool_calls) == 2
    assert "Google Ads" in reply.answer and "3.38×" in reply.answer and "5.00%" in reply.answer
    assert "999" not in reply.answer and "Fake" not in reply.answer
    assert reply.tool_calls[1]["args"] == rank
    assert [item.role for item in turn.call_args_list[0].args[0]] == ["user", "model", "user"]
    assert dispatch.call_args.args[2] is sample_df


def test_parallel_calls_and_filters(turn, sample_df):
    turn.side_effect = [
        _calls(("describe_dataset", {"channels": ["Email"]}), ("describe_dataset", {"channels": ["Facebook"]})),
        _answer(status="ok", facts=[{"call": i, "fields": ["clicks"]} for i in range(2)]),
    ]
    answer = ask_agent("Compare clicks", sample_df)
    assert answer.status == "ok" and "25" in answer.answer and "90" in answer.answer
    parts = turn.call_args.args[0][-1].parts
    assert [p.function_response.id for p in parts] == ["0", "1"]
    assert [p.function_response.response["call_index"] for p in parts] == [0, 1]


def test_five_round_limit(turn, sample_df):
    turn.return_value = _calls(("describe_dataset", {}))
    reply = ask_agent("Анализ", sample_df)
    assert reply.status == "error" and len(reply.tool_calls) == 5
    assert turn.call_count == 6


@pytest.mark.parametrize("status,reason,word", [
    ("clarification", "metric", "ROAS"), ("refusal", "causal", "эксперимент"),
])
def test_no_tool_needed(turn, sample_df, status, reason, word):
    turn.return_value = _answer(status=status, reason=reason)
    reply = ask_agent("Вопрос", sample_df)
    assert reply.status == status and not reply.tool_calls and word in reply.answer


def test_missing_key(sample_df):
    reply = ask_agent("Покажи выручку", sample_df)
    assert reply.status == "error" and "GEMINI_API_KEY" in reply.answer


def test_bad_inputs(turn, sample_df, empty_df):
    assert ask_agent(" ", sample_df).status == "clarification"
    assert ask_agent(None, sample_df).status == "clarification"
    assert ask_agent("Clicks?", empty_df).status == "refusal"
    assert ask_agent("Clicks?", None).status == "refusal"
    assert ask_agent("Clicks?", sample_df, [{"role": "system"}]).status != "ok"
    turn.assert_not_called()


@pytest.mark.parametrize("fact", [
    {"call": -1, "fields": ["rows"]}, {"call": 0, "fields": ["profit"]},
    {"call": 1, "fields": ["rows"]}, {"call": 0, "fields": [999]},
])
def test_unverified_evidence(turn, sample_df, fact):
    turn.side_effect = [_calls(("describe_dataset", {})), _answer(status="ok", facts=[fact])]
    reply = ask_agent("Profit?", sample_df)
    assert reply.status != "ok" and "999" not in reply.answer


def test_no_success_without_evidence(turn, sample_df):
    turn.return_value = _answer(status="ok", answer="Revenue 999")
    reply = ask_agent("Revenue?", sample_df)
    assert reply.status != "ok" and "999" not in reply.answer


def test_unsafe_tool(turn, sample_df, monkeypatch):
    dispatch = Mock()
    monkeypatch.setattr(agent, "dispatch_tool", dispatch)
    turn.return_value = _calls(("os.system", {"command": "private"}))
    assert ask_agent("Run", sample_df).status == "refusal"
    dispatch.assert_not_called()


def test_error_does_not_leak(turn, sample_df):
    turn.side_effect = [_calls(("describe_dataset", {"code": "private"})), RuntimeError("private")]
    reply = ask_agent("Запрос", sample_df)
    assert reply.status == "error" and not reply.tool_calls[0]["result"]["ok"]
    assert "private" not in repr(reply)


def test_no_invented_filter_labels(turn, sample_df):
    turn.side_effect = [
        _calls(("describe_dataset", {"campaigns": ["Spring Sale", "Invented 999"]})),
        _answer(status="ok", facts=[{"call": 0, "fields": ["revenue"]}]),
    ]
    reply = ask_agent("Выручка кампании?", sample_df)
    assert reply.status == "ok" and "Spring Sale" in reply.answer and "Invented" not in reply.answer


def test_recommendation_from_evidence(turn, sample_df, monkeypatch):
    result = [{"evidence": {"campaign": "Brand Awareness", "ad_spend": 60.0, "conversions": 0}}]
    monkeypatch.setattr(agent, "dispatch_tool", Mock(return_value={"ok": True, "result": result}))
    turn.side_effect = [
        _calls(("generate_recommendations", {})),
        _answer(status="ok", facts=[{"call": 0, "fields": ["ad_spend", "conversions"]}]),
    ]
    reply = ask_agent("Что оптимизировать?", sample_df)
    assert reply.status == "ok" and "Brand Awareness" in reply.answer
    assert "60.00" in reply.answer and "отслеживание" in reply.answer


def test_last_allowed_round_can_finish(turn, sample_df):
    turn.side_effect = [_calls(("describe_dataset", {})) for _ in range(5)] + [
        _answer(status="ok", facts=[{"call": 4, "fields": ["rows"]}])
    ]
    reply = ask_agent("How many rows?", sample_df)
    assert reply.status == "ok" and len(reply.tool_calls) == 5


def test_agent_with_real_ranking(turn, sample_df):
    """Mock only Gemini and verify the calculation behind the displayed winner."""
    turn.side_effect = [
        _calls(("rank_by_metric", {"group_by": "channel", "metric": "roas", "top_n": 1})),
        _answer(status="ok", facts=[{"call": 0, "fields": ["channel", "roas", "ad_spend"]}]),
    ]
    reply = ask_agent("Какой канал имеет самый высокий ROAS?", sample_df)
    assert reply.status == "ok" and "Google Ads" in reply.answer
    assert reply.answer.count("Google Ads") == 1
    assert "3.38×" in reply.answer and "320.00" in reply.answer
    assert reply.tool_calls[0]["result"]["result"][0]["roas"] == pytest.approx(1080 / 320)


@pytest.mark.parametrize("question,ascending,winner", [
    ("Which campaign has the worst CPA?", False, "Spring Sale"),
    ("У какой кампании самый высокий CPA?", False, "Spring Sale"),
    ("Which campaign has the lowest CPA?", True, "Retargeting"),
    ("У какой кампании лучший CPA?", True, "Retargeting"),
])
def test_cpa_ranking_respects_current_selection(turn, sample_df, question, ascending, winner):
    # The mock supplies the model decision. Actual wording is tested separately with Gemini.
    args = {"metric": "cpa", "group_by": "campaign", "ascending": ascending, "top_n": 1}
    turn.side_effect = [
        _calls(("rank_by_metric", args)),
        _answer(status="ok", facts=[{"call": 0, "fields": ["campaign", "cpa"]}]),
    ]
    selected = sample_df[sample_df["date"] >= "2026-01-12"]
    reply = ask_agent(question, selected)
    assert reply.status == "ok" and winner in reply.answer
    assert ("28.57" if not ascending else "0.00") in reply.answer
    assert reply.tool_calls[0]["args"] == args
    assert turn.call_args_list[0].args[0][-1].parts[0].text == question


def test_label_without_metric_is_not_evidence(turn, sample_df):
    turn.side_effect = [
        _calls(("kpis_by", {"group_by": "channel"})),
        _answer(status="ok", facts=[{"call": 0, "fields": ["channel"]}]),
    ]
    assert ask_agent("ROAS by channel", sample_df).status != "ok"


def test_period_labels_from_tool_coverage(turn, sample_df):
    turn.side_effect = [
        _calls(("compare_periods", {"period_a": ["2026-01-01", "2026-01-06"],
                                    "period_b": ["2026-01-12", "2026-01-13"]})),
        _answer(status="ok", facts=[{"call": 0, "fields": ["roas_a", "roas_b"]}]),
    ]
    reply = ask_agent("Сравни периоды", sample_df)
    assert reply.status == "ok"
    assert "A (2026-01-05 – 2026-01-06)" in reply.answer
    assert "B (2026-01-12 – 2026-01-13)" in reply.answer
    assert [call["name"] for call in reply.tool_calls] == ["compare_periods", "describe_dataset", "describe_dataset"]


def test_score_group_and_metric():
    reference = {"expected_status": "ok", "expected_tools": ["rank_by_metric"],
                 "expected_values": {"Email_roas": 8.978, "ctr": 0.025, "clicks": 0}}
    trace = [{"name": "rank_by_metric", "result": {"ok": True, "result": [
        {"channel": "Email", "roas": 8.978, "ctr": 0.025, "clicks": 0}]}}]
    response = {"status": "ok", "tool_calls": trace,
                "answer": "2026-11-01 · Email · ROAS — 8.98× · CTR — 2,50% · клики — 0"}
    score = metrics.score_response(response, reference)
    assert score["tool_selection"] and all(score["numerical"].values())
    assert len(score["claims"]) == 3 and all(c["supported"] for c in score["claims"])
    response["answer"] = "Facebook · ROAS — 8.98× · CPA — 0"
    wrong = metrics.score_response(response, reference)
    assert not any(wrong["numerical"].values())
    assert not any(c["supported"] for c in wrong["claims"])


@pytest.mark.parametrize("value,correct", [(101, True), (101.01, False)])
def test_score_tolerance_and_tool_order(value, correct):
    ref = {"expected_status": "ok", "expected_values": {"clicks": 100},
           "expected_tools": ["describe_dataset", "calculate_kpis"]}
    trace = [{"name": name, "result": {"ok": True, "result": {"clicks": 100}}}
             for name in reversed(ref["expected_tools"])]
    reply = {"answer": f"Clicks — {value}", "status": "ok", "tool_calls": trace}
    score = metrics.score_response(reply, ref)
    assert score["numerical"]["clicks"] is correct
    assert not score["tool_selection"]
    assert not score["claims"][0]["supported"]


def test_baseline_extra_claim_and_missing_value():
    ref = {"expected_status": "ok", "expected_tools": ["calculate_kpis"], "expected_values": {"cpa": 0}}
    reply = {"status": "ok", "answer": "ROAS — 2.3×", "tool_calls": []}
    score = metrics.score_response(reply, ref, baseline=True)
    assert score["tool_selection"] is None and not score["numerical"]["cpa"]
    assert score["claims"][0]["supported"] is None
    summary = metrics.summarize([score], [{"reviewer_1": 4, "reviewer_2": None}])
    assert summary["automatic"]["claims_pending_review"] == 1
    assert summary["automatic"]["faithfulness"]["fraction"] is None
    assert summary["manual"]["explanation_quality"] is None


def test_scoring_errors_and_empty_inputs():
    with pytest.raises(ValueError):
        metrics.score_response({}, {})
    with pytest.raises(ValueError):
        metrics.summarize([], [{"reviewer_1": 6, "reviewer_2": None}])
    empty = metrics.summarize([], [])
    assert empty["automatic"]["numerical_accuracy"]["fraction"] is None
    assert empty["manual"]["explanation_quality"] is None
    ref = {"expected_status": "refusal", "expected_tools": [], "expected_values": {}}
    for status in ("refusal", "error", "clarification"):
        score = metrics.score_response({"status": status, "tool_calls": [], "answer": "Unavailable"}, ref)
        assert score["clarification_refusal"] == (status == "refusal")


@pytest.fixture
def evaluation_inputs(tmp_path):
    """Temporary test fixtures only. Never use these as course evaluation data."""
    questions = [{"id": f"Q{i:02}", "lang": "en" if i <= 20 else "ru",
                  "category": "fixture", "question": f"Fixture {i}"} for i in range(1, 31)]
    refs = {q["id"]: {"expected_status": "ok", "expected_values": {"clicks": 295},
                      "expected_tools": ["calculate_kpis"]} for q in questions}
    run._save(tmp_path / "questions.json", questions)
    run._save(tmp_path / "reference_answers.json", refs)
    return tmp_path


def test_input_validation_before_api(tmp_path, monkeypatch):
    client = Mock()
    monkeypatch.setattr(run, "LLMClient", client)
    with pytest.raises(ValueError, match="questions.json"):
        run._run(tmp_path)
    run._save(tmp_path / "questions.json", [])
    run._save(tmp_path / "reference_answers.json", {})
    with pytest.raises(ValueError, match="30"):
        run._run(tmp_path)
    client.assert_not_called()


def test_duplicate_evaluation_id(evaluation_inputs):
    path = evaluation_inputs / "questions.json"
    questions = run._read(path)
    questions[1]["id"] = questions[0]["id"]
    run._save(path, questions)
    with pytest.raises(ValueError, match="id"):
        run._run(evaluation_inputs, check=True)


def test_offline_runner_resume_and_expert_review(evaluation_inputs, sample_df, monkeypatch):
    root = evaluation_inputs
    client = Mock(model="test-model")
    valid = json.dumps({"status": "ok", "answer": "Clicks — 295"})
    client.generate.side_effect = [LLMUnavailableError("quota"), "malformed", *([valid] * 28)]
    monkeypatch.setattr(run, "LLMClient", lambda: client)
    monkeypatch.setattr(run, "generate_demo_dataset", lambda seed: sample_df)
    answer = agent.AgentResponse("Clicks — 295", "ok", [
        {"name": "calculate_kpis", "args": {}, "result": {"ok": True, "result": {"clicks": 295}}}
    ])
    fake = Mock(side_effect=[answer, KeyboardInterrupt()])
    monkeypatch.setattr(run, "ask_agent", fake)
    assert run._run(root, check=True) is None
    with pytest.raises(KeyboardInterrupt):
        run._run(root)
    fake.side_effect = None
    fake.return_value = answer
    folder = run._run(root)
    assert fake.call_count == 31 and client.generate.call_count == 30
    prompt = client.generate.call_args.args[0]
    assert "Spring Sale" in prompt and "Fixture 30" in prompt and "expected_values" not in prompt
    results = run._read(folder / "responses.json")
    assert len(results) == 60 and results[3]["response"]["raw"] == "malformed"
    report = run._read(folder / "metrics.json")
    assert report["baseline"]["errors"] == ["Q01", "Q02"]
    assert report["baseline"]["automatic"]["numerical_accuracy"]["correct"] == 28
    assert report["baseline"]["automatic"]["reference_faithfulness"]["total"] == 28
    assert report["baseline"]["automatic"]["faithfulness"]["total"] == 0
    assert report["agent"]["automatic"]["tool_selection"]["correct"] == 30
    assert run._run(root) == folder
    review_path = folder / "agent_review.json"
    review = run._read(review_path)
    for row in review["cases"]:
        row.update(reviewer_1=4, reviewer_2=5)
    run._save(review_path, review)
    monkeypatch.setattr(run, "LLMClient", Mock(side_effect=AssertionError))
    assert run._run(root, offline=True) == folder
    assert run._read(folder / "metrics.json")["agent"]["manual"]["explanation_quality"] == 4.5
    assert fake.call_count == 31 and client.generate.call_count == 30


def test_evaluation_rejects_bad_cache_pointer(evaluation_inputs):
    cache = evaluation_inputs / "cache"
    cache.mkdir()
    run._save(cache / "latest.json", {"run": "../other"})
    with pytest.raises(ValueError, match="идентификатор"):
        run._run(evaluation_inputs, offline=True)


def test_relative_and_absolute_change_are_separate():
    ref = {"expected_status": "ok", "expected_values": {"roas_change": -1, "roas_change_pct": -0.25},
           "expected_tools": ["compare_periods"]}
    reply = {"answer": "ROAS difference — -1.00× · ROAS change — -25.00%",
             "status": "ok", "tool_calls": []}
    score = metrics.score_response(reply, ref, baseline=True)
    assert all(score["numerical"].values())
    assert all(c["reference_match"] for c in score["claims"])


@pytest.fixture
def review_run(evaluation_inputs):
    """A disposable paired run. No real reviewer data and no model calls."""
    questions, refs = run._load_inputs(evaluation_inputs)
    folder = evaluation_inputs / "cache" / ("f" * 20)
    folder.mkdir(parents=True)
    run._save(folder / "manifest.json", {"questions": questions})
    run._save(folder / "references.json", refs)
    records = []
    for q in questions:
        for system in ("agent", "baseline"):
            text = "A </script><script>alert(1)</script>" if system == "agent" else "B"
            records.append({"id": q["id"], "question": q["question"], "system": system,
                            "response": {"answer": text, "status": "ok", "tool_calls": []}})
    run._save(folder / "responses.json", records)
    return folder


def _test_exports(review):
    key = run._read(review / "key.json")
    for n in (1, 2):
        mapping = key["mapping"][str(n)]
        scores = {token: {"score": 2 * n - 1 if system == "agent" else 5, "note": f"note {n}"}
                  for token, (_, system) in mapping.items()}
        run._save(review / f"T5_R{n}_final.json", {"run": key["run"], "reviewer": n, "scores": scores})


def test_blind_review_offline_roundtrip(review_run):
    review = run._prepare_review(review_run)
    key = run._read(review / "key.json")
    assert set(key["mapping"]["1"]).isdisjoint(key["mapping"]["2"])
    for n in (1, 2):
        html = (review / f"T5_R{n}.html").read_text(encoding="utf-8")
        assert html.count("</script>") == 1
        payload, _ = json.JSONDecoder().raw_decode(html.partition("const data=")[2])
        assert not {"mapping", "system", "tool_calls", "expected_tools"} & payload.keys()
        first = []
        for q in payload["questions"]:
            assert len(q["slots"]) == 2
            assert all(set(slot) == {"id", "answer"} for slot in q["slots"])
            first.append(key["mapping"][str(n)][q["slots"][0]["id"]][1])
        assert first.count("agent") == first.count("baseline") == 15
    with pytest.raises(ValueError, match="уже существует"):
        run._prepare_review(review_run)
    assert run._read(review / "key.json") == key
    _test_exports(review)
    out = run._combine_review(review_run)
    summary = run._read(out / "summary.json")
    assert summary["agent"]["explanation_quality"] == 2
    assert summary["baseline"]["explanation_quality"] == 5
    assert len(summary["differences_at_least_two_points"]) == 30
    assert run._read(out / "agent_review.json")["cases"][0]["notes"] == "R1 — note 1\nR2 — note 2"
    assert not (review_run / "metrics.json").exists()


@pytest.mark.parametrize("issue", ["wrong_reviewer", "wrong_run", "missing", "invalid", "swapped", "changed"])
def test_reject_bad_blind_review(review_run, issue):
    review = run._prepare_review(review_run)
    _test_exports(review)
    path = review / "T5_R2_final.json"
    export = run._read(path)
    scores = export["scores"]
    token = next(iter(scores))
    if issue == "wrong_reviewer":
        export["reviewer"] = 1
    elif issue == "wrong_run":
        export["run"] = "other"
    elif issue == "missing":
        scores.pop(token)
    elif issue == "invalid":
        scores[token]["score"] = True
    elif issue == "swapped":
        key = run._read(review / "key.json")
        mapping = key["mapping"]["2"]
        a, b = list(mapping)[:2]
        mapping[a], mapping[b] = mapping[b], mapping[a]
        run._save(review / "key.json", key)
    elif issue == "changed":
        rows = run._read(review_run / "responses.json")
        rows[0]["response"]["answer"] = "changed"
        run._save(review_run / "responses.json", rows)
    run._save(path, export)
    with pytest.raises(ValueError):
        run._combine_review(review_run)
    assert not list(review.glob("summary_*"))


def test_empty_review_inputs(review_run):
    run._save(review_run / "responses.json", [])
    with pytest.raises(ValueError, match="60"):
        run._prepare_review(review_run)
    assert not (review_run / "review").exists()


@pytest.fixture
def demo_data():
    """Synthetic benchmark input. No cached model replies or keys required."""
    return run.generate_demo_dataset(seed=42)


def test_filtered_count_from_summary_gets_verified(turn, demo_data):
    filters = {"campaigns": ["Black Friday"]}
    turn.side_effect = [
        _calls(("describe_dataset", filters)),
        _answer(status="ok", facts=[{"call": 0, "fields": ["conversions"]}]),
    ]
    reply = ask_agent("How many conversions did the Black Friday campaign generate?", demo_data)
    assert reply.status == "ok" and "630" in reply.answer and "Black Friday" in reply.answer
    assert [c["name"] for c in reply.tool_calls] == ["describe_dataset", "calculate_kpis"]
    assert reply.tool_calls[-1]["args"] == filters
    assert reply.tool_calls[-1]["result"]["result"]["conversions"] == 630
    assert "click costs" not in reply.answer


@pytest.mark.parametrize("question", [
    "Why did ROAS drop in the week of 9 November 2026 compared with the week before?",
    "Сравни ROAS за неделю с 9 ноября 2026 и предыдущую неделю.",
    "Compare the week of 2026-11-11 with the previous week.",
])
def test_previous_week_uses_monday_to_sunday(turn, demo_data, question):
    wrong = {"period_a": ["2026-10-27", "2026-11-02"], "period_b": ["2026-11-03", "2026-11-09"]}
    turn.side_effect = [
        _calls(("roas_change_contribution", wrong)),
        _answer(status="ok", facts=[{"call": 0, "fields": ["roas_a", "roas_b", "contribution"]}]),
    ]
    reply = ask_agent(question, demo_data)
    assert reply.status == "ok"
    assert reply.tool_calls[0]["args"] == {
        "period_a": ["2026-11-02", "2026-11-08"], "period_b": ["2026-11-09", "2026-11-15"],
    }
    assert "Instagram" in reply.answer and "-0.32" in reply.answer and "0.20×" in reply.answer
    assert turn.call_args.args[0][-2].parts[0].function_call.args == wrong


def test_calendar_override_respects_explicit_ranges(turn, demo_data):
    args = {"period_a": ["2026-10-27", "2026-11-02"], "period_b": ["2026-11-03", "2026-11-09"]}
    turn.side_effect = [
        _calls(("compare_periods", args)),
        _answer(status="ok", facts=[{"call": 0, "fields": ["roas_a", "roas_b"]}]),
    ]
    reply = ask_agent("Compare 2026-10-27 to 2026-11-02 with 2026-11-03 to 2026-11-09.", demo_data)
    assert reply.status == "ok" and reply.tool_calls[0]["args"] == args


def test_contribution_cannot_be_replaced_by_own_roas(turn, demo_data):
    periods = {"period_a": ["2026-10-01", "2026-10-31"], "period_b": ["2026-11-01", "2026-11-30"]}
    turn.side_effect = [
        _calls(("roas_change_contribution", periods)),
        _answer(status="ok", facts=[{"call": 0, "row": i, "fields": ["roas_a", "roas_b"]} for i in [1, 0]]),
    ]
    reply = ask_agent("Какие каналы сильнее всего снизили ROAS в ноябре по сравнению с октябрём?", demo_data)
    assert reply.status == "ok"
    lines = reply.answer.splitlines()
    assert any("Facebook" in line and "-0.28" in line and "2.71×" in line for line in lines)
    assert any("Email" in line and "-0.03" in line and "9.37×" in line for line in lines)
    assert "наибольший отрицательный вклад" in reply.answer.lower()


def test_no_matching_rows_are_not_zero_sales(turn, demo_data):
    turn.side_effect = [
        _calls(("calculate_kpis", {"campaigns": ["not in data"]})),
        _answer(status="ok", facts=[{"call": 0, "fields": ["revenue"]}]),
    ]
    assert ask_agent("Revenue for a missing campaign?", demo_data).status == "refusal"


def test_conversion_rate_points_and_relative_change(turn, demo_data):
    args = {"period_a": ["2026-09-01", "2026-09-30"], "period_b": ["2026-11-01", "2026-11-30"],
            "channels": ["Facebook"]}
    fields = ["conversion_rate_change", "conversion_rate_change_pct"]
    turn.side_effect = [_calls(("compare_periods", args)), _answer(status="ok", facts=[{"call": 0, "fields": fields}])]
    reply = ask_agent("Compare Facebook conversion rates in September and November.", demo_data)
    assert "-0.84 pp" in reply.answer and "-26.81%" in reply.answer
    claims = metrics._claims(reply.answer)
    assert [c["key"] for c in claims] == fields
    assert [c["value"] for c in claims] == pytest.approx([-0.0084, -0.2681])


@pytest.mark.parametrize("reason,question,expected", [
    ("forecast", "Forecast our revenue for December.", "forecasting model"),
    ("causal", "Prove that ads caused the decline.", "cannot establish causation"),
    ("profit", "Какая у нас чистая прибыль?", "себестоимость"),
])
def test_refusal_explains_limits(turn, sample_df, reason, question, expected):
    turn.return_value = _answer(status="refusal", reason=reason)
    reply = ask_agent(question, sample_df)
    assert reply.status == "refusal" and expected in reply.answer
    assert not reply.tool_calls


def test_week_boundary_and_invalid_anchor(turn, sample_df):
    assert agent._week_pair("Compare the week of 1 January 2026 with the prior week") == {
        "period_a": ["2025-12-22", "2025-12-28"], "period_b": ["2025-12-29", "2026-01-04"]}
    reply = ask_agent("Compare week of 31 February 2026 with the previous week", sample_df)
    assert reply.status == "clarification"
    turn.assert_not_called()


def test_zero_denominator_never_becomes_a_ranked_winner(turn, sample_df):
    turn.side_effect = [
        _calls(("rank_by_metric", {"group_by": "channel", "metric": "roas", "channels": ["Email"]})),
        _answer(status="ok", facts=[{"call": 0, "fields": ["roas"]}]),
    ]
    reply = ask_agent("Best ROAS?", sample_df)
    assert reply.status == "refusal" and "0.00" not in reply.answer
    assert reply.tool_calls[0]["result"]["result"][0]["roas"] is None
    json.dumps(reply.tool_calls, allow_nan=False)


def test_contribution_with_missing_group_roas(turn, sample_df):
    args = {"period_a": ["2026-01-05", "2026-01-06"], "period_b": ["2026-01-12", "2026-01-13"]}
    turn.side_effect = [
        _calls(("roas_change_contribution", args)),
        _answer(status="ok", facts=[{"call": 0, "row": 2, "fields": ["roas_a", "roas_b"]}]),
    ]
    reply = ask_agent("Show contributions", sample_df)
    assert reply.status == "ok" and "ROAS contribution" in reply.answer
    assert "Email" in reply.answer and "ROAS B — N/A" in reply.answer
    assert reply.tool_calls[0]["result"]["result"][2]["roas_b"] is None


def test_filtered_zero_is_a_real_result(turn, sample_df):
    turn.side_effect = [
        _calls(("calculate_kpis", {"channels": ["Instagram"]})),
        _answer(status="ok", facts=[{"call": 0, "fields": ["revenue"]}]),
    ]
    reply = ask_agent("Instagram revenue?", sample_df)
    assert reply.status == "ok" and "Instagram" in reply.answer and "0.00" in reply.answer


def test_defence_demo(turn, demo_data):
    """Offline demo. Model decisions are scripted, tool results are calculated live."""
    questions = {q["id"]: q["question"] for q in run._read(run._ROOT / "questions.json")}
    month = {"period_a": ["2026-10-01", "2026-10-31"], "period_b": ["2026-11-01", "2026-11-30"]}
    week = {"period_a": ["2026-11-02", "2026-11-08"], "period_b": ["2026-11-09", "2026-11-15"]}
    examples = [
        ("Q01", "calculate_kpis", {}, ["roas"], ["2.46×"]),
        ("Q03", "calculate_kpis", {}, ["ctr", "conversion_rate"], ["1.75%", "2.80%"]),
        ("Q04", "rank_by_metric", {"group_by": "channel", "metric": "roas"}, ["roas"], ["Email", "8.98×"]),
        ("Q11", "calculate_kpis", {"campaigns": ["Black Friday"]}, ["conversions"], ["630"]),
        ("Q13", "compare_periods", {**month, "period_a": ["2026-09-01", "2026-09-30"], "channels": ["Facebook"]},
         ["conversion_rate_a", "conversion_rate_b", "conversion_rate_change", "conversion_rate_change_pct"],
         ["3.14%", "2.30%", "-0.84 pp", "-26.81%"]),
        ("Q15", "rank_by_metric", {"group_by": "week", "metric": "roas", "ascending": True},
         ["roas"], ["2026-11-09", "1.81×"]),
        ("Q17", "roas_change_contribution", week, ["roas_a", "roas_b"], ["Instagram", "-0.32", "0.20×"]),
        ("Q21", "calculate_kpis", {}, ["cpa"], ["31.10"]),
        ("Q22", "rank_by_metric", {"group_by": "campaign", "metric": "cpa"},
         ["cpa"], ["Brand Awareness", "158.75"]),
        ("Q27", "roas_change_contribution", month, ["roas_a", "roas_b"], ["Facebook", "-0.28", "1.93×"]),
    ]
    print("OFFLINE: scripted Gemini decisions, real Python tools, synthetic demo data")
    for qid, name, args, fields, expected in examples:
        rows = [0, 1, 2] if qid == "Q27" else [0]
        turn.side_effect = [
            _calls((name, args)),
            _answer(status="ok", facts=[{"call": 0, "row": i, "fields": fields} for i in rows]),
        ]
        reply = ask_agent(questions[qid], demo_data)
        assert reply.status == "ok" and all(s in reply.answer for s in expected), qid
        assert all(call["result"]["ok"] for call in reply.tool_calls)
        print(qid, questions[qid], name, reply.answer, sep="\n")
