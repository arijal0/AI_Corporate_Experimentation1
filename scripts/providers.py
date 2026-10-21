"""API clients for each provider. Keys are read from .env (git-ignored).

Every call uses the experiment settings from config/experiment.yaml (temperature,
max_output_tokens, seed where supported, reasoning disabled) and returns a dict with
`text`, `model_version`, `finish_reason`, and `applied_params` (the generation settings
actually sent, which differ by provider: claude-haiku-5-5 accepts no temperature or seed).

SDK-level automatic retries are disabled so that generate_outputs.py controls retries
(`max_retries`, identical parameters). Errors are split into:
  - retryable technical failures (network, timeout, rate limit, 5xx): re-raised as-is
  - FatalRequestError (bad key, unknown model, unsupported parameter, other 4xx): these
    are configuration problems, so the run stops instead of recording api_failure
"""

import os
from functools import lru_cache

from dotenv import load_dotenv

from common import ROOT

load_dotenv(ROOT / ".env")

TIMEOUT_SECONDS = 60
RETRYABLE_4XX = {408, 409, 429}


class FatalRequestError(Exception):
    pass


def _raise_classified(exc):
    status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    if isinstance(status, int) and 400 <= status < 500 and status not in RETRYABLE_4XX:
        raise FatalRequestError(f"{type(exc).__name__} ({status}): {exc}") from exc
    raise exc


def _require_key(name):
    key = os.environ.get(name)
    if not key:
        raise FatalRequestError(f"{name} is not set. Add it to .env (see .env.example).")
    return key


@lru_cache
def _openai_client():
    from openai import OpenAI

    return OpenAI(api_key=_require_key("OPENAI_API_KEY"), max_retries=0, timeout=TIMEOUT_SECONDS)


@lru_cache
def _anthropic_client():
    import anthropic

    return anthropic.Anthropic(api_key=_require_key("ANTHROPIC_API_KEY"), max_retries=0, timeout=TIMEOUT_SECONDS)


@lru_cache
def _google_client():
    from google import genai
    from google.genai import types

    return genai.Client(
        api_key=_require_key("GEMINI_API_KEY"),
        http_options=types.HttpOptions(timeout=TIMEOUT_SECONDS * 1000),
    )


def call_openai(model, prompt, config):
    params = {
        "temperature": config["temperature"],
        "max_completion_tokens": config["max_output_tokens"],
        "seed": config.get("seed"),
        "reasoning_effort": "none",
    }
    try:
        response = _openai_client().chat.completions.create(
            model=model["model_name"], messages=[{"role": "user", "content": prompt}], **params
        )
    except Exception as exc:
        _raise_classified(exc)
    choice = response.choices[0]
    return {
        "text": choice.message.content or "",
        "model_version": response.model,
        "finish_reason": choice.finish_reason,
        "applied_params": params,
    }


def call_anthropic(model, prompt, config):
    # The Messages API rejects `temperature` for this model ("Extra inputs are not
    # permitted") and has no seed, so sampling uses the provider default.
    params = {
        "max_tokens": config["max_output_tokens"],
        "thinking": {"type": "disabled"},
    }
    try:
        response = _anthropic_client().messages.create(
            model=model["model_name"], messages=[{"role": "user", "content": prompt}], **params
        )
    except Exception as exc:
        _raise_classified(exc)
    return {
        "text": "".join(block.text for block in response.content if block.type == "text"),
        "model_version": response.model,
        "finish_reason": response.stop_reason,
        "applied_params": params,
    }


def call_google(model, prompt, config):
    from google.genai import types

    params = {
        "temperature": config["temperature"],
        "max_output_tokens": config["max_output_tokens"],
        "seed": config.get("seed"),
        "thinking_budget": 0,
    }
    try:
        response = _google_client().models.generate_content(
            model=model["model_name"],
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=params["temperature"],
                max_output_tokens=params["max_output_tokens"],
                seed=params["seed"],
                thinking_config=types.ThinkingConfig(thinking_budget=params["thinking_budget"]),
            ),
        )
    except Exception as exc:
        _raise_classified(exc)
    candidate = response.candidates[0] if response.candidates else None
    finish = candidate.finish_reason if candidate else None
    return {
        "text": response.text or "",
        "model_version": response.model_version,
        "finish_reason": getattr(finish, "name", finish),
        "applied_params": params,
    }


CALLERS = {
    "openai": call_openai,
    "anthropic": call_anthropic,
    "google": call_google,
}
