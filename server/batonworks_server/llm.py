"""One call to a language model behind an OpenAI-compatible address. Nothing else in Batonworks knows about models."""

import json
import urllib.error
import urllib.request

from . import config


class ModelError(Exception):
    """The model could not be used. The text is shown to the person, so it says what to do."""


class _StayHere(urllib.request.HTTPRedirectHandler):
    """Never follow a redirect: it would carry the key and the conversation to another place."""

    def redirect_request(self, *_):
        return None


def configured() -> bool:
    return bool(config.LLM_URL and config.LLM_MODEL)


def chat(messages: list[dict], schema: dict | None = None) -> str:
    """The model's answer as text. `schema` asks for JSON in the way BATONWORKS_LLM_FORMAT says the server can."""
    body = {"model": config.LLM_MODEL, "messages": messages, "stream": False, **config.LLM_EXTRA}
    if schema and config.LLM_FORMAT == "json_schema":
        body["response_format"] = {"type": "json_schema", "json_schema": {"name": "reply", "schema": schema}}
    elif schema and config.LLM_FORMAT == "json_object":
        body["response_format"] = {"type": "json_object"}
    headers = {"Content-Type": "application/json", **config.LLM_HEADERS}
    if config.LLM_API_KEY:
        headers["Authorization"] = f"Bearer {config.LLM_API_KEY}"
    req = urllib.request.Request(config.LLM_URL + "/chat/completions", json.dumps(body).encode(), headers)
    try:
        with urllib.request.build_opener(_StayHere).open(req, timeout=config.LLM_TIMEOUT) as r:
            data = json.loads(r.read())
        text = data["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as e:
        said = e.read(500).decode("utf-8", "replace")
        raise ModelError(f"The model server answered HTTP {e.code}: {said}") from None
    except TimeoutError:
        raise ModelError(f"The model did not answer within {config.LLM_TIMEOUT:g} seconds.") from None
    except OSError as e:
        raise ModelError(f"The model server cannot be reached: {getattr(e, 'reason', e)}") from None
    except (ValueError, KeyError, IndexError, TypeError):
        raise ModelError("The model server sent an answer that is not in the OpenAI format.") from None
    if not isinstance(text, str) or not text.strip():
        raise ModelError("The model sent an empty answer.")
    return text
