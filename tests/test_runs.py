"""Doing a step on the web page: a made-up model, a real MCP server, and everything in between."""

import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

import jwt
import psycopg
import pytest
import uvicorn
import yaml
from batonlane_server import catalog, config, connections, db, following, runs, service, work, workflow
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.server.dependencies import get_http_headers
from playwright.sync_api import expect

from .conftest import User, free_port
from .test_builder_page import page_as  # noqa: F401  a fixture
from .test_work import servers  # noqa: F401  a fixture

EXAMPLES = Path(__file__).parents[1] / "examples"


class Lab:
    """Another system. It writes down who did what, and can be told to behave badly."""

    def __init__(self):
        self.started, self.callers, self.slow, self.now, self.most = [], [], 0.0, 0, 0
        self.answer = threading.Event()
        self.answer.set()

    def who(self):
        token = get_http_headers(include={"authorization"})["authorization"].removeprefix("Bearer ")
        if token == "shared-secret":
            return "shared"
        keys = jwt.PyJWKSet.from_dict(connections.public_keys())
        kid = jwt.get_unverified_header(token)["kid"]
        claims = jwt.decode(token, keys[kid].key, ["ES256"], audience=self.url, issuer="batonlane")
        assert claims["exp"] - claims["iat"] == 300
        self.callers.append((claims["sub"], claims["ticket"]))
        return claims["sub"]

    def serve(self):
        mcp = FastMCP("lab")

        @mcp.tool
        def list_benches() -> str:
            self.now += 1
            self.most = max(self.most, self.now)
            time.sleep(self.slow)
            self.now -= 1
            return f"bench-1 is free for {self.who()}"

        @mcp.tool
        def big_log() -> str:
            return "begin " + "x" * 30_000 + " the end"

        @mcp.tool
        def start_run(suite: str) -> dict:
            if suite == "broken":
                raise ToolError("there is no such suite")
            self.started.append((self.who(), suite))
            self.answer.wait(20)
            return {"run_id": f"run-{len(self.started)}"}

        @mcp.tool
        def check_spec(name: str, content: str, more: list[str] | None = None) -> str:
            self.received.append((name, content, more))
            return f"{len(content)} characters of {name}"

        @mcp.tool
        def run_status(run_id: str) -> dict:
            self.who()
            if self.state == "down":
                raise ToolError("down for repair")
            return {"state": self.state, "run": run_id}

        @mcp.tool
        def wipe_bench() -> str:
            raise AssertionError("an administrator did not allow this one")

        port = free_port()
        self.url = f"http://127.0.0.1:{port}/mcp"
        server = uvicorn.Server(uvicorn.Config(mcp.http_app(), port=port, log_level="warning"))
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        while not server.started:
            time.sleep(0.05)
        return server


@pytest.fixture(scope="module")
def lab_server():
    lab = Lab()
    server = lab.serve()
    yield lab
    server.should_exit = True


@pytest.fixture
def lab(api, lab_server, tool_model, monkeypatch, tmp_path):
    lab_server.__dict__.update(started=[], received=[], callers=[], slow=0.0, now=0, most=0, state="running")
    lab_server.answer.set()
    key = ec.generate_private_key(ec.SECP256R1())
    pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())  # fmt: skip
    (tmp_path / "key.pem").write_bytes(pem)
    skills = tmp_path / "skills"
    write_skill(skills / "bench-runner", "bench-runner", "lab")
    (skills / "bench-runner" / "suites.md").write_text("The nightly suite is called nightly-2.")
    write_skill(skills / "scripted", "scripted", "lab")
    (skills / "scripted" / "run.sh").write_text("true")
    write_skill(skills / "elsewhere", "elsewhere", "moon")
    monkeypatch.setattr(config, "SIGNING_KEY_FILE", str(tmp_path / "key.pem"))
    monkeypatch.setattr(config, "CONNECTIONS_FILE", str(tmp_path / "connections.yaml"))
    monkeypatch.setattr(config, "CATALOG_DIR", str(skills))
    catalog.sync()

    def connect(**more):
        tools = {"list_benches": "read", "big_log": "read", "start_run": "confirm", "check_spec": "confirm"}
        x = {"name": "lab", "url": lab_server.url, "identity": "signed", "tools": tools, **more}
        (tmp_path / "connections.yaml").write_text(yaml.safe_dump([x]))
        connections._read = None

    connect()
    lab_server.connect = connect
    yield lab_server
    lab_server.answer.set()


def write_skill(folder, name, needs):
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: Runs a suite on the bench\nmetadata:\n  batonlane-connections: {needs}\n---\nStart the suite."
    )


@pytest.fixture
def person(api):
    """Someone who is signed in on the web page."""

    def make(name=None, scopes=("work", "approve")):
        name = name or "u" + uuid.uuid4().hex[:8]
        secret = "s_" + uuid.uuid4().hex
        with db.tx() as c:
            c.execute(
                """INSERT INTO tokens(token_hash, principal, label, scopes, projects, kind, expires_at)
                   VALUES (%s,%s,'',%s,'{*}','session', now() + interval '1 hour')""",
                (service._hash(secret), name, list(scopes)),
            )
        u = User(api, secret)
        u.name = name
        return u

    return make


