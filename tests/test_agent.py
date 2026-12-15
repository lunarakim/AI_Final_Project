"""Offline checks for the Gemini client. Never use local credentials."""

from __future__ import annotations

import json
from unittest.mock import Mock

import pytest
from google.genai import errors, types

from agent import agent, llm_client
from agent.agent import ask_agent
from agent.llm_client import LLMClient, LLMUnavailableError, httpx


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
