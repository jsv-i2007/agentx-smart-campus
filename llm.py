"""
Thin wrapper around the Groq chat-completions API (OpenAI-compatible, free tier).
Swap GROQ_BASE_URL/GROQ_MODEL in config.py to point at any other
OpenAI-compatible free provider without touching the rest of the code.
"""
import json
import requests
import config


class LLMError(Exception):
    pass


def chat_completion(messages, tools=None, tool_choice="auto", temperature=0.3):
    """
    Calls the LLM with optional function/tool definitions.
    Returns the raw 'message' dict from the API response
    (may contain 'content' and/or 'tool_calls').
    """
    if not config.GROQ_API_KEY:
        raise LLMError(
            "GROQ_API_KEY is not set. Add it to your .env file. "
            "Get a free key at https://console.groq.com/keys"
        )

    headers = {
        "Authorization": f"Bearer {config.GROQ_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": config.GROQ_MODEL,
        "messages": messages,
        "temperature": temperature,
    }
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = tool_choice

    resp = requests.post(
        f"{config.GROQ_BASE_URL}/chat/completions",
        headers=headers,
        data=json.dumps(payload),
        timeout=60,
    )
    if resp.status_code != 200:
        raise LLMError(f"LLM call failed ({resp.status_code}): {resp.text[:500]}")

    data = resp.json()
    return data["choices"][0]["message"]