def begin(u, skill="bench-runner", **step):
    steps = [
        {"key": "run", "title": "Run the suite", "skill": skill, "deliver": "The result", **step},
        {"key": "report", "title": "Report", "needs": ["run"]},
    ]
    case = u("POST", "/cases", {"title": "t", "steps": steps}, 201)
    return case["tickets"][0]["id"]


def settled(u, run, seconds=15):
    end = time.monotonic() + seconds
    while (r := u("GET", f"/runs/{run['id']}"))["state"] == "thinking":
        assert time.monotonic() < end, r
        time.sleep(0.05)
    return r


def go(u, tid, **body):
    return settled(u, u("POST", f"/tickets/{tid}/run", body))


HAND_OVER = [("hand_over", {"summary": "38 of 40 pass", "risks": ["two are flaky"]})]


def heard(body):
    """What a tool answered last."""
    return [m["content"] for m in body["messages"] if m["role"] == "tool"]


def test_a_step_from_start_to_handoff(lab, person, tool_model):
    u = person()
    tid = begin(u, instructions="Use nightly-2")
    tool_model.answers = [
        [("lab_list_benches", {}), ("read_skill_file", {"path": "suites.md"})],
        [("lab_start_run", {"suite": "nightly-2"})],
        HAND_OVER,
    ]
    r = go(u, tid)
    assert r["state"] == "confirming" and lab.started == []
    asked = r["calls"][-1]
    assert (asked["connection"], asked["tool"], asked["args"], asked["state"]) == ("lab", "start_run", {"suite": "nightly-2"}, "asked")  # fmt: skip
    seen = tool_model.asked[0][2]
    offered = {t["function"]["name"] for t in seen["tools"]}
    assert "lab_start_run" in offered and "lab_wipe_bench" not in offered
    text = json.dumps(seen["messages"])
    assert "Start the suite." in text and "Use nightly-2" in text and "Report" in text
    assert f"bench-1 is free for {u.name}" in heard(tool_model.asked[1][2])[0]
    assert "nightly-2" in heard(tool_model.asked[1][2])[1]

    u("POST", f"/runs/{r['id']}/decide", {"decisions": [{"n": asked["n"], "do": "yes"}]})
    r = settled(u, r)
    assert lab.started == [(u.name, "nightly-2")] and set(lab.callers) == {(u.name, tid)}
    assert r["state"] == "review" and r["handoff"]["summary"] == "38 of 40 pass"
    assert "run-1" in heard(tool_model.asked[2][2])[-1]
    assert "role" in tool_model.asked[2][2]["messages"][0]
    done = u("POST", f"/runs/{r['id']}/done", {"handoff": {**r["handoff"], "summary": "39 of 40 pass"}})
    assert done["state"] == "done"
    t = u("GET", f"/tickets/{tid}")
    assert t["handoff"]["summary"] == "39 of 40 pass" and t["skill_version"]
    log = u("GET", f"/cases/{t['case_id']}/events")
    action = next(e for e in log if e["type"] == "ticket.action")
    assert action["data"]["approved_by"] == u.name and "nightly-2" in action["data"]["text"]
    assert action["platform"] == "batonlane-web" and any(e["type"] == "ticket.lookup" for e in log)


def test_a_refusal_reaches_the_agent_and_nothing_else(lab, person, tool_model):
    u = person()
    tool_model.answers = [
        [("lab_start_run", {"suite": "a"}), ("lab_start_run", {"suite": "b"}), ("lab_list_benches", {})],
        "Then only b.",
    ]
    r = go(u, begin(u))
    first, second = (x for x in r["calls"] if x["state"] == "asked")
    path = f"/runs/{r['id']}/decide"
    u("POST", path, {"decisions": [{"n": first["n"], "do": "yes"}]}, 409)  # all of it, or nothing
    u("POST", path, {"decisions": [{"n": first["n"], "do": "already"}, {"n": second["n"], "do": "yes"}]}, 422)
    u("POST", path, {"decisions": [{"n": first["n"], "do": "no", "reason": "a is broken"}, {"n": second["n"], "do": "yes"}]})  # fmt: skip
    r = settled(u, r)
    assert r["state"] == "asking" and r["messages"][-1]["text"] == "Then only b."
    assert lab.started == [(u.name, "b")] and len(lab.callers) == 2  # the look-up was not repeated
    said = heard(tool_model.asked[1][2])
    assert "a is broken" in said[0] and "run-1" in said[1] and "bench-1" in said[2]


def test_an_agents_token_can_neither_run_nor_approve(lab, person, user, tool_model):
    u = person()
    tool_model.answers = [[("lab_start_run", {"suite": "a"})]]
    r = go(u, begin(u))
    agent_ = user(u.name)
    for method, path, body in [
        ("GET", f"/runs/{r['id']}", None),
        ("POST", f"/runs/{r['id']}/decide", {"decisions": [{"n": r["calls"][-1]["n"], "do": "yes"}]}),
        ("POST", f"/runs/{r['id']}/say", {"text": "x"}),
        ("POST", f"/tickets/{r['ticket_id']}/run", {}),
    ]:
        agent_(method, path, body, 403)
    other = person()
    other("GET", f"/runs/{r['id']}", status=404)
    assert lab.started == []


