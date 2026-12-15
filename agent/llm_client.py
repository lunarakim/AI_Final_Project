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


@contextmanager
def _handle_errors() -> Iterator[None]:
    """Keep raw SDK messages and request details out of user errors."""
    try:
        yield
    except errors.APIError as exc:
        if exc.code in (401, 403) or (
            exc.code == 400 and "API_KEY" in str(exc.details)
        ):
            message = "Нет доступа к Gemini. Проверьте ключ и права проекта в Google AI Studio."
        elif exc.code in (408, 504):
            message = "Gemini не ответил вовремя. Повторите запрос позже."
        elif exc.code == 429:
            message = "Превышен лимит Gemini. Проверьте квоту в Google AI Studio и повторите позже."
        elif exc.code == 404:
            message = "Модель Gemini недоступна. Проверьте GEMINI_MODEL и доступ проекта."
        elif exc.code == 400:
            message = "Gemini отклонил запрос. Проверьте ключ, модель и формат запроса."
        else:
            message = "Ошибка сервиса Gemini. Повторите запрос позже."
    except (httpx.TimeoutException, TimeoutError):
        message = "Gemini не ответил вовремя. Повторите запрос позже."
    except (httpx.HTTPError, OSError):
        message = "Не удалось подключиться к Gemini. Проверьте интернет и повторите запрос."
    except ValueError:
        message = "Проверьте настройки Gemini и формат запроса."
    else:
        return
    raise LLMUnavailableError(message)


class LLMClient:
    """Use explicit settings first, then environment variables, then local .env."""

    def __init__(self, api_key: str | None = None, model: str | None = None):
        try:
            local = dotenv_values(_ENV_FILE, interpolate=False)
        except (OSError, UnicodeError):
            raise LLMUnavailableError("Проверьте доступ к .env и сохраните файл в UTF-8.") from None
        if api_key is None:
            api_key = os.getenv("GEMINI_API_KEY", local.get("GEMINI_API_KEY"))
        if model is None:
            model = os.getenv("GEMINI_MODEL", local.get("GEMINI_MODEL") or _DEFAULT_MODEL)
        if not isinstance(api_key, str) or not api_key.strip():
            raise LLMUnavailableError("Укажите GEMINI_API_KEY в переменных окружения или в .env.")
        if not isinstance(model, str) or not model.strip():
            raise LLMUnavailableError("Укажите название модели в GEMINI_MODEL.")
        self.model = model.strip()
        with _handle_errors():
            self._client = genai.Client(
                api_key=api_key.strip(), vertexai=False,
                http_options=types.HttpOptions(timeout=30_000),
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
            raise LLMUnavailableError("Gemini не вернул ответ. Попробуйте уточнить вопрос.")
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
