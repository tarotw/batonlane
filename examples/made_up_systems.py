"""Three made-up systems for trying steps on the web page: a lab, an issue tracker and a place for reports.

    uv run python examples/made_up_systems.py KEY.pem

Each is a small MCP server (ports 8101 to 8103) that checks who is calling, the way a system of your own should: the token
comes from Batonlane, is meant for this very server, and names the person. KEY.pem is Batonlane's signing key. It is
made if it is not there, and these servers do not read it: they get the public half from Batonlane.
Everything is kept in memory.
"""

import asyncio
import os
import sys
import time
from pathlib import Path

import jwt
import uvicorn
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from mcp.server import MCPServer
from mcp.server.mcpserver import Context

BATONLANE = "http://localhost:" + os.environ.get("BATONLANE_PORT", "8080")  # where the public key is
ISSUER = os.environ.get("BATONLANE_PUBLIC_URL", "batonlane")  # what Batonlane calls itself in the token
RUN_SECONDS = float(os.environ.get("RUN_SECONDS", "10"))
keys = jwt.PyJWKClient(BATONLANE + "/.well-known/jwks.json")


def caller(ctx: Context, port: int) -> str:
    """The person behind a call. A token for another system, an old one or one of somebody else's is refused."""
    token = (ctx.headers or {}).get("authorization", "").removeprefix("Bearer ")
    key = keys.get_signing_key_from_jwt(token).key
    claims = jwt.decode(
        token,
        key,
        algorithms=["ES256", "RS256"],
        audience=f"http://localhost:{port}/mcp",
        issuer=ISSUER,
        options={"require": ["exp", "sub"]},
    )
    return claims["sub"]


lab, issues, reports = MCPServer("lab"), MCPServer("issues"), MCPServer("reports")
runs: list[dict] = []
tracker = [{"id": "BUG-1", "title": "Login test times out", "owner": "ann"}]
published: list[dict] = []


@lab.tool()
def list_benches(ctx: Context) -> list[dict]:
    """The benches of the lab and whether they are free."""
    caller(ctx, 8101)
    busy = sum(time.time() < r["until"] for r in runs)
    return [{"bench": f"bench-{i + 1}", "free": i >= busy} for i in range(3)]


@lab.tool()
def start_run(build: str, suite: str, ctx: Context) -> dict:
    """Start a test suite for a build. Returns the id of the run."""
    who = caller(ctx, 8101)
    runs.append({"build": build, "suite": suite, "started_by": who, "until": time.time() + RUN_SECONDS})
    return {"run_id": f"run-{len(runs)}", "started_by": who}


@lab.tool()
def run_status(run_id: str, ctx: Context) -> dict:
    """Is a run finished, and how many tests passed?"""
    caller(ctx, 8101)
    run = _run(run_id)
    left = run["until"] - time.time()
    if left > 0:
        return {"state": "running", "seconds_left": round(left)}
    return {"state": "finished", "passed": 38, "failed": 2, "started_by": run["started_by"]}


@lab.tool()
def run_log(run_id: str, ctx: Context) -> str:
    """The log of a finished run."""
    caller(ctx, 8101)
    run = _run(run_id)
    lines = [f"test_{i:02} PASS" for i in range(1, 39)]
    lines += ["test_39 FAIL login: timeout after 30 s", "test_40 FAIL login: timeout after 30 s"]
    return f"{run['suite']} on {run['build']}\n" + "\n".join(lines)


def _run(run_id: str) -> dict:
    n = run_id.removeprefix("run-")
    if not n.isdigit() or not 0 < int(n) <= len(runs):
        raise ValueError(f"there is no run {run_id}")
    return runs[int(n) - 1]


@issues.tool()
def find_issues(text: str, ctx: Context) -> list[dict]:
    """Issues whose title has one of these words."""
    caller(ctx, 8102)
    words = text.lower().split()
    return [x for x in tracker if any(w in x["title"].lower() for w in words)]


@issues.tool()
def create_issue(title: str, description: str, owner: str, ctx: Context) -> dict:
    """File a new issue."""
    x = {"id": f"BUG-{len(tracker) + 1}", "title": title, "description": description, "owner": owner}
    tracker.append(x | {"reported_by": caller(ctx, 8102)})
    return tracker[-1]


@reports.tool()
def publish_report(title: str, text: str, ctx: Context) -> dict:
    """Publish a report for the whole team."""
    published.append({"title": title, "text": text, "author": caller(ctx, 8103)})
    return {"url": f"https://reports.example.com/{len(published)}"}


async def main(key_file: Path) -> None:
    if not key_file.exists():
        pem = ec.generate_private_key(ec.SECP256R1()).private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
        )
        key_file.write_bytes(pem)
        key_file.chmod(0o644)  # a made-up key. Yours is for the server alone
    await asyncio.gather(
        *(
            uvicorn.Server(
                uvicorn.Config(
                    x.streamable_http_app(host="127.0.0.1"), host="127.0.0.1", port=port, log_level="warning"
                )
            ).serve()
            for port, x in [(8101, lab), (8102, issues), (8103, reports)]
        )
    )


if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1])))