def test_steps_that_cannot_be_done_here_say_why(lab, person, tool_model, monkeypatch):
    u = person()
    for skill, why in [("scripted", "runs scripts"), ("elsewhere", "'moon'"), ("nowhere", "not in the catalog")]:  # fmt: skip
        tid = begin(u, skill)
        assert why in u("POST", f"/tickets/{tid}/run", {}, 422)["detail"]
        assert why in next(t for t in u("GET", "/tickets?mine=true&state=ready") + u("GET", "/tickets?state=ready&mine=false") if t["id"] == tid).get("not_here", why)  # fmt: skip
    by_hand = begin(u, None, by="person")
    assert "by hand" in u("POST", f"/tickets/{by_hand}/run", {}, 422)["detail"]
    lab.connect(projects=["secret"])
    assert "project" in u("POST", f"/tickets/{begin(u)}/run", {}, 422)["detail"]
    lab.connect(tools={"start_run": "always"})
    assert "mistake" in u("POST", f"/tickets/{begin(u)}/run", {}, 422)["detail"]
    lab.connect()
    monkeypatch.setattr(config, "LLM_TOOLS", "off")
    assert "language model" in u("POST", f"/tickets/{begin(u)}/run", {}, 422)["detail"]


def test_what_must_be_attached_is_attached(lab, person, tool_model):
    u = person()
    tid = begin(u, outputs=["run.log"])
    tool_model.answers = [
        [("lab_big_log", {})],
        HAND_OVER,
        lambda body: [("attach_result", {"number": int(heard(body)[0].split("result number ")[1].split(",")[0]), "name": "run.log"})],
        HAND_OVER,
    ]  # fmt: skip
    r = go(u, tid)
    assert r["state"] == "review", r
    assert "nothing is attached as run.log" in json.dumps(tool_model.asked[2][2]["messages"])
    assert len(heard(tool_model.asked[1][2])[0]) < 13_000 and "the end" in heard(tool_model.asked[1][2])[0]
    case = u("GET", "/cases/" + u("GET", f"/tickets/{tid}")["case_id"])
    assert [(a["name"], a["size"]) for a in case["artifacts"]] == [("run.log", 30_014)]


def test_the_text_shows_while_it_is_written_and_can_be_stopped(lab, person, tool_model):
    u = person()
    tool_model.pace = 0.1
    tool_model.answers = [" ".join(f"word{i}" for i in range(100)), "Fine, shorter."]
    r = u("POST", f"/tickets/{begin(u)}/run", {})
    while not (now := u("GET", f"/runs/{r['id']}"))["live"]:
        time.sleep(0.05)
    assert now["live"].startswith("word0") and "word99" not in now["live"]
    r = u("POST", f"/runs/{r['id']}/stop")
    assert r["state"] == "asking" and r["messages"][-1]["stopped"] and r["messages"][-2]["text"].startswith("word0")  # fmt: skip
    tool_model.pace = 0
    u("POST", f"/runs/{r['id']}/say", {"text": "shorter please"})
    r = settled(u, r)
    assert r["messages"][-1]["text"] == "Fine, shorter."
    assert "shorter please" in json.dumps(tool_model.asked[1][2]["messages"][-1])


def test_the_person_can_speak_while_the_agent_works(lab, person, tool_model):
    u = person()
    lab.slow = 1.0
    tool_model.answers = [[("lab_list_benches", {})], "Bench 2 then."]
    r = u("POST", f"/tickets/{begin(u)}/run", {})
    while not u("GET", f"/runs/{r['id']}")["calls"]:
        time.sleep(0.05)
    u("POST", f"/runs/{r['id']}/say", {"text": "use bench 2"})
    r = settled(u, r)
    assert "use bench 2" in json.dumps(tool_model.asked[1][2]["messages"][-1])
    assert [m["text"] for m in r["messages"]] == ["use bench 2", "Bench 2 then."]
    assert len(tool_model.asked) == 2


def test_saying_something_instead_of_deciding_refuses(lab, person, tool_model):
    u = person()
    tool_model.answers = [[("lab_start_run", {"suite": "a"})], "What else?"]
    r = go(u, begin(u))
    u("POST", f"/runs/{r['id']}/say", {"text": "wait, which build?"})
    r = settled(u, r)
    assert r["calls"][0]["state"] == "denied" and lab.started == []
    messages = tool_model.asked[1][2]["messages"]
    assert "Not done" in heard(tool_model.asked[1][2])[0] and "which build" in json.dumps(messages[-1])


def test_a_refused_call_and_a_dead_model_are_told_apart(lab, person, tool_model):
    u = person()
    tool_model.answers = [[("lab_start_run", {"suite": "broken"})], (500, "overloaded"), "There is no such suite."]  # fmt: skip
    r = go(u, begin(u))
    u("POST", f"/runs/{r['id']}/decide", {"decisions": [{"n": r["calls"][0]["n"], "do": "yes"}]})
    r = settled(u, r)
    assert r["calls"][0]["state"] == "failed" and "no such suite" in r["calls"][0]["result"]
    assert r["state"] == "problem" and r["messages"][-1]["error"] and "500" in r["messages"][-1]["text"]
    u("POST", f"/runs/{r['id']}/again")
    r = settled(u, r)
    assert r["state"] == "asking" and r["messages"][-1]["text"] == "There is no such suite."


