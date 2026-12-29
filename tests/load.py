"""How many people can be interviewed at once? Real server processes and a real database, but a made-up model that answers
every call after a fixed time. So this measures Batonlane, not the model. pytest does not run it.

    uv run python tests/load.py --people 100 --servers 2 --threads 16 --seconds 2

Everyone says one sentence at the same moment, then asks for the answer once a second, like the page does. Each turn needs
two calls to the model: one to read a skill, one to answer.
"""

import argparse
import asyncio
import json
import os
import re
import socket
import subprocess
import sys
import time
import uuid
from pathlib import Path

import httpx
import psycopg
import uvicorn

ADMIN_DSN = os.environ.get("BATONLANE_TEST_DSN", "postgresql://postgres@localhost:5433/postgres")
SKILL = "---\nname: test-planner\ndescription: Writes a test plan for a build\n---\nWrite a test plan."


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
        messages = json.loads(body)["messages"]
        self.calls += 1
        self.now += 1
        self.most = max(self.most, self.now)
        await asyncio.sleep(self.seconds)
        self.now -= 1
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
    env = {
        **os.environ,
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
        limits = httpx.Limits(max_connections=None)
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

            await ask(0, "admin-token", "POST", "/skills", {"body": SKILL})
            people = []
            for i in range(a.people):
                me = "u" + uuid.uuid4().hex[:8]
                made = await ask(i, "admin-token", "POST", "/tokens", {"principal": me, "scopes": ["work"]})
                draft = await ask(i, made["token"], "POST", "/designs", {})
                people.append((me, made["token"], draft["id"]))
            slow.clear()
            before = [used(s.pid)[0] for s in servers]

            async def talk(i: int, me: str, token: str, draft: str) -> tuple[float, bool]:
                began = time.monotonic()
                await ask(i, token, "POST", f"/designs/{draft}/say", {"text": f"I am {me}"})
                while True:
                    await asyncio.sleep(1)
                    d = await ask(i, token, "GET", f"/designs/{draft}")
                    if not d["thinking"]:
                        return time.monotonic() - began, d["messages"][-1]["text"] == f"Hello {me}"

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
        fake.should_exit = True
        await serving
        with psycopg.connect(ADMIN_DSN, autocommit=True) as c:
            c.execute(f"DROP DATABASE {name} WITH (FORCE)")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--people", type=int, default=50)
    p.add_argument("--servers", type=int, default=1)
    p.add_argument("--threads", type=int, default=16, help="BATONLANE_LLM_CONCURRENCY of each server")
    p.add_argument("--seconds", type=float, default=2, help="how long the made-up model takes for one call")
    sys.exit(0 if asyncio.run(main(p.parse_args())) else 1)
