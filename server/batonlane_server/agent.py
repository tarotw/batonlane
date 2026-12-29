"""Batonlane's own agent: a model that may look things up with tools before it answers.

This part knows nothing about interviews. It takes instructions, tools, guides (SKILL.md files that the model
opens when it needs them) and the form of the answer. `interviewer` and `helper` are its uses.

Nothing is kept between two runs, so any server can take the next one, for any person.
"""

import asyncio
import logging
import os
import ssl
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
os.environ.setdefault("PYDANTIC_AI_NO_VERSION_CHECK", "1")  # a company server does not call home

import httpx2
from openai import AsyncOpenAI
from pydantic import BaseModel
from pydantic_ai import Agent, ModelRetry, Tool, ToolOutput, UsageLimits, capture_run_messages
from pydantic_ai.exceptions import ModelAPIError, ModelHTTPError, UnexpectedModelBehavior, UsageLimitExceeded
from pydantic_ai.messages import ToolCallPart
from pydantic_ai.models.openai import OpenAIChatModel, OpenAIResponsesModel
from pydantic_ai.profiles.openai import OpenAIModelProfile
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.workspaces import LocalWorkspaceBackend
from pydantic_ai_harness import Skills

from . import config, llm
from .errors import Invalid

log = logging.getLogger("batonlane")
FORGET_SECONDS = 600
MAX_TEXT = 12_000  # characters of one text that a tool gives to the model
# What any OpenAI-compatible server understands. Chat templates of open models often refuse a system message that
# is not the one at the start, and some servers refuse `strict`.
PLAIN = OpenAIModelProfile(
    openai_chat_supports_multiple_system_messages=False,
    supports_inline_system_prompts=False,
    openai_supports_strict_tool_definition=False,
    openai_chat_function_tools_require_reasoning_off=False,  # `responses` decides that
)
_no_tools_until = 0.0  # a model without tools is not asked again for a while


class NoTools(Exception):
    """This model, or the server in front of it, does not do tool calls."""


class Unfinished(Exception):
    """The model kept working without a usable answer."""


@dataclass
class Result:
    output: Any
    calls: list[str]  # the names of the tools it used, in order, without the answer itself
    guides: list[str]  # the guides it opened
    repairs: int  # how often its answer had to go back


def usable() -> bool:
    return llm.configured() and config.LLM_TOOLS != "off" and time.monotonic() >= _no_tools_until


def responses() -> bool:
    """Whether to use the Responses API, which OpenAI's own reasoning models need for tools."""
    if config.LLM_API != "auto":
        return config.LLM_API == "responses"
    known = OpenAIProvider.model_profile(config.LLM_MODEL) or {}
    return bool(known.get("openai_chat_function_tools_require_reasoning_off"))


def extra() -> dict:
    """BATONLANE_LLM_EXTRA for this call. It is written for chat completions, and the other API has other names."""
    more = dict(config.LLM_EXTRA)
    if not responses():
        return {"extra_body": more}
    own = {"max_completion_tokens": "max_output_tokens", "max_tokens": "max_output_tokens"}
    settings = {"openai_reasoning_effort": e} if (e := more.pop("reasoning_effort", None)) else {}
    return {**settings, "extra_body": {own.get(k, k): v for k, v in more.items()}}


def client() -> AsyncOpenAI:
    """A connection to the model for one run. It never follows a redirect: that would carry the key to another place."""

    async def without_key(request):  # the library insists on a key, some servers insist on none
        if request.headers.get("Authorization") == "Bearer none":
            del request.headers["Authorization"]

    http = httpx2.AsyncClient(
        verify=ssl.create_default_context(),
        follow_redirects=False,
        timeout=config.LLM_TIMEOUT,
        event_hooks={"request": [without_key]},
    )
    return AsyncOpenAI(
        base_url=config.LLM_URL,
        api_key=config.LLM_API_KEY or "none",
        default_headers=config.LLM_HEADERS,
        max_retries=0,
        http_client=http,
    )


def in_words(e: ModelAPIError) -> str:
    """What went wrong between Batonlane and the model, for the person who waits."""
    if isinstance(e, ModelHTTPError):
        return f"The model server answered HTTP {e.status_code}: {str(e.body)[:500]}"
    if isinstance(e.__cause__, TimeoutError) or "timed out" in str(e).lower():
        return f"The model did not answer within {config.LLM_TIMEOUT:g} seconds."
    return f"The model server cannot be reached: {e}"