def test_a_change_without_an_answer_is_never_repeated_by_itself(lab, person, tool_model, monkeypatch):
    monkeypatch.setattr(config, "CALL_SECONDS", 1.0)
    u = person()
    tool_model.answers = [[("lab_start_run", {"suite": "a"})], "ok", [("lab_start_run", {"suite": "b"})], "ok"]  # fmt: skip
    r = go(u, begin(u))
    lab.answer.clear()
    n = r["calls"][0]["n"]
    u("POST", f"/runs/{r['id']}/decide", {"decisions": [{"n": n, "do": "yes"}]})
    r = settled(u, r)
    assert r["state"] == "confirming" and r["calls"][0]["state"] == "unknown" and len(lab.started) == 1
    lab.answer.set()
    u("POST", f"/runs/{r['id']}/decide", {"decisions": [{"n": n, "do": "already"}]})
    r = settled(u, r)
    assert len(lab.started) == 1 and "has been done" in heard(tool_model.asked[1][2])[0]
    # And once more, where the person wants it done again.
    u("POST", f"/runs/{r['id']}/say", {"text": "now b"})
    r = settled(u, r)
    n = r["calls"][-1]["n"]
    with db.tx() as c:  # as if a server had died after it sent the call
        c.execute("UPDATE run_calls SET state='started' WHERE n=%s", (n,))
        c.execute("UPDATE runs SET state='thinking' WHERE id=%s", (r["id"],))
        work.add(c, "run", r["id"], u.name)
    work.wake()
    r = settled(u, r)
    assert r["calls"][-1]["state"] == "unknown" and len(lab.started) == 1
    u("POST", f"/runs/{r['id']}/decide", {"decisions": [{"n": n, "do": "yes"}]})
    assert settled(u, r)["calls"][-1]["state"] == "done" and len(lab.started) == 2


def test_leaving_and_coming_back(lab, person, user, tool_model, monkeypatch):
    u = person()
    tid = begin(u)
    tool_model.answers = [
        [("lab_start_run", {"suite": "a"})],
        [("lab_start_run", {"suite": "b"})],
        "Good, I see what happened.",
    ]
    r = go(u, tid)
    u("POST", f"/runs/{r['id']}/decide", {"decisions": [{"n": r["calls"][0]["n"], "do": "yes"}]})
    r = settled(u, r)
    with monkeypatch.context() as m:
        m.setattr(config, "RUN_WAIT_HOURS", 0)
        runs.tidy()
    t = u("GET", f"/tickets/{tid}")
    assert t["state"] == "ready" and "do not repeat" in t["notes"][-1]["text"] and '"a"' in t["notes"][-1]["text"]  # fmt: skip
    assert u("GET", f"/runs/{r['id']}")["state"] == "left"
    u("POST", f"/runs/{r['id']}/say", {"text": "x"}, 409)
    # Back again, and nobody else was there: the same question still waits.
    r = u("POST", f"/tickets/{tid}/run", {})
    assert r["state"] == "confirming" and r["calls"][-1]["state"] == "asked" and len(tool_model.asked) == 2
    # The person's own agent takes over, and the page notices.
    mine = user(u.name)
    lease = mine("POST", f"/tickets/{tid}/claim", {"takeover": True})["lease"]
    assert u("GET", f"/runs/{r['id']}")["state"] == "left"
    u("POST", f"/runs/{r['id']}/decide", {"decisions": [{"n": r["calls"][-1]["n"], "do": "yes"}]}, 409)
    mine("POST", f"/tickets/{tid}/note", {"lease": lease, "text": "I restarted the bench"})
    # And back to the page, where the agent hears what happened meanwhile.
    u("POST", f"/tickets/{tid}/run", {}, 409)
    r = go(u, tid, takeover=True)
    assert r["messages"][-1]["text"] == "Good, I see what happened." and r["calls"][-1]["state"] == "denied"
    assert "I restarted the bench" in json.dumps(tool_model.asked[2][2]["messages"][-1])
    assert len(lab.started) == 1


def test_a_review_that_sends_it_back(lab, person, tool_model):
    u, boss = person(), person()
    tid = begin(u, gate={"after": True})
    tool_model.answers = [HAND_OVER, "I will look at the two failures."]
    r = go(u, tid)
    assert u("POST", f"/runs/{r['id']}/done", {"handoff": r["handoff"]})["state"] == "review"
    boss("POST", f"/tickets/{tid}/decision", {"approve": False, "comment": "Explain the failures"})
    r = go(u, tid)
    assert r["state"] == "asking" and r["handoff"] is None
    assert "Explain the failures" in json.dumps(tool_model.asked[1][2]["messages"][-1])


def test_a_connection_is_not_flooded(lab, person, tool_model):
    lab.connect(limit=1)
    lab.slow = 0.4
    people = [person() for _ in range(3)]
    tool_model.answers = [[("lab_list_benches", {})]] * 3 + ["ok"] * 3
    found = [u("POST", f"/tickets/{begin(u)}/run", {}) for u in people]
    for u, r in zip(people, found, strict=True):
        r = settled(u, r)
        assert f"free for {u.name}" in r["calls"][0]["result"]
    assert lab.most == 1


