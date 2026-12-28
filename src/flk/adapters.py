"""Turn a local model into the `messages -> text` function that FLK wraps. Standard library only."""
from __future__ import annotations

import json
import os


def _post(url: str, body: dict, headers: dict | None = None, timeout: float = 300) -> dict:
    import urllib.request  # here, so that importing flk stays light

    request = urllib.request.Request(url, json.dumps(body).encode("utf-8"),
                                     {"Content-Type": "application/json", **(headers or {})})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def ollama(model: str, host: str = "http://127.0.0.1:11434", **options):
    def call(messages):
        body = {"model": model, "messages": messages, "stream": False, "options": options}
        return _post(f"{host}/api/chat", body)["message"]["content"].strip()
    return call


def openai_compatible(model: str, base_url: str = "http://127.0.0.1:8000/v1", api_key: str | None = None, **options):
    """llama.cpp, vLLM, LM Studio or any server with a /chat/completions endpoint."""
    def call(messages):
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else None
        body = {"model": model, "messages": messages, **options}
        return _post(f"{base_url}/chat/completions", body, headers)["choices"][0]["message"]["content"].strip()
    return call


def transformers(pipeline, **options):
    """A Hugging Face `text-generation` pipeline with a chat template."""
    options.setdefault("max_new_tokens", 256)

    def call(messages):
        output = pipeline(messages, return_full_text=False, **options)
        return output[0]["generated_text"].strip()
    return call


def anthropic(model: str, api_key: str | None = None, max_tokens: int = 512, **options):
    """Anthropic Messages API. The key is read from ANTHROPIC_API_KEY."""
    def call(messages):
        system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
        body = {"model": model, "max_tokens": max_tokens, "system": system,
                "messages": [m for m in messages if m["role"] != "system"], **options}
        headers = {"x-api-key": api_key or os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"}
        reply = _post("https://api.anthropic.com/v1/messages", body, headers)
        return "".join(b.get("text", "") for b in reply["content"]).strip()
    return call


def gemini(model: str, api_key: str | None = None, **options):
    """Gemini generateContent. The key is read from GEMINI_API_KEY and sent in a header."""
    def call(messages):
        system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
        body = {"contents": [{"role": "model" if m["role"] == "assistant" else "user",
                              "parts": [{"text": m["content"]}]} for m in messages if m["role"] != "system"],
                **options}
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        reply = _post(url, body, {"x-goog-api-key": api_key or os.environ["GEMINI_API_KEY"]})
        return "".join(p.get("text", "") for p in reply["candidates"][0]["content"]["parts"]).strip()
    return call
