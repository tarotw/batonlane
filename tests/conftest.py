import json
import os
import shutil
import socket
import subprocess
import threading
import time
import uuid
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import psycopg
import pytest
import uvicorn

ADMIN_DSN = os.environ.get("BATONLANE_TEST_DSN", "postgresql://postgres@localhost:5433/postgres")
DB = "batonlane_test_" + uuid.uuid4().hex[:8]
os.environ.update(
    BATONLANE_DATABASE_URL=ADMIN_DSN.rsplit("/", 1)[0] + "/" + DB,
    BATONLANE_ADMIN_TOKEN="admin-token",
    BATONLANE_WEBHOOK_URL="http://unused.invalid",
    BATONLANE_TICK_SECONDS="3600",
    BATONLANE_CATALOG_SECONDS="3600",
    BATONLANE_DB_POOL="20",
)


def pytest_collection_modifyitems(items):
    """Tests that call the agent directly come first: it starts an event loop of its own, and once a browser test has
    run, Playwright keeps one running in the main thread."""
    items.sort(key=lambda i: "tool_model" not in i.fixturenames or "browser" in i.fixturenames)


def one_at_a_time(tx):
    """A thread that holds a connection and asks for a second one stops every server that has many people at once: all
    connections are held by threads that wait for one more. With few people nobody notices, so the tests look for it."""
    mine = threading.local()

    @contextmanager
    def checked():
        assert not getattr(mine, "busy", False), "a transaction inside a transaction"
        mine.busy = True
        try:
            with tx() as c:
                yield c
        finally:
            mine.busy = False

    return checked


@pytest.fixture(scope="session")
def api():
    from batonlane_server import db
    from batonlane_server.main import app
    from fastapi.testclient import TestClient

    db.tx = one_at_a_time(db.tx)
    with psycopg.connect(ADMIN_DSN, autocommit=True) as c:
        c.execute(f"CREATE DATABASE {DB}")
    with TestClient(app) as client:
        yield client
    with psycopg.connect(ADMIN_DSN, autocommit=True) as c:
        c.execute(f"DROP DATABASE {DB} WITH (FORCE)")


@pytest.fixture(scope="session")
def site(api):
    """The address of the same app behind a real socket, for the browser and the command line client."""
    # `api` already runs the app's startup, so this second front end must not run it again.
    server = uvicorn.Server(uvicorn.Config(api.app, port=0, lifespan="off", log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    yield f"http://127.0.0.1:{server.servers[0].sockets[0].getsockname()[1]}"
    server.should_exit = True
    thread.join(10)


class User:
    def __init__(self, api, token):
        self.api, self.headers = api, {"Authorization": f"Bearer {token}"}

    def __call__(self, method, path, body=None, status=200):
        r = self.api.request(method, "/v1" + path, json=body, headers=self.headers)
        assert r.status_code == status, f"{r.status_code}: {r.text}"
        return r.json() if r.content else None


@pytest.fixture(scope="session")
def admin(api):
    return User(api, "admin-token")


@pytest.fixture
def user(api, admin):
    def make(name=None, scopes=("work",), projects=("*",)):
        name = name or "u" + uuid.uuid4().hex[:8]
        t = admin("POST", "/tokens", {"principal": name, "scopes": scopes, "projects": projects}, 201)
        u = User(api, t["token"])
        u.name = name
        return u

    return make


@pytest.fixture
def case(user):
    """Create a case in its own project and return (worker, case, tickets by key)."""

    def make(steps, **kw):
        project = "p" + uuid.uuid4().hex[:8]
        w = user(projects=[project])
        c = w("POST", "/cases", {"project": project, "title": "t", "steps": steps, **kw}, 201)
        return w, c, {t["key"]: t["id"] for t in c["tickets"]}

    return make


@pytest.fixture(scope="session")
def browser():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get("BATONLANE_TEST_CHROMIUM"))
        yield b
        b.close()


# --- a real directory with made-up people, the one from compose.demo.yaml ---

DEMO = Path(__file__).parents[1] / "deploy/demo/ldap"
SLAPD = shutil.which("slapd", path=os.environ["PATH"] + ":/usr/sbin")


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="session")
def ldap_server(tmp_path_factory):
    """Addresses without and with TLS, and the folder with the certificate."""
    if not SLAPD:
        pytest.skip("needs OpenLDAP's slapd (Debian and Ubuntu: apt install slapd)")
    folder, tls = tmp_path_factory.mktemp("ldap"), tmp_path_factory.mktemp("tls")
    subprocess.run(
        ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", "/CN=localhost",
         "-addext", "subjectAltName=DNS:localhost", "-keyout", tls / "key.pem", "-out", tls / "cert.pem"],
        check=True, capture_output=True,
    )  # fmt: skip
    plain, secure = f"ldap://localhost:{free_port()}", f"ldaps://localhost:{free_port()}"
    env = {**os.environ, "DEMO_LDAP_TLS": str(tls)}
    p = subprocess.Popen([DEMO / "start.sh", folder, f"{plain} {secure}"], env=env)
    for _ in range(100):
        try:
            socket.create_connection(("localhost", int(plain.rsplit(":", 1)[1])), 1).close()
            break
        except OSError:
            assert p.poll() is None, "slapd did not start"
            time.sleep(0.1)
    yield plain, secure, tls
    p.terminate()
    p.wait(10)