def test_the_limits_and_a_shared_account(lab, person, tool_model, monkeypatch):
    u = person()
    monkeypatch.setenv("LAB_TOKEN", "shared-secret")
    lab.connect(identity="service", token_env="LAB_TOKEN")
    monkeypatch.setattr(config, "RUN_MAX_CALLS", 2)
    monkeypatch.setattr(config, "RUN_OPEN", 1)
    tool_model.answers = [[("lab_list_benches", {})]] * 2 + ["Done."]
    r = go(u, begin(u))
    assert "free for shared" in r["calls"][0]["result"]
    assert r["state"] == "asking" and r["messages"][-1]["limit"] and r["usage"]["calls"] == 2
    assert "1 steps open" in u("POST", f"/tickets/{begin(u)}/run", {}, 409)["detail"]
    u("POST", f"/runs/{r['id']}/say", {"text": "go on"})
    assert settled(u, r)["messages"][-1]["text"] == "Done."
    assert [x["id"] for x in u("GET", "/runs")] == [r["id"]]
    u("POST", f"/runs/{r['id']}/leave", {"text": "Enough for today"})
    assert u("GET", f"/tickets/{r['ticket_id']}")["state"] == "ready" and u("GET", "/runs") == []


def test_a_system_that_is_down_and_an_account_that_is_gone(lab, person, tool_model):
    u = person()
    lab.connect(url="http://127.0.0.1:9/mcp", audience=lab.url)
    r = go(u, begin(u))
    assert r["state"] == "problem" and "'lab' does not answer" in r["messages"][-1]["text"]
    lab.connect()
    with db.tx() as c:
        c.execute("UPDATE runs SET state='thinking' WHERE id=%s", (r["id"],))
        c.execute("UPDATE tokens SET scopes='{}' WHERE principal=%s", (u.name,))
        work.add(c, "run", r["id"], u.name)
    work.wake()
    r = settled(u, r)
    assert "may not work" in r["messages"][-1]["text"] and tool_model.asked == []


LONG = {
    "tools": {"start_run": "confirm", "run_status": "read", "list_benches": "read"},
    "jobs": {"start_run": {"id": "run_id", "status": "run_status", "done": ["finished", "failed"]}},
}


def ask_now(run):
    """Do not wait a minute for the next question to the other system, but for its answer."""
    with db.tx() as c:
        c.execute("UPDATE run_jobs SET next_at=now(), asked_at=NULL WHERE run_id=%s", (run["id"],))
    following.look()
    end = time.monotonic() + 10
    while True:
        with db.tx() as c:
            if not c.execute("SELECT 1 FROM jobs WHERE kind='follow'").fetchone():
                return
        assert time.monotonic() < end
        time.sleep(0.05)


def followed(u, run):
    ask_now(run)
    return settled(u, run)


def approve(u, r):
    asked = [{"n": x["n"], "do": "yes"} for x in r["calls"] if x["state"] == "asked"]
    return settled(u, u("POST", f"/runs/{r['id']}/decide", {"decisions": asked}))


def test_long_work_wakes_the_agent_when_it_is_over(lab, person, tool_model):
    lab.connect(**LONG)
    u = person()
    tid = begin(u)
    tool_model.answers = [[("lab_start_run", {"suite": "a"})], HAND_OVER, "I wait for run-1.", HAND_OVER]
    r = approve(u, go(u, tid))
    assert "follows run-1" in heard(tool_model.asked[1][2])[-1]
    assert "run-1 is not over yet" in json.dumps(tool_model.asked[2][2]["messages"])
    assert r["state"] == "asking" and r["jobs"][0]["job"] == "run-1"
    # The person is away for days. The step stays theirs, and no model is called.
    with db.tx() as c:
        c.execute("UPDATE runs SET updated_at=now() - interval '2 days' WHERE id=%s", (r["id"],))
        c.execute("UPDATE tickets SET lease_expires_at=now() + interval '1 minute' WHERE id=%s", (tid,))
    runs.tidy()
    r = followed(u, r)
    assert r["state"] == "asking" and '"running"' in r["jobs"][0]["status"] and len(tool_model.asked) == 3
    with db.tx() as c:
        left = "SELECT lease_expires_at > now() + interval '1 hour' AS ok FROM tickets WHERE id=%s"
        assert c.execute(left, (tid,)).fetchone()["ok"]
    lab.state = "finished"
    r = followed(u, r)
    assert r["state"] == "review" and r["jobs"] == [] and set(lab.callers) == {(u.name, tid)}
    assert r["messages"][-1]["job"] == {
        "id": "run-1",
        "connection": "lab",
        "system": "lab",
        "over": "finished",
    }
    news = json.dumps(tool_model.asked[3][2]["messages"][-1])
    assert "run-1" in news and "finished" in news and "not from the person" in news


