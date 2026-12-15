"""Offline checks for the Gemini client. Never use local credentials."""

from __future__ import annotations

from unittest.mock import Mock

import pytest
from google.genai import errors

from agent import llm_client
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
    request.assert_called_once_with(model="gemini-3.6-flash", contents="ping")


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
    (404, "GEMINI_MODEL"), (429, "лимит"), (503, "позже"),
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
