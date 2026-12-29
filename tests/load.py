"""How many people can be interviewed at once? Real server processes and a real database, but a made-up model that answers
every call after a fixed time. So this measures Batonlane, not the model. pytest does not run it.

    uv run python tests/load.py --people 100 --servers 2 --threads 16 --seconds 2

Everyone says one sentence at the same moment, then asks for the answer once a second, like the page does. Each turn needs
two calls to the model: one to read a skill, one to answer. With `--steps`, everyone does a step on the web page instead: one
call to the model, one to another system over MCP, and an answer that is written word by word.
"""

import argparse
import asyncio
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

import httpx
import psycopg
import uvicorn
from fastmcp import FastMCP

ADMIN_DSN = os.environ.get("BATONLANE_TEST_DSN", "postgresql://postgres@localhost:5433/postgres")
SKILL = "---\nname: test-planner\ndescription: Writes a test plan for a build\n---\nWrite a test plan."
LOOK = "---\nname: look-around\ndescription: Looks at the lab\nmetadata:\n  batonlane-connections: lab\n---\nLook."


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Model:
    """An OpenAI-compatible server, just enough of it."""

    def __init__(self, seconds: float):
        self.seconds, self.now, self.most, self.calls = seconds, 0, 0, 0

    async def __call__(self, scope, receive, send):
        body, more = b"", True
        while more:
            part = await receive()
            body, more = body + part.get("body", b""), part.get("more_body", False)
        asked = json.loads(body)
        messages = asked["messages"]
        self.calls += 1
        self.now += 1
        self.most = max(self.most, self.now)
        await asyncio.sleep(self.seconds)
        self.now -= 1
        if asked.get("stream"):
            return await self.step(messages, send)
        if messages[-1]["role"] == "tool":
            me = set(re.findall(r"I am (u\w+)", json.dumps(messages)))
            name, args = (
                "reply",
                {
                    "message": f"Hello {' '.join(me)}",
                    "options": [{"label": "Yes", "suggested": True}],
                    "changes": [],
                },
            )
        else:
            name, args = "read_skill", {"name": "test-planner"}
        call = {
            "id": uuid.uuid4().hex,
            "type": "function",
            "function": {"name": name, "arguments": json.dumps(args)},
        }
        message = {"role": "assistant", "content": None, "tool_calls": [call]}
        choice = {"index": 0, "message": message, "finish_reason": "tool_calls"}
        answer = {"id": "x", "object": "chat.completion", "created": 1, "model": "fake", "choices": [choice]}
        head = [(b"content-type", b"application/json")]
        await send({"type": "http.response.start", "status": 200, "headers": head})
        await send({"type": "http.response.body", "body": json.dumps(answer).encode()})

    async def step(self, messages, send):
        head = [(b"content-type", b"text/event-stream")]
        await send({"type": "http.response.start", "status": 200, "headers": head})
        if messages[-1]["role"] == "tool":
            me = re.search(r"They are (u\w+)", json.dumps(messages))[1]
            pieces = [{"content": w} for w in ("Hello", " ", me)]
        else:
            call = {"index": 0, "id": uuid.uuid4().hex, "type": "function"}
            pieces = [{"tool_calls": [call | {"function": {"name": "lab_look", "arguments": "{}"}}]}]
        base = {"id": "x", "object": "chat.completion.chunk", "created": 1, "model": "fake"}
        for i, piece in enumerate([*pieces, {}]):
            end = None if i < len(pieces) else "tool_calls" if "tool_calls" in pieces[0] else "stop"
            data = base | {"choices": [{"index": 0, "delta": piece, "finish_reason": end}]}
            await send(
                {
                    "type": "http.response.body",
                    "body": f"data: {json.dumps(data)}\n\n".encode(),
                    "more_body": True,
                }
            )
        await send({"type": "http.response.body", "body": b"data: [DONE]\n\n"})


def lab(port: int) -> uvicorn.Server:
    """Another system with one tool."""
    mcp = FastMCP("lab")

    @mcp.tool
    async def look() -> str:
        await asyncio.sleep(0.2)
        return "all benches are free"

    return uvicorn.Server(uvicorn.Config(mcp.http_app(), port=port, log_level="error"))