def model(client: AsyncOpenAI):
    provider = OpenAIProvider(openai_client=client)
    if responses():
        # Nothing stays with the model's provider: a run sends all it needs with every call.
        # Its thoughts are among that, encrypted. A gateway's own name for a model does not say that it has any.
        profile = OpenAIModelProfile(openai_supports_encrypted_reasoning_content=True)
        settings = {"openai_store": False}
        return OpenAIResponsesModel(config.LLM_MODEL, provider=provider, profile=profile, settings=settings)
    return OpenAIChatModel(config.LLM_MODEL, provider=provider, profile=PLAIN)


def guides(kind: str) -> list[Path]:
    """The folders with guides of one kind. What a company adds comes first, so it may replace a built-in one."""
    own = [Path(config.GUIDES_DIR) / kind] if config.GUIDES_DIR else []
    return [*own, Path(__file__).parent / "guides" / kind]


def clip(text: str) -> str:
    return text if len(text) <= MAX_TEXT else text[:MAX_TEXT] + "\n(the rest is left out)"


def seconds() -> float:
    """The longest one run may take."""
    return 3 * config.LLM_TIMEOUT


def run(
    instructions: str,
    prompt: str,
    answer: type[BaseModel],
    tools: Sequence[Callable] = (),
    guides: Sequence[Path] = (),
    check: Callable[[Any], None] = lambda _: None,
) -> Result:
    """Let the model work until it calls `reply` with an `answer` that `check` accepts.

    `check` raises Invalid with the reason, and the model gets one more try.
    """
    global _no_tools_until
    try:
        return asyncio.run(_run(instructions, prompt, answer, tools, guides, check))
    except NoTools as e:
        _no_tools_until = time.monotonic() + FORGET_SECONDS
        log.warning("the model cannot call tools, so it goes on without them: %s", e)
        raise


async def _run(instructions, prompt, answer, tools, guides, check) -> Result:
    repairs = 0

    def accept(output):
        nonlocal repairs
        try:
            check(output)
        except Invalid as e:
            repairs += 1
            raise ModelRetry(
                f"That could not be used: {str(e)[:2000]}. Nothing was changed. Reply again, corrected."
            ) from None
        return output

    async with client() as connected:
        # `keep_first`: a folder that comes earlier may replace a guide of a later one.
        shelf = guides and Skills(
            [str(g) for g in guides],
            workspace=LocalWorkspaceBackend(guides[-1]),
            duplicate_names="keep_first",
        )
        agent = Agent(
            model(connected),
            instructions=instructions,
            output_type=ToolOutput(answer, name="reply", description="Your answer. This ends your turn."),
            tools=[Tool(t) for t in tools],
            capabilities=[shelf] if guides else [],
            model_settings=extra(),
            retries=1,
        )
        agent.output_validator(accept)
        with capture_run_messages() as messages:
            try:
                done = await asyncio.wait_for(
                    agent.run(prompt, usage_limits=UsageLimits(request_limit=config.LLM_MAX_CALLS)),
                    seconds(),
                )
            except ModelHTTPError as e:
                said = str(e.body)[:500]
                if e.status_code in (400, 404, 405, 422, 501) and "tool" in said.lower():
                    raise NoTools(said) from None
                raise llm.ModelError(in_words(e)) from None
            except TimeoutError:
                raise llm.ModelError(
                    f"The model did not finish its answer within {seconds():g} seconds."
                ) from None
            except ModelAPIError as e:
                raise llm.ModelError(in_words(e)) from None
            except (UnexpectedModelBehavior, UsageLimitExceeded) as e:
                if not _calls(messages):
                    raise NoTools("it was offered tools, and answered without using one") from None
                raise Unfinished(str(e)[:300]) from None
    used = _calls(done.all_messages())
    return Result(
        done.output,
        [c.tool_name for c in used if c.tool_name not in ("reply", "load_capability")],
        [str(c.args_as_dict().get("id", "")) for c in used if c.tool_name == "load_capability"],
        repairs,
    )


def _calls(messages) -> list[ToolCallPart]:
    return [p for m in messages for p in m.parts if isinstance(p, ToolCallPart)]


class _Ready(BaseModel):
    word: str


def check() -> str:
    """Why the model cannot work with tools, or an empty text if it can. For llm_check."""

    def look_up_word() -> str:
        """The word to reply with."""
        return "ready"

    try:
        done = run("Call look_up_word, then reply with the word it gives you.", "Go.", _Ready, [look_up_word])
    except (NoTools, Unfinished, llm.ModelError) as e:
        return str(e)
    return (
        "" if done.calls and "ready" in done.output.word.lower() else "it did not use the tool it was given"
    )
