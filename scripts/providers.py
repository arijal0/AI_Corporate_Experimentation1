"""Provider HTTP adapters. Keys are loaded from the git-ignored .env file.

Calls use urllib directly to avoid provider SDK startup cost, and return response text,
model/version metadata, usage, request IDs, and the settings actually sent. Retryable
transport/HTTP failures are raised to the generation runner; non-retryable 4xx responses
are marked FatalRequestError so configuration errors stop promptly.
"""

import os
import json
import urllib.error
import urllib.parse
import urllib.request
from dotenv import load_dotenv

from common import ROOT

load_dotenv(ROOT / ".env")

TIMEOUT_SECONDS = 60
RETRYABLE_4XX = {408, 409, 429}


class FatalRequestError(Exception):
    pass


def _require_key(name):
    key = os.environ.get(name)
    if not key:
        raise FatalRequestError(f"{name} is not set. Add it to .env (see .env.example).")
    return key


def _post_json(url, headers, payload):
    request = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={**headers, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return json.loads(response.read().decode("utf-8")), response.headers
    except urllib.error.HTTPError as exc:
        try:
            body = json.loads(exc.read().decode("utf-8"))
            detail = body.get("error", {}).get("message") or body.get("message") or str(body)
        except Exception:
            detail = exc.reason or "provider returned an HTTP error"
        error = RuntimeError(f"HTTP {exc.code}: {detail}")
        if 400 <= exc.code < 500 and exc.code not in RETRYABLE_4XX:
            raise FatalRequestError(str(error)) from None
        raise error from None


def call_openai(model, prompt, config):
    params = {
        "temperature": config["temperature"],
        "max_completion_tokens": config["max_output_tokens"],
        "reasoning_effort": "none",
    }
    if config.get("seed") is not None:
        params["seed"] = config["seed"]
    payload = {"model": model["model_name"], "messages": [{"role": "user", "content": prompt}], **params}
    data, headers = _post_json(
        "https://api.openai.com/v1/chat/completions",
        {"Authorization": f"Bearer {_require_key('OPENAI_API_KEY')}"}, payload,
    )
    choice = (data.get("choices") or [{}])[0]
    message = choice.get("message") or {}
    usage = data.get("usage") or {}
    return {
        "text": message.get("content") or "",
        "model_version": data.get("model"),
        "finish_reason": choice.get("finish_reason"),
        "applied_params": params,
        "request_id": data.get("id") or headers.get("x-request-id"),
        "token_usage": ({"input_tokens": usage.get("prompt_tokens"), "output_tokens": usage.get("completion_tokens"), "total_tokens": usage.get("total_tokens")} if usage else None),
        "settings_unavailable_or_ignored": [],
    }


def call_anthropic(model, prompt, config):
    # The Messages API rejects `temperature` for this model ("Extra inputs are not
    # permitted") and has no seed, so sampling uses the provider default.
    params = {
        "max_tokens": config["max_output_tokens"],
        "thinking": {"type": "disabled"},
    }
    payload = {"model": model["model_name"], "messages": [{"role": "user", "content": prompt}], **params}
    data, headers = _post_json(
        "https://api.anthropic.com/v1/messages",
        {"x-api-key": _require_key("ANTHROPIC_API_KEY"), "anthropic-version": "2023-06-01"}, payload,
    )
    usage = data.get("usage") or {}
    return {
        "text": "".join(block.get("text", "") for block in data.get("content", []) if block.get("type") == "text"),
        "model_version": data.get("model"),
        "finish_reason": data.get("stop_reason"),
        "applied_params": params,
        "request_id": data.get("id") or headers.get("request-id"),
        "token_usage": ({"input_tokens": usage.get("input_tokens"), "output_tokens": usage.get("output_tokens")} if usage else None),
        "settings_unavailable_or_ignored": [name for name in ("temperature", "seed") if config.get(name) is not None],
    }


def call_google(model, prompt, config):
    params = {
        "temperature": config["temperature"],
        "max_output_tokens": config["max_output_tokens"],
        "thinking_budget": 0,
    }
    if config.get("seed") is not None:
        params["seed"] = config["seed"]
    generation_config = {"temperature": params["temperature"], "maxOutputTokens": params["max_output_tokens"], "thinkingConfig": {"thinkingBudget": params["thinking_budget"]}}
    if "seed" in params:
        generation_config["seed"] = params["seed"]
    endpoint_model = urllib.parse.quote(model["model_name"], safe="")
    data, headers = _post_json(
        f"https://generativelanguage.googleapis.com/v1beta/models/{endpoint_model}:generateContent",
        {"x-goog-api-key": _require_key("GEMINI_API_KEY")},
        {"contents": [{"role": "user", "parts": [{"text": prompt}]}], "generationConfig": generation_config},
    )
    candidate = (data.get("candidates") or [{}])[0]
    content = candidate.get("content") or {}
    usage = data.get("usageMetadata") or {}
    return {
        "text": "".join(part.get("text", "") for part in content.get("parts", []) if isinstance(part, dict)),
        "model_version": data.get("modelVersion"),
        "finish_reason": candidate.get("finishReason"),
        "applied_params": params,
        "request_id": data.get("responseId") or headers.get("x-request-id"),
        "token_usage": ({"input_tokens": usage.get("promptTokenCount"), "output_tokens": usage.get("candidatesTokenCount"), "total_tokens": usage.get("totalTokenCount")} if usage else None),
        "settings_unavailable_or_ignored": [],
    }


CALLERS = {
    "openai": call_openai,
    "anthropic": call_anthropic,
    "google": call_google,
}