def test_long_work_that_cannot_be_followed(lab, person, tool_model, monkeypatch):
    lab.connect(**LONG)
    monkeypatch.setattr(following, "MISSES", 2)
    u = person()
    tool_model.answers = [
        [("lab_start_run", {"suite": "a"})], "Waiting.",
        [("lab_start_run", {"suite": "b"})], "I see.",
        [("lab_start_run", {"suite": "c"})], "Waiting.", "Then not.",
    ]  # fmt: skip
    r = approve(u, go(u, begin(u)))
    u("POST", f"/runs/{r['id']}/say", {"text": "and b"})
    r = settled(u, r)
    lab.state = "down"
    r = followed(u, r)
    assert r["state"] == "confirming" and len(r["jobs"]) == 1  # one miss is nothing
    r = followed(u, r)  # the person has to decide something else first, and is not interrupted
    assert r["state"] == "confirming" and r["messages"][-1]["job"]["over"] == "unreachable"
    n = len(tool_model.asked)
    r = approve(u, r)
    assert "cannot be followed" in json.dumps(tool_model.asked[n][2]["messages"][-1])
    lab.state = "running"
    u("POST", f"/runs/{r['id']}/say", {"text": "and c"})
    r = approve(u, settled(u, r))
    with db.tx() as c:
        c.execute("UPDATE run_jobs SET until=now() WHERE run_id=%s", (r["id"],))
    r = followed(u, r)
    assert r["messages"][-1]["text"] == "Then not." and r["jobs"] == []
    lab.connect(tools={"start_run": "confirm"}, jobs=LONG["jobs"])
    assert "run_status" in u("POST", f"/tickets/{begin(u)}/run", {}, 422)["detail"]


def test_an_agent_that_takes_over_learns_what_was_done(lab, person, user, tool_model):
    lab.connect(**LONG)
    u = person()
    tid = begin(u)
    tool_model.answers = [[("lab_start_run", {"suite": "a"})], "Waiting.", "Good."]
    r = approve(u, go(u, tid))
    got = user(u.name)("POST", f"/tickets/{tid}/claim", {"takeover": True})
    note_ = got["ticket"]["notes"][-1]["text"]
    assert "do not repeat" in note_ and '{"suite": "a"}' in note_ and "lab: run-1, from start_run" in note_
    n = len(lab.callers)
    ask_now(r)  # it is in other hands now, so nobody asks
    assert len(lab.callers) == n
    r = go(u, tid, takeover=True)
    lab.state = "finished"
    tool_model.answers = ["It is over."]
    assert followed(u, r)["messages"][-1]["text"] == "It is over."


def test_a_file_from_the_person(lab, person, user, tool_model):
    u = person()
    r = go(u, begin(u))
    a = u.api.put(f"/v1/runs/{r['id']}/files/spec%201.txt", content=b"bench 9 only", headers=u.headers)
    assert a.status_code == 201, a.text
    other = person()
    assert u.api.put(f"/v1/runs/{r['id']}/files/x", content=b"", headers=other.headers).status_code == 404
    tool_model.answers = [[("read_file", {"id": a.json()["id"]})], "Bench 9."]
    u("POST", f"/runs/{r['id']}/say", {"text": f"see {a.json()['id']}"})
    r = settled(u, r)
    assert "bench 9 only" in heard(tool_model.asked[-1][2])[-1]


def test_a_long_conversation_gets_lighter(lab, person, tool_model, monkeypatch):
    u = person()
    tool_model.answers = [[("lab_big_log", {})], "Read."] + ["Yes."] * 7
    r = go(u, begin(u))
    monkeypatch.setattr(config, "RUN_HISTORY", 5000)
    for _ in range(7):
        u("POST", f"/runs/{r['id']}/say", {"text": "ok?"})
        r = settled(u, r)
    first, last = heard(tool_model.asked[1][2])[0], heard(tool_model.asked[-1][2])[0]
    assert len(first) > 10_000 and len(last) < 1000 and f"read_result {r['calls'][0]['n']} " in last


def test_the_public_key_is_public(api, lab):
    key = api.get("/.well-known/jwks.json").json()["keys"][0]
    assert key["kty"] == "EC" and "d" not in key


def test_a_server_dies_while_a_change_is_on_its_way(lab, servers, tool_model):  # noqa: F811
    """Two real servers. The second one goes on, and asks instead of sending the change again."""
    tool_model.answers = [[("lab_start_run", {"suite": "a"})], "Good."]
    settings = {f"BATONLANE_{k}": getattr(config, k) for k in ("CONNECTIONS_FILE", "SIGNING_KEY_FILE", "CATALOG_DIR")}  # fmt: skip
    first, web = servers(**settings)
    secret = "s_" + uuid.uuid4().hex
    with psycopg.connect(servers.dsn) as c:
        c.execute(
            """INSERT INTO tokens(token_hash, principal, label, scopes, projects, kind)
               VALUES (%s,'ann','','{work}','{*}','session')""",
            (service._hash(secret),),
        )

    class Client:
        def request(self, method, path, json, headers):
            return self.web.request(method, path, json=json, headers=headers)

    client = Client()
    client.web = web
    ann = User(client, secret)
    r = go(ann, begin(ann))
    lab.answer.clear()
    n = r["calls"][0]["n"]
    ann("POST", f"/runs/{r['id']}/decide", {"decisions": [{"n": n, "do": "yes"}]})
    while not lab.started:
        time.sleep(0.05)
    _, client.web = servers(**settings)
    first.kill()
    r = settled(ann, r)
    assert r["state"] == "confirming" and r["calls"][0]["state"] == "unknown" and len(lab.started) == 1
    lab.answer.set()
    ann("POST", f"/runs/{r['id']}/decide", {"decisions": [{"n": n, "do": "already"}]})
    r = settled(ann, r)
    assert r["messages"][-1]["text"] == "Good." and len(lab.started) == 1


