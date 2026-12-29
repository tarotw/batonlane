"""Pydantic AI in seven small steps, each one a part of what Batonlane's agent does.

    uv run python examples/pydantic_ai_steps.py

It needs no language model: a function plays the model, so you see exactly what goes back and forth. To run the same steps
with a real model, set BATONLANE_LLM_URL, BATONLANE_LLM_MODEL and, if needed, BATONLANE_LLM_API_KEY.
The explanation is in docs/zh-TW/harness.md. The skills and people here are made up.
"""

import asyncio
import os
import tempfile
from pathlib import Path

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
os.environ.setdefault("PYDANTIC_AI_NO_VERSION_CHECK", "1")

from pydantic import BaseModel, Field
from pydantic_ai import Agent, ModelRetry, RunContext, Tool, ToolOutput, UsageLimits
from pydantic_ai.exceptions import UsageLimitExceeded
from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.workspaces import LocalWorkspaceBackend
from pydantic_ai_harness import Skills

SKILLS = {
    "test-planner": "Writes a test plan. Needs the build number.",
    "bench-runner": "Runs a plan on a bench.",
}


def model(*answers):
    """The model of one step: a real one if there is one, else a function that gives these answers in turn."""
    if os.environ.get("BATONLANE_LLM_URL"):
        from openai import AsyncOpenAI
        from pydantic_ai.models.openai import OpenAIChatModel
        from pydantic_ai.providers.openai import OpenAIProvider

        client = AsyncOpenAI(
            base_url=os.environ["BATONLANE_LLM_URL"],
            api_key=os.environ.get("BATONLANE_LLM_API_KEY") or "none",
        )
        return OpenAIChatModel(
            os.environ["BATONLANE_LLM_MODEL"], provider=OpenAIProvider(openai_client=client)
        )
    left = list(answers)

    def play(messages, info):
        part = left.pop(0) if len(left) > 1 else left[0]  # the last answer is repeated
        return ModelResponse(parts=[TextPart(part) if isinstance(part, str) else ToolCallPart(*part)])

    return FunctionModel(play)


def show(result) -> None:
    """The conversation as the library keeps it: one line for every part of every message."""
    for message in result.all_messages():
        for part in message.parts:
            what = getattr(part, "args", None) or getattr(part, "content", "")
            name = getattr(part, "tool_name", None) or ""
            print(f"  {message.kind:8} {part.part_kind:14} {name:15} {str(what)[:90]}")


# --- 1. a model with instructions ---


async def ask():
    agent = Agent(
        model("Who runs the plan?"), instructions="You interview people about their work. Ask one question."
    )
    result = await agent.run("I write a test plan for every new build.")
    show(result)
    print("  output:", result.output)


# --- 2. a tool: an ordinary function ---


def read_skill(name: str) -> str:
    """Read the instructions of one skill before you ask about it.

    Args:
        name: The exact name of the skill.
    """
    return SKILLS.get(name) or f"There is no skill '{name}'. There are: {', '.join(SKILLS)}"


async def look_up():
    agent = Agent(
        model(("read_skill", {"name": "test-planner"}), "Which build number does the plan start from?"),
        instructions="You interview people about their work. Look up the skill first. Ask one question.",
        tools=[Tool(read_skill)],
    )
    show(await agent.run("I write test plans with test-planner."))


# --- 3. an answer with a fixed form ---


class Reply(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    skill: str | None = None


async def fixed_form():
    agent = Agent(
        model(("reply", {"message": "Who runs the plan?", "skill": "test-planner"})),
        instructions="You interview people about their work. Ask one question, and name the skill it is about.",
        output_type=ToolOutput(Reply, name="reply", description="Your answer. This ends your turn."),
    )
    result = await agent.run("I write test plans with test-planner.")
    show(result)
    print("  output:", repr(result.output))


# --- 4. the program has the last word ---


async def checked():
    agent = Agent(
        model(
            ("reply", {"message": "Who runs it?", "skill": "bench-robot"}),
            ("reply", {"message": "Who runs it?", "skill": "bench-runner"}),
        ),
        instructions="You interview people about their work. Ask one question, and name the skill it is about.",
        output_type=ToolOutput(Reply, name="reply", description="Your answer. This ends your turn."),
        retries=1,
    )

    @agent.output_validator
    def accept(reply: Reply) -> Reply:
        if reply.skill and reply.skill not in SKILLS:
            raise ModelRetry(
                f"There is no skill '{reply.skill}'. There are: {', '.join(SKILLS)}. Reply again."
            )
        return reply

    show(await agent.run("Then the plan runs on a bench."))


# --- 5. guides that are opened when they are needed ---


async def guided():
    with tempfile.TemporaryDirectory() as folder:
        guide = Path(folder) / "hand-over"
        guide.mkdir()
        (guide / "SKILL.md").write_text(
            "---\nname: hand-over\ndescription: What to ask when someone else goes on.\n---\n"
            "Ask what the next person must find: files, numbers, decisions.\n"
        )
        agent = Agent(
            model(("load_capability", {"id": "hand-over"}), "What does Bob need from you to begin?"),
            instructions="You interview people about their work. Open a guide if one fits. Ask one question.",
            capabilities=[Skills([folder], workspace=LocalWorkspaceBackend(folder))],
        )
        show(await agent.run("After me, Bob takes over."))


# --- 6. limits ---


async def limited():
    agent = Agent(model(("read_skill", {"name": "test-planner"})), tools=[read_skill])
    try:
        await agent.run("Hello", usage_limits=UsageLimits(request_limit=3))
    except UsageLimitExceeded as e:
        print("  stopped:", e)


# --- 7. many people at once ---


async def many():
    """One agent for everybody. What belongs to one person travels in `deps`, never in the agent."""

    def my_team(ctx: RunContext[str]) -> str:
        """The team of the person who asks."""
        return f"team of {ctx.deps}"

    async def slow(messages, info):  # a model that takes half a second, and repeats what the tool told it
        await asyncio.sleep(0.5)
        last = messages[-1].parts[-1]
        return ModelResponse(
            parts=[TextPart(last.content) if last.part_kind == "tool-return" else ToolCallPart("my_team", {})]
        )

    agent, clock = Agent(FunctionModel(slow), deps_type=str, tools=[my_team]), asyncio.get_running_loop().time
    began = clock()
    results = await asyncio.gather(*(agent.run("Which team am I in?", deps=f"person {i}") for i in range(50)))
    right = sum(r.output == f"team of person {i}" for i, r in enumerate(results))
    print(f"  {right} of 50 got their own answer in {clock() - began:.1f} s, with 2 calls of 0.5 s each")


if __name__ == "__main__":
    for step in (ask, look_up, fixed_form, checked, guided, limited, many):
        print(f"\n{step.__name__}")
        asyncio.run(step())
