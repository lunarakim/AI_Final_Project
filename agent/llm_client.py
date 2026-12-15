"""Gemini connection and safe error messages for StatMind."""

from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from dotenv import dotenv_values
from google import genai
from google.genai import errors, types

try:
    import httpx2 as httpx
except ImportError:  # Older google-genai releases use httpx.
    import httpx

_ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
_DEFAULT_MODEL = "gemini-3.1-flash-lite"


class LLMUnavailableError(Exception):
    """An error that can be shown without exposing credentials."""

    def __init__(self, message: str, english: str = "Gemini is unavailable. Please try again later."):
        super().__init__(message)
        self.english = english


_TIMEOUT = ("Gemini не ответил вовремя. Повторите запрос позже.",
            "Gemini timed out. Try again later.")


@contextmanager
def _handle_errors() -> Iterator[None]:
    """Keep raw SDK messages and request details out of user errors."""
    try:
        yield
    except errors.APIError as exc:
        if exc.code in (401, 403) or (
            exc.code == 400 and "API_KEY" in str(exc.details)
        ):
            messages = ("Нет доступа к Gemini. Проверьте ключ и права проекта в Google AI Studio.",
                        "Gemini access denied. Check the API key and project permissions in Google AI Studio.")
        elif exc.code in (408, 504):
            messages = _TIMEOUT
        elif exc.code == 429:
            messages = ("Превышен лимит Gemini. Проверьте квоту в Google AI Studio и повторите позже.",
                        "Gemini request limit reached. Check your quota in Google AI Studio and try again later.")
        elif exc.code == 404:
            messages = ("Модель Gemini недоступна. Проверьте GEMINI_MODEL и доступ проекта.",
                        "Model unavailable. Check GEMINI_MODEL and model access for this project.")
        elif exc.code == 400:
            messages = ("Gemini отклонил запрос. Проверьте ключ, модель и формат запроса.",
                        "Gemini rejected the request. Check the key, model and request format.")
        else:
            messages = ("Ошибка сервиса Gemini. Повторите запрос позже.",
                        "Gemini service error. Try again later.")
    except (httpx.TimeoutException, TimeoutError):
        messages = _TIMEOUT
    except (httpx.HTTPError, OSError):
        messages = ("Не удалось подключиться к Gemini. Проверьте интернет и повторите запрос.",
                    "Cannot connect to Gemini. Check the internet connection and try again.")
    except ValueError:
        messages = ("Проверьте настройки Gemini и формат запроса.",
                    "Check the Gemini settings and request format.")
    else:
        return
    raise LLMUnavailableError(*messages)


class LLMClient:
    """Use explicit settings first, then environment variables, then local .env."""

    def __init__(self, api_key: str | None = None, model: str | None = None):
        try:
            local = dotenv_values(_ENV_FILE, interpolate=False)
        except (OSError, UnicodeError):
            raise LLMUnavailableError("Проверьте доступ к .env и сохраните файл в UTF-8.",
                                      "Check that .env is readable and saved as UTF-8.") from None
        if api_key is None:
            api_key = os.getenv("GEMINI_API_KEY", local.get("GEMINI_API_KEY"))
        if model is None:
            model = os.getenv("GEMINI_MODEL", local.get("GEMINI_MODEL") or _DEFAULT_MODEL)
        if not isinstance(api_key, str) or not api_key.strip():
            raise LLMUnavailableError("Укажите GEMINI_API_KEY в переменных окружения или в .env.",
                                      "Set GEMINI_API_KEY in your environment or .env file.")
        if not isinstance(model, str) or not model.strip():
            raise LLMUnavailableError("Укажите название модели в GEMINI_MODEL.",
                                      "Set a model name in GEMINI_MODEL.")
        self.model = model.strip()
        with _handle_errors():
            self._client = genai.Client(
                api_key=api_key.strip(), vertexai=False,
                http_options=types.HttpOptions(
                    timeout=30_000,
                    # One retry per request for transient failures. Never retry quota or auth errors.
                    retry_options=types.HttpRetryOptions(
                        attempts=2, initial_delay=1, max_delay=2,
                        http_status_codes=[408, 500, 502, 503, 504, 529],
                    ),
                ),
            )

    def _agent_turn(
        self, contents: list[types.Content], instructions: str, schemas: list[dict]
    ) -> types.Content:
        """Return the complete model turn, including function calls and signatures."""
        config = types.GenerateContentConfig(
            system_instruction=instructions,
            http_options=types.HttpOptions(timeout=120_000),
            thinking_config=(types.ThinkingConfig(thinking_level="LOW")
                             if self.model.startswith("gemini-3") else None),
            tools=[types.Tool(function_declarations=schemas)],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            temperature=0,
        )
        with _handle_errors():
            reply = self._client.models.generate_content(
                model=self.model, contents=contents, config=config
            )
        if not reply.candidates or not reply.candidates[0].content:
            raise LLMUnavailableError("Gemini не вернул ответ. Попробуйте уточнить вопрос.",
                                      "Gemini returned no answer. Try rephrasing the question.")
        return reply.candidates[0].content

    def generate(self, prompt: str) -> str:
        """Send a single text request and return a non-empty reply."""
        if not isinstance(prompt, str) or not prompt.strip():
            raise LLMUnavailableError("Введите текст вопроса для Gemini.")
        with _handle_errors():
            response = self._client.models.generate_content(model=self.model, contents=prompt)
            text = response.text
        if not text or not text.strip():
            raise LLMUnavailableError("Gemini не вернул текст. Попробуйте переформулировать вопрос.")
        return text.strip()