def test_the_page(lab, page_as, tool_model):  # noqa: F811
    """A whole step in the browser: talk, look at a tool, refuse, approve, correct the handoff, go on."""
    page = page_as("alice")
    lead = page.request
    made = lead.post(page.url.split("/#")[0] + "/v1/cases", data={"title": "Check the build", "steps": [
        {"key": "run", "title": "Run the suite", "skill": "bench-runner", "outputs": []},
        {"key": "report", "title": "Report", "needs": ["run"]},
        {"key": "script", "title": "Scripted", "skill": "scripted"},
    ]}, headers={"X-Batonlane-Platform": "dashboard"})  # fmt: skip
    assert made.ok, made.text()
    case = made.json()
    nasty = "<img src=x onerror=\"document.title='owned'\"> **bold** `code`"
    tool_model.answers = [
        [("lab_list_benches", {})],
        nasty,
        [("lab_start_run", {"suite": "a"}), ("lab_start_run", {"suite": "b"})],
        HAND_OVER,
        "Let us write the report.",
    ]
    page.goto(page.url.split("#")[0] + "#/cases/" + case["id"])
    page.locator(".node", has_text="Scripted").click()
    expect(page.locator("main")).to_contain_text("runs scripts")
    page.locator(".node", has_text="Run the suite").click()
    page.get_by_role("button", name="Do it here").first.click()
    log = page.locator("#run-log")
    expect(log.locator(".bubble b")).to_have_text("bold")
    expect(log).to_contain_text("<img src=x")
    page.locator(".call summary").click()
    expect(page.locator(".call pre")).to_contain_text("bench-1 is free for alice")
    page.locator("#run-say").fill("both suites")
    page.locator("#run-say").press("Enter")
    card = page.locator("#run-ask .confirm")
    expect(card).to_contain_text("Approve and do it (2)")
    card.get_by_role("checkbox").first.uncheck()
    page.locator("#run-why").fill("a is broken")
    card.get_by_role("button", name="Approve and do it (1)").click()
    expect(page.locator("#ho-summary")).to_have_value("38 of 40 pass")
    assert lab.started == [("alice", "b")]
    page.locator("#ho-summary").fill("39 of 40 pass")
    page.wait_for_timeout(5500)  # what was typed survives the next look at the server
    expect(page.locator("#ho-summary")).to_have_value("39 of 40 pass")
    page.get_by_role("button", name="Finish this step").click()
    page.get_by_role("button", name="Go on with the next step: Report").click()
    expect(page.locator("h1")).to_have_text("Report")
    expect(page.locator("#run-step")).to_contain_text("39 of 40 pass")
    expect(log).to_contain_text("Let us write the report.")
    page.locator("input[type=file]").set_input_files(
        {"name": "notes.txt", "mimeType": "text/plain", "buffer": b"see bench 9"}
    )
    expect(page.locator("#run-say")).to_have_value(re.compile(r"I attached notes\.txt \(A-\d+\)\."))
    expect(page.locator("#run-step")).to_contain_text("notes.txt")
    page.locator("#run-actions").get_by_role("button", name="Give it back").click()
    tool_model.answers = ["The draft is half done."]
    page.get_by_role("button", name="Let the agent write it").click()
    expect(page.locator("#run-note")).to_have_value("The draft is half done.")
    page.locator("#run-note").press_sequentially(" Ask Bob.")
    page.locator("#run-ask").get_by_role("button", name="Give it back").click()
    expect(page.locator("#run-ask")).to_contain_text("it was given back")
    expect(page.locator("#run-note")).to_have_count(0)
    page.reload()
    page.get_by_role("button", name="Go on here").click()
    expect(page.locator("#run-form")).to_be_visible()
    assert page.title() != "owned"


def test_the_page_in_chinese_while_it_works(lab, page_as, tool_model):  # noqa: F811
    page = page_as("bob", lang="zh-TW")
    made = page.request.post(page.url.split("/#")[0] + "/v1/cases", data={"title": "x", "steps": [
        {"key": "run", "title": "執行測試", "skill": "bench-runner"}]}, headers={"X-Batonlane-Platform": "dashboard"})  # fmt: skip
    tool_model.pace = 0.1
    tool_model.answers = [" ".join(f"字{i}" for i in range(150)), "好"]
    page.goto(page.url.split("#")[0] + "#/cases/" + made.json()["id"])
    page.get_by_role("button", name="在這裡執行").click()
    expect(page.locator(".live")).to_contain_text("字5")
    page.get_by_role("button", name="中斷").click()
    expect(page.locator("#run-log")).to_contain_text("你中斷了 agent。")
    tool_model.pace = 0
    page.locator("#run-say").fill("短一點")
    page.locator("#run-say").press("Enter")
    expect(page.locator(".bubble").last).to_contain_text("好")


