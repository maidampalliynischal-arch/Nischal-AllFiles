"""Shared chat logic used by Edith's voice and DOT web interfaces."""
import json
import os
import re
import urllib.error
import urllib.request

LLM_MODEL = os.environ.get("EDITH_LLM_MODEL", "llama3.2")
OLLAMA_CHAT_URL = os.environ.get(
    "EDITH_OLLAMA_CHAT_URL", "http://127.0.0.1:11434/api/chat"
)
SYSTEM_PROMPT = (
    "You are Edith, a smart, concise personal AI assistant. "
    "Reply in 1-3 short spoken sentences. No markdown, no lists."
)


class ChatBackendError(RuntimeError):
    """Raised when Edith cannot get a response from the local Ollama service."""


def new_history():
    return [{"role": "system", "content": SYSTEM_PROMPT}]


def ask_ollama(text, messages):
    """Send a question to the configured Ollama model and update its chat history."""
    messages.append({"role": "user", "content": text})
    if len(messages) > 21:
        del messages[1:3]

    payload = json.dumps(
        {"model": LLM_MODEL, "messages": messages, "stream": False}
    ).encode("utf-8")
    request = urllib.request.Request(
        OLLAMA_CHAT_URL,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            result = json.loads(response.read().decode("utf-8"))
        message = result.get("message")
        reply = message.get("content", "") if isinstance(message, dict) else ""
        reply = reply.strip() if isinstance(reply, str) else ""
        if not reply:
            raise ChatBackendError("Ollama returned an empty answer.")
    except ChatBackendError:
        messages.pop()
        raise
    except urllib.error.HTTPError as error:
        messages.pop()
        detail = error.read().decode("utf-8", errors="replace").strip()
        if detail:
            try:
                detail = json.loads(detail).get("error", detail)
            except (TypeError, ValueError):
                pass
        raise ChatBackendError(
            "Ollama returned HTTP {}{}.".format(
                error.code, ": " + detail if detail else ""
            )
        ) from error
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
        messages.pop()
        reason = getattr(error, "reason", error)
        raise ChatBackendError(str(reason)) from error

    messages.append({"role": "assistant", "content": reply})
    return re.sub(r"[*_#]", "", reply).replace(chr(96), "")