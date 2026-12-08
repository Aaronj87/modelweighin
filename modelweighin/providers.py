"""OpenAI-compatible chat client (stdlib only).

Works with any endpoint that implements POST {base_url}/chat/completions:
OpenAI, OpenRouter, Ollama (http://localhost:11434/v1), LM Studio
(http://localhost:1234/v1), llama.cpp server, vLLM, and similar. There are
no vendor SDKs and no native integrations beyond this one wire format.
"""

import json
import socket
import time
import urllib.error
import urllib.request


class ProviderError(Exception):
    pass


class ProviderTimeout(ProviderError):
    pass


def chat_completion(provider, prompt, params=None, api_key=None):
    """Call a chat-completions endpoint.

    Returns {"text", "prompt_tokens", "completion_tokens", "usage_reported",
             "latency_ms"}. Raises ProviderTimeout / ProviderError.
    Tokens are None when the provider reports no usage block; the caller
    then estimates and labels them as estimated.
    """
    params = params or {}
    base = (provider.get("base_url") or "").rstrip("/")
    if not base:
        raise ProviderError("provider has no base_url configured")
    url = base + "/chat/completions"
    payload = {
        "model": provider.get("model") or "",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": params.get("temperature", 0.0),
        "max_tokens": params.get("max_tokens", 512),
    }
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    if api_key:
        req.add_header("Authorization", f"Bearer {api_key}")
    timeout = float(provider.get("timeout_s") or 60)
    start = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except (socket.timeout, TimeoutError):
        raise ProviderTimeout(f"request timed out after {timeout:.0f}s")
    except urllib.error.URLError as exc:
        reason = getattr(exc, "reason", exc)
        if isinstance(reason, (socket.timeout, TimeoutError)):
            raise ProviderTimeout(f"request timed out after {timeout:.0f}s")
        raise ProviderError(f"connection error: {reason}")
    except urllib.error.HTTPError as exc:  # pragma: no cover - order safety
        raise ProviderError(f"HTTP {exc.code}")
    latency_ms = (time.monotonic() - start) * 1000.0
    try:
        data = json.loads(raw)
        text = data["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError):
        raise ProviderError("response was not valid chat-completions JSON")
    usage = data.get("usage") or {}
    pt = usage.get("prompt_tokens")
    ct = usage.get("completion_tokens")
    return {
        "text": text or "",
        "prompt_tokens": pt,
        "completion_tokens": ct,
        "usage_reported": pt is not None and ct is not None,
        "latency_ms": round(latency_ms, 1),
    }