def test_the_example_from_the_first_step_to_the_report(api, site, person, tool_model, monkeypatch, tmp_path):
    """examples/: three people hand a case on, and three systems hear from each of them by name."""
    key = tmp_path / "key.pem"
    env = {**os.environ, "BATONLANE_PORT": site.rsplit(":", 1)[1], "BATONLANE_PUBLIC_URL": connections.issuer(), "RUN_SECONDS": "0"}  # fmt: skip
    systems = subprocess.Popen([sys.executable, EXAMPLES / "made_up_systems.py", key], env=env)
    try:
        for port in (8101, 8102, 8103):
            end = time.monotonic() + 20
            while socket.socket().connect_ex(("127.0.0.1", port)):
                assert time.monotonic() < end and systems.poll() is None
                time.sleep(0.05)
        monkeypatch.setattr(config, "SIGNING_KEY_FILE", str(key))
        monkeypatch.setattr(config, "CONNECTIONS_FILE", str(EXAMPLES / "connections.yaml"))
        monkeypatch.setattr(config, "CATALOG_DIR", str(EXAMPLES / "skills"))
        catalog.sync()
        ann, ben, eve = person(), person(), person()
        wf = workflow.parse((EXAMPLES / "workflows/build-check.yaml").read_text())
        steps = [s.model_dump(exclude_none=True) for s in workflow.render(wf, {"build": "b7"})]
        case = ann("POST", "/cases", {"title": "b7", "steps": steps}, 201)
        ids = [t["id"] for t in case["tickets"]]

        def number(body):
            return int(heard(body)[-1].split("result number ")[1].split(",")[0])

        def work_on(u, tid):
            r = go(u, tid)
            while r["state"] == "confirming":
                asked = [{"n": x["n"], "do": "yes"} for x in r["calls"] if x["state"] == "asked"]
                r = settled(u, u("POST", f"/runs/{r['id']}/decide", {"decisions": asked}))
            if r["jobs"]:
                r = followed(u, r)
            assert r["state"] == "review", r
            u("POST", f"/runs/{r['id']}/done", {"handoff": r["handoff"]})
            return r

        def says(text):
            return [("hand_over", {"summary": text})]

        tool_model.answers = [
            [("lab_list_benches", {})],
            [("lab_start_run", {"build": "b7", "suite": "nightly"})],
            "I wait for run-1.",
            [("lab_run_log", {"run_id": "run-1"})],
            lambda body: [("attach_result", {"number": number(body), "name": "run.log"})],
            says("run-1: 38 of 40 pass"),
        ]
        r = work_on(ann, ids[0])
        assert '"passed": 38' in json.dumps(tool_model.asked[3][2]["messages"][-1]).replace('\\"', '"')

        tool_model.asked.clear()
        tool_model.answers = [
            [("issues_find_issues", {"text": "login"}), ("lab_run_log", {"run_id": "run-1"})],
            [("issues_create_issue", {"title": "Login slow", "description": "x", "owner": "ann"})],
            says("Both failures: BUG-2"),
        ]
        r = work_on(ben, ids[1])
        assert "run-1: 38 of 40 pass" in json.dumps(tool_model.asked[0][2]["messages"])
        assert "BUG-2" in r["calls"][-1]["result"] and ben.name in r["calls"][-1]["result"]

        tool_model.asked.clear()
        tool_model.answers = [
            [("reports_publish_report", {"title": "b7", "text": "Not ready"})],
            says("https://reports.example.com/1"),
        ]
        work_on(eve, ids[2])
        assert "BUG-2" in json.dumps(tool_model.asked[0][2]["messages"])
        assert ann("GET", f"/tickets/{ids[2]}")["state"] == "review"
        ann("POST", f"/tickets/{ids[2]}/decision", {"approve": True, "comment": ""})
        assert ann("GET", f"/cases/{case['id']}")["state"] == "done"
    finally:
        systems.terminate()
        systems.wait(10)


def test_the_page_while_long_work_goes_on(lab, page_as, tool_model):  # noqa: F811
    lab.connect(**LONG)
    page = page_as("alice", lang="zh-TW")
    made = page.request.post(page.url.split("/#")[0] + "/v1/cases", data={"title": "x", "steps": [
        {"key": "run", "title": "執行測試", "skill": "bench-runner"}]}, headers={"X-Batonlane-Platform": "dashboard"})  # fmt: skip
    tool_model.answers = [[("lab_start_run", {"suite": "nightly"})], "我會等 run-1 跑完。", HAND_OVER]
    page.goto(page.url.split("#")[0] + "#/cases/" + made.json()["id"])
    page.get_by_role("button", name="在這裡執行").click()
    page.get_by_role("button", name=re.compile("^可以，")).click()
    waiting = page.locator("[data-job=run-1]")
    expect(waiting).to_contain_text("正在等 lab 的 run-1")
    run = {"id": page.url.rsplit("/", 1)[1]}
    ask_now(run)
    expect(waiting).to_contain_text("running", timeout=9000)  # the page looks every five seconds
    lab.state = "finished"
    ask_now(run)
    expect(page.locator("#ho-summary")).to_be_visible(timeout=9000)
    expect(page.locator("#run-log")).to_contain_text("lab 的 run-1 已經結束。")
    expect(waiting).to_have_count(0)