def used(pid: int) -> tuple[float, float]:
    """Seconds of CPU, and the most memory in MB, of one process (Linux)."""
    try:
        fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        peak = re.search(r"VmHWM:\s+(\d+)", Path(f"/proc/{pid}/status").read_text())
        return (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK"), int(peak[1]) / 1024
    except (OSError, TypeError):
        return 0.0, 0.0


def middle(values: list[float], part: float) -> float:
    return sorted(values)[min(len(values) - 1, int(len(values) * part))]


async def main(a) -> bool:
    model, model_port = Model(a.seconds), free_port()
    fake = uvicorn.Server(uvicorn.Config(model, port=model_port, lifespan="off", log_level="error"))
    serving = asyncio.create_task(fake.serve())
    name = "batonlane_load_" + uuid.uuid4().hex[:8]
    with psycopg.connect(ADMIN_DSN, autocommit=True) as c:
        c.execute(f"CREATE DATABASE {name}")
    lab_port, folder = free_port(), tempfile.TemporaryDirectory()
    other = lab(lab_port)
    if a.steps:
        serving = asyncio.gather(serving, asyncio.create_task(other.serve()))
    file = Path(folder.name) / "connections.yaml"
    file.write_text(
        f"[{{name: lab, url: 'http://127.0.0.1:{lab_port}/mcp', identity: service, limit: 100, tools: {{look: read}}}}]"
    )
    env = {
        **os.environ,
        "BATONLANE_CONNECTIONS_FILE": str(file),
        "BATONLANE_RUN_CONCURRENCY": str(a.threads),
        "PYTHONPATH": str(Path(__file__).parents[1] / "server"),
        "BATONLANE_DATABASE_URL": ADMIN_DSN.rsplit("/", 1)[0] + "/" + name,
        "BATONLANE_ADMIN_TOKEN": "admin-token",
        "BATONLANE_LLM_URL": f"http://127.0.0.1:{model_port}/v1",
        "BATONLANE_LLM_MODEL": "fake",
        "BATONLANE_LLM_CONCURRENCY": str(a.threads),
    }
    ports, servers = [free_port() for _ in range(a.servers)], []
    try:
        for p in ports:
            servers.append(
                subprocess.Popen(  # noqa: ASYNC220 (it only starts them)
                    [sys.executable, "-m", "uvicorn", "batonlane_server.main:app", "--port", str(p), "--log-level", "error"],
                    env=env,
                )
            )  # fmt: skip
        # Shorter than the 5 seconds after which uvicorn closes one, or a request meets a connection that is just closing.
        limits = httpx.Limits(max_connections=None, keepalive_expiry=2)
        async with httpx.AsyncClient(timeout=60, limits=limits, trust_env=False) as web:
            for p in ports:
                for _ in range(200):
                    try:
                        if (await web.get(f"http://127.0.0.1:{p}/readyz")).status_code == 200:
                            break
                    except httpx.TransportError:
                        pass
                    await asyncio.sleep(0.1)
            slow: list[float] = []

            async def ask(i: int, who: str, method: str, path: str, body=None):
                # Another server for every request: none of them may keep anything to itself.
                ask.n = getattr(ask, "n", 0) + 1
                url, began = f"http://127.0.0.1:{ports[ask.n % len(ports)]}/v1{path}", time.monotonic()
                r = await web.request(method, url, json=body, headers={"Authorization": f"Bearer {who}"})
                slow.append(time.monotonic() - began)
                assert r.status_code < 300, f"{r.status_code}: {r.text}"
                return r.json()

            for skill in (SKILL, LOOK):
                await ask(0, "admin-token", "POST", "/skills", {"body": skill})
            people = []
            for i in range(a.people):
                me = "u" + uuid.uuid4().hex[:8]
                made = await ask(i, "admin-token", "POST", "/tokens", {"principal": me, "scopes": ["work"]})
                if a.steps:  # only people in a browser may do this
                    with psycopg.connect(env["BATONLANE_DATABASE_URL"]) as c:
                        c.execute("UPDATE tokens SET kind='session' WHERE principal=%s", (me,))
                    step = {"key": "a", "title": "Look", "skill": "look-around"}
                    case = await ask(i, made["token"], "POST", "/cases", {"title": "t", "steps": [step]})
                    people.append((me, made["token"], case["tickets"][0]["id"]))
                    continue
                draft = await ask(i, made["token"], "POST", "/designs", {})
                people.append((me, made["token"], draft["id"]))
            slow.clear()
            before = [used(s.pid)[0] for s in servers]

            async def interview(i: int, me: str, token: str, draft: str) -> tuple[float, bool]:
                began = time.monotonic()
                await ask(i, token, "POST", f"/designs/{draft}/say", {"text": f"I am {me}"})
                while True:
                    await asyncio.sleep(1)
                    d = await ask(i, token, "GET", f"/designs/{draft}")
                    if not d["thinking"]:
                        return time.monotonic() - began, d["messages"][-1]["text"] == f"Hello {me}"

            async def step(i: int, me: str, token: str, ticket: str) -> tuple[float, bool]:
                began = time.monotonic()
                r = await ask(i, token, "POST", f"/tickets/{ticket}/run", {})
                while r["state"] == "thinking":
                    await asyncio.sleep(0.7)
                    r = await ask(i, token, "GET", f"/runs/{r['id']}")
                return time.monotonic() - began, r["messages"][-1]["text"] == f"Hello {me}"

            talk = step if a.steps else interview
            done = await asyncio.gather(*(talk(i, *p) for i, p in enumerate(people)))
            usage = [used(s.pid) for s in servers]
        waits, right = [w for w, _ in done], sum(ok for _, ok in done)
        cpu = sum(u[0] - b for u, b in zip(usage, before, strict=True))
        print(
            f"{a.people} people, {a.servers} server(s) with {a.threads} threads, {a.seconds:g} s per model call\n"
            f"  got their own answer: {right} of {a.people}\n"
            f"  waited for the answer: half {middle(waits, 0.5):.1f} s, 95% {middle(waits, 0.95):.1f} s, longest {max(waits):.1f} s\n"
            f"  model: {model.calls} calls, at most {model.most} at once\n"
            f"  requests of the page: 95% within {middle(slow, 0.95) * 1000:.0f} ms, longest {max(slow) * 1000:.0f} ms\n"
            f"  servers: {cpu / a.people * 1000:.0f} ms of CPU per person, at most {max(u[1] for u in usage):.0f} MB"
        )
        return right == a.people
    finally:
        for s in servers:
            s.kill()
            s.wait()
        fake.should_exit = other.should_exit = True
        await serving
        with psycopg.connect(ADMIN_DSN, autocommit=True) as c:
            c.execute(f"DROP DATABASE {name} WITH (FORCE)")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--people", type=int, default=50)
    p.add_argument("--steps", action="store_true", help="steps on the web page instead of interviews")
    p.add_argument("--servers", type=int, default=1)
    p.add_argument(
        "--threads",
        type=int,
        default=16,
        help="BATONLANE_LLM_CONCURRENCY, or BATONLANE_RUN_CONCURRENCY, of each server",
    )
    p.add_argument("--seconds", type=float, default=2, help="how long the made-up model takes for one call")
    sys.exit(0 if asyncio.run(main(p.parse_args())) else 1)