@pytest.fixture
def company(api, ldap_server, monkeypatch):
    """Turns on signing in with the directory. Bob is a lead, Alice is not, Carol may not use Batonlane."""
    from batonlane_server import config, db

    for name, value in {
        "LDAP_URL": ldap_server[0],
        "LDAP_BIND_DN": "cn=lookup,dc=example,dc=com",
        "LDAP_BIND_PASSWORD": "lookup-demo",
        "LDAP_BASE_DN": "ou=people,dc=example,dc=com",
        "LDAP_ROLES": [
            {"group": "batonlane-users", "scopes": ["work"], "projects": ["*"]},
            {"group": "cn=batonlane-leads,ou=groups,dc=example,dc=com", "scopes": ["approve"]},
        ],
    }.items():
        monkeypatch.setattr(config, name, value)
    with db.tx() as c:
        c.execute("DELETE FROM login_failures")
    return config


# --- a language model that says what the test tells it to, behind a real HTTP server ---


def as_response(message: dict) -> dict:
    """The same answer, the way OpenAI's Responses API writes it."""
    done = {"status": "completed"}
    out = [
        {"type": "reasoning", "id": "rs_" + uuid.uuid4().hex, "summary": [], "encrypted_content": "secret"}
    ]
    for t in message.get("tool_calls", []):
        out.append(
            {"type": "function_call", "id": "fc_" + t["id"], "call_id": t["id"], **t["function"], **done}
        )
    if message["content"]:
        text = {"type": "output_text", "text": message["content"], "annotations": []}
        out.append({"type": "message", "id": "m", "role": "assistant", "content": [text], **done})
    return {"id": "r", "object": "response", "created_at": 1, "model": "fake", "output": out, **done,
            "parallel_tool_calls": True, "tool_choice": "auto", "tools": []}  # fmt: skip


@pytest.fixture
def model(monkeypatch):
    """model.answers: each a dict (sent as JSON), a text, an HTTP status, or a function of the request body.

    A list is a turn in which the model calls tools: [("read_skill", {"name": "x"}), ...]. This model is not
    offered any; `tool_model` is.
    """
    from batonlane_server import config

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.server.asked.append((self.path, dict(self.headers), body))
            answer = self.server.answers.pop(0)
            answer = answer(body) if callable(answer) else answer
            status, error = answer if isinstance(answer, tuple) else (answer, "busy")
            status = status if isinstance(status, int) else 200
            if isinstance(answer, list):
                calls = [
                    {"id": uuid.uuid4().hex, "type": "function", "function": {"name": n, "arguments": json.dumps(a)}}
                    for n, a in answer
                ]  # fmt: skip
                message = {"role": "assistant", "content": None, "tool_calls": calls}
            else:
                text = answer if isinstance(answer, str) else json.dumps(answer, ensure_ascii=False)
                message = {"role": "assistant", "content": text}
            choice = {"index": 0, "message": message, "finish_reason": "stop"}
            good = {
                "id": "x",
                "object": "chat.completion",
                "created": 1,
                "model": "fake",
                "choices": [choice],
            }
            if self.path.endswith("/responses"):
                good = as_response(message)
            data = json.dumps(good if status == 200 else {"error": error})
            if status == 200 and body.get("stream"):
                return self.write_slowly(good)
            try:
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(data.encode())
            except OSError:
                pass  # the client gave up waiting

        def write_slowly(self, good):
            """In pieces, the way a model writes. Between two pieces it waits for `server.pace` seconds."""
            said = good["choices"][0]["message"]
            pieces = [{"role": "assistant", "content": ""}]
            pieces += [{"content": w + " "} for w in (said["content"] or "").split(" ") if w]
            pieces += [{"tool_calls": [{"index": i, **c}]} for i, c in enumerate(said.get("tool_calls", []))]
            chunk = {**good, "object": "chat.completion.chunk"}
            try:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                for piece in [*pieces, None]:
                    end = None if piece else "tool_calls" if said.get("tool_calls") else "stop"
                    chunk["choices"] = [{"index": 0, "delta": piece or {}, "finish_reason": end}]
                    self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
                    self.wfile.flush()
                    time.sleep(self.server.pace)
                self.wfile.write(b"data: [DONE]\n\n")
            except OSError:
                pass

        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.answers, server.asked, server.pace = [], [], 0
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(config, "LLM_URL", f"http://127.0.0.1:{server.server_port}/v1")
    monkeypatch.setattr(config, "LLM_MODEL", "fake")
    monkeypatch.setattr(config, "LLM_TOOLS", "off")
    yield server
    server.shutdown()


@pytest.fixture
def tool_model(model, monkeypatch):
    """The same model, offered tools."""
    from batonlane_server import agent, config

    monkeypatch.setattr(config, "LLM_TOOLS", "auto")
    monkeypatch.setattr(agent, "_no_tools_until", 0.0)
    return model
