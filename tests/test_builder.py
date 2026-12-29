"""The skill catalog, drafts, and what the finished workflow does to tickets."""

import base64
import io
import json
import os
import shutil
import subprocess
import tarfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
import yaml
from batonlane_server import catalog, config, grill, llm_check


def skill_md(name, description="Does things", extra=""):
    return f"---\nname: {name}\ndescription: {description}\n{extra}---\n\n# {name}\n"


@pytest.fixture
def folder(api, tmp_path, monkeypatch):
    """A shared folder as several teams would fill it."""
    root = tmp_path / "catalog"
    for path, text in {
        "team-a/planner/SKILL.md": skill_md("test-planner", "Write a test plan"),
        "team-a/planner/scripts/run.sh": "echo hi",
        "team-b/.claude/skills/runner/SKILL.md": skill_md(
            "bench-runner", "Run tests on the bench", "metadata:\n  owner: The Lab\n"
        ),
        "team-b/copy/SKILL.md": skill_md("test-planner"),
        "team-b/broken/SKILL.md": "no front matter",
        "team-b/.git/x/SKILL.md": skill_md("not-this-one"),
    }.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text)
    (root / "team-a/planner/link").symlink_to("/etc/passwd")
    monkeypatch.setattr(config, "CATALOG_DIR", str(root))
    catalog.sync()
    yield root
    root.rename(tmp_path / "gone")
    (tmp_path / "catalog").mkdir()
    catalog.sync()


def test_the_folder_becomes_a_catalog(folder, user):
    w = user()
    c = w("GET", "/skills")
    assert [(s["name"], s["owner"]) for s in c["skills"]] == [
        ("bench-runner", "The Lab"),
        ("test-planner", "team-a"),
    ]
    assert len(c["problems"]) == 2 and "already used by team-a/planner" in " ".join(c["problems"])
    (folder / "team-a/planner/SKILL.md").write_text(skill_md("test-planner", "Changed"))
    (folder / "team-b/.claude/skills/runner/SKILL.md").unlink()
    catalog.sync()
    assert [(s["name"], s["description"]) for s in w("GET", "/skills")["skills"]] == [
        ("test-planner", "Changed")
    ]


@pytest.fixture
def repository(folder, tmp_path, monkeypatch):
    """The same skills in a git repository, behind a server that wants a token. Returns git and the address."""

    def git(*args):
        me = ("-c", "user.name=t", "-c", "user.email=t@example.com")
        subprocess.run(["git", "-C", folder, *me, *args], check=True, capture_output=True)

    shutil.rmtree(folder / "team-b/.git")
    git("init", "-q", "-b", "main")
    git("add", ".")
    git("commit", "-qm", "first")
    wanted = "Basic " + base64.b64encode(b"oauth2:read-only").decode()

    class Git(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.headers.get("Authorization") != wanted:
                self.send_response(401)
                self.send_header("WWW-Authenticate", 'Basic realm="git"')
                self.send_header("Content-Length", "0")
                return self.end_headers()
            path, _, query = self.path.partition("?")
            env = {
                **os.environ, "GIT_PROJECT_ROOT": str(tmp_path), "GIT_HTTP_EXPORT_ALL": "1", "PATH_INFO": path,
                "QUERY_STRING": query, "REQUEST_METHOD": self.command, "REMOTE_USER": "t",
                "CONTENT_TYPE": self.headers.get("Content-Type", ""),
                "HTTP_CONTENT_ENCODING": self.headers.get("Content-Encoding", ""),
                "GIT_PROTOCOL": self.headers.get("Git-Protocol", ""),
            }  # fmt: skip
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            out = subprocess.run(
                ["git", "http-backend"], check=False, input=body, env=env, capture_output=True
            ).stdout
            head, _, rest = out.partition(b"\r\n\r\n")
            self.send_response(200)
            for line in head.decode().splitlines():
                self.send_header(*line.split(": ", 1))
            self.send_header("Content-Length", str(len(rest)))
            self.end_headers()
            self.wfile.write(rest)

        do_POST = do_GET

        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Git)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/catalog/.git"
    monkeypatch.setattr(catalog, "_checkout", None)
    monkeypatch.setattr(config, "CATALOG_DIR", "/not-used")
    monkeypatch.setattr(config, "CATALOG_GIT", url)
    monkeypatch.setattr(config, "CATALOG_GIT_TOKEN", "read-only")
    yield git
    server.shutdown()


def test_the_catalog_from_a_git_repository(repository, folder, user, monkeypatch):
    w = user()

    def names():
        catalog.sync()
        return [s["name"] for s in w("GET", "/skills")["skills"]]

    assert names() == ["bench-runner", "test-planner"]
    r = w.api.get("/v1/skills/test-planner/files", headers=w.headers)
    with tarfile.open(fileobj=io.BytesIO(r.content)) as tar:
        assert "scripts/run.sh" in tar.getnames()

    shutil.rmtree(folder / "team-b")
    (folder / "team-a/planner/SKILL.md").write_text(skill_md("planner-two"))
    assert names() == ["bench-runner", "test-planner"]  # not committed yet
    repository("add", "-A")
    repository("commit", "-qm", "second")
    assert names() == ["planner-two"]
    repository("checkout", "-qb", "next")
    (folder / "team-a/planner/SKILL.md").write_text(skill_md("from-a-branch"))
    repository("commit", "-qam", "third")
    repository("checkout", "-q", "main")
    assert names() == ["planner-two"]
    monkeypatch.setattr(config, "CATALOG_GIT_REF", "next")
    assert names() == ["from-a-branch"]

    before = w("GET", "/skills")["synced_at"]
    monkeypatch.setattr(config, "CATALOG_GIT_TOKEN", "revoked")
    assert names() == ["from-a-branch"]  # an old list is better than none
    c = w("GET", "/skills")
    assert "could not be read" in c["problems"][0] and "revoked" not in c["problems"][0]
    assert c["synced_at"] == before


def test_the_catalog_of_a_whole_company(repository, folder, user, admin):
    """Over 100 skills of many departments in one repository, some of them broken, and a week of changes."""
    data = yaml.safe_load(Path(llm_check.__file__).with_name("llm_check_hard.yaml").read_text())["skills"]
    for i, s in enumerate(data):  # departments keep them in different places
        at = folder / s["owner"] / ("skills" if i % 3 else "") / s["name"]
        at.mkdir(parents=True)
        (at / "SKILL.md").write_text(skill_md(s["name"], json.dumps(s["description"], ensure_ascii=False)))
    broken = {
        "lab-ops/no-text": "---\nname: no-text\n---\n",
        "lab-ops/no-head": "# Just a page\n",
        "tools/twice": skill_md("report-writer", "Another department has this name too"),
        "tools/bad-yaml": "---\nname: [\n---\n",
    }
    for path, text in broken.items():
        (folder / path).mkdir(parents=True)
        (folder / path / "SKILL.md").write_text(text)

    def commit():
        repository("add", "-A")
        repository("commit", "-qm", "x")
        catalog.sync()
        c = user()("GET", "/skills")
        return {s["name"]: s for s in c["skills"]}, c

    found, c = commit()
    assert set(found) == {s["name"] for s in data} | ({"test-planner", "bench-runner"} & set(found))
    assert found["bench-booking"]["owner"] == "lab-ops" and found["report-writer"]["owner"] == "reporting"
    assert sum(any(b in p for p in c["problems"]) for b in broken) == len(broken)

    # A workflow uses a skill, and then its department renames it, and another one says better what it does.
    steps = [{"key": "a", "title": "Book", "by": "agent", "skill": "bench-booking"}]
    text = yaml.safe_dump({"name": "books-a-bench", "steps": steps})
    saved = admin.api.post("/v1/workflows", content=text, headers=admin.headers).json()
    admin("POST", f"/workflows/books-a-bench/{saved['version']}/activate")
    moved = folder / "lab-ops/bench-calendar"
    shutil.move(next(folder.glob("lab-ops/**/bench-booking")), moved)
    (moved / "SKILL.md").write_text(skill_md("bench-calendar", "Book a bench in the lab calendar"))
    better = skill_md("log-parser", "Turn raw device logs into a table of events")
    (next(folder.glob("analysis/**/log-parser")) / "SKILL.md").write_text(better)
    found, c = commit()
    assert c["missing"] == ["bench-booking"] and "bench-calendar" in found
    assert found["log-parser"]["description"] == "Turn raw device logs into a table of events"
    assert catalog.match("raw logs into a table", list(found.values()))[0]["name"] == "log-parser"


def test_a_folder_that_disappears_does_not_empty_the_catalog(folder, user, monkeypatch):
    monkeypatch.setattr(config, "CATALOG_DIR", str(folder) + "-not-mounted")
    catalog.sync()
    c = user()("GET", "/skills")
    assert len(c["skills"]) == 2 and "not a folder" in c["problems"][0]


def test_installing_takes_the_files_but_no_links(folder, user):
    w = user()
    r = w.api.get("/v1/skills/test-planner/files", headers=w.headers)
    with tarfile.open(fileobj=io.BytesIO(r.content)) as tar:
        names = tar.getnames()
    assert sorted(names) == ["SKILL.md", "scripts/run.sh"]


def test_people_publish_their_own(folder, user):
    a, b = user(), user()
    a("POST", "/skills", {"body": skill_md("mine")}, 201)
    b("POST", "/skills", {"body": skill_md("mine")}, 403)
    a("POST", "/skills", {"body": skill_md("test-planner")}, 403)  # the folder owns that name
    a("POST", "/skills", {"body": "just text"}, 422)
    b("GET", "/skills/mine/files", status=404)
    b("DELETE", "/skills/mine", status=403)
    a("DELETE", "/skills/mine")


def finished(w, did):
    for _ in range(200):
        d = w("GET", f"/designs/{did}")
        if not d["thinking"]:
            return d
        time.sleep(0.02)
    raise AssertionError("still thinking")


PLAN = {"message": "Who runs it?", "options": [{"label": "bob", "suggested": True}],
        "changes": [{"op": "step", "title": "Plan {{build}}", "skill": "test-planner"}]}  # fmt: skip


def test_an_interview_with_a_model(folder, user, model, monkeypatch):
    monkeypatch.setattr(config, "LLM_API_KEY", "k")
    monkeypatch.setattr(config, "LLM_HEADERS", {"X-Team": "t"})
    monkeypatch.setattr(config, "LLM_EXTRA", {"temperature": 0})
    w = user()
    d = w("POST", "/designs", {"lang": "en"}, 201)
    assert d["mode"] == "llm" and d["messages"][0]["who"] == "batonlane"
    model.answers = [PLAN]
    assert w("POST", f"/designs/{d['id']}/say", {"text": "I test builds"})["thinking"]
    d = finished(w, d["id"])
    assert d["draft"]["steps"][0]["skill"] == "test-planner" and d["draft"]["inputs"] == ["build"]
    assert d["messages"][-1]["options"][0]["label"] == "bob"
    path, headers, body = model.asked[0]
    assert (
        path == "/v1/chat/completions" and headers["Authorization"] == "Bearer k" and headers["X-Team"] == "t"
    )
    assert body["temperature"] == 0 and body["response_format"] == {"type": "json_object"}
    assert "I test builds" in body["messages"][1]["content"]
    user()("GET", f"/designs/{d['id']}", status=404)  # a conversation is private


def test_editing_while_the_model_thinks_loses_nothing(folder, user, model):
    w, go = user(), threading.Event()
    d = w("POST", "/designs", {}, 201)

    def slow(_):
        go.wait(10)
        return PLAN

    model.answers = [slow]
    w("POST", f"/designs/{d['id']}/say", {"text": "hi"})
    w("POST", f"/designs/{d['id']}/say", {"text": "hello?"}, 409)
    edited = {**d["draft"], "description": "typed meanwhile", "steps": [{"key": "mine", "title": "My step"}]}
    d2 = w("PUT", f"/designs/{d['id']}", {"rev": d["rev"], "draft": edited})
    w("PUT", f"/designs/{d['id']}", {"rev": d["rev"], "draft": edited}, 409)  # an old page cannot overwrite
    go.set()
    d3 = finished(w, d["id"])
    assert d3["rev"] > d2["rev"] and d3["draft"]["description"] == "typed meanwhile"
    assert [s["title"] for s in d3["draft"]["steps"]] == ["My step", "Plan {{build}}"]


def test_when_the_model_fails(folder, user, model, monkeypatch):
    monkeypatch.setattr(config, "LLM_TIMEOUT", 0.3)
    w = user()
    did = w("POST", "/designs", {}, 201)["id"]

    def last():
        return finished(w, did)["messages"][-1]

    model.answers = [500]
    w("POST", f"/designs/{did}/say", {"text": "Check builds"})
    assert last()["error"] and "HTTP 500" in last()["text"]
    model.answers = [lambda _: time.sleep(1) or PLAN]
    w("POST", f"/designs/{did}/again", {})
    assert "did not answer" in last()["text"]
    model.answers = ["no json", "still none"]
    w("POST", f"/designs/{did}/again", {})
    assert "twice" in last()["text"]
    model.answers = [PLAN]
    w("POST", f"/designs/{did}/again", {})
    d = finished(w, did)
    assert [m["text"] for m in d["messages"][1:]] == ["Check builds", "Who runs it?"]  # the errors are gone
    model.answers = [503]
    w("POST", f"/designs/{did}/say", {"text": "Bob"})
    finished(w, did)
    d = w("POST", f"/designs/{did}/again", {"mode": "guided"})
    assert d["mode"] == "guided" and not d["thinking"] and not d["messages"][-1].get("error")


TOPICS = list(grill.TOPICS)
WHOLE = {"key": "a", "title": "A", "by": "agent", "assignee": "@starter"}


def draft(name, *steps, **kw):
    return {"name": name, "description": "d", "steps": list(steps), **kw}


def test_publishing_and_what_the_next_person_sees(api, user, admin):
    alice, bob = user(scopes=["work", "approve"]), user()
    d = alice("POST", "/designs", {}, 201)
    unfinished = [{"key": "a", "title": "A"}]
    steps = [
        {"key": "plan", "title": "Plan {{build}}", "skill": "test-planner", "by": "agent", "assignee": "@starter", "deliver": "The plan for {{build}}"},
        {"key": "call", "title": "Call the lab", "by": "person", "needs": ["plan"], "assignee": bob.name, "gap": "Booking", "deliver": "The slot"},
        {"key": "end", "title": "End", "by": "agent", "needs": ["call"], "assignee": "@anyone"},
    ]  # fmt: skip
    name = "wf-" + alice.name
    path = f"/designs/{d['id']}"
    d = alice("PUT", path, {"rev": d["rev"], "draft": draft(name, *unfinished), "settled": ["gates"]})
    assert (
        d["settled"] == ["gates"]
        and "how of step 'a'" in alice("POST", path + "/publish", status=422)["detail"]
    )
    d = alice("PUT", path, {"rev": d["rev"], "draft": draft(name, *steps), "settled": ["gates", "rework"]})
    assert "confidential" in alice("POST", path + "/publish", status=422)["detail"]
    d = alice("PUT", path, {"rev": d["rev"], "draft": draft(name, *steps), "settled": TOPICS})
    # Whoever wrote it cannot open it to everyone.
    assert alice("POST", f"/designs/{d['id']}/publish") == {"name": name, "version": 1, "state": "draft"}
    alice("GET", f"/designs/{d['id']}", status=404)
    alice("POST", f"/workflows/{name}/1/activate", status=403)
    user(scopes=["approve"])("POST", f"/workflows/{name}/1/activate")
    shown = next(w for w in bob("GET", "/workflows") if w["name"] == name)
    assert shown["owner"] == alice.name and shown["about"]["inputs"] == ["build"]
    assert {"workflow": name, "step": "Call the lab", "gap": "Booking"} in bob("GET", "/skills")["gaps"]

    c = bob("POST", "/cases", {"title": "t", "workflow": name, "inputs": {"build": "B7"}}, 201)
    plan, call, end = c["tickets"]
    assert (plan["assignee"], call["assignee"], end["assignee"]) == (bob.name, bob.name, None)
    assert plan["skill"] == "test-planner" and plan["deliver"] == "The plan for B7" and call["by"] == "person"
    got = bob("POST", "/claim", {"case": c["id"]})
    bob("POST", f"/tickets/{plan['id']}/done", {"lease": got["lease"], "handoff": {"summary": "ok"}})
    bob.headers["X-Batonlane-Platform"] = "codex-runner"
    assert bob("POST", "/claim", {"case": c["id"]}, 204) is None  # nobody is there to do it by hand
    bob.headers["X-Batonlane-Platform"] = "codex"
    got = bob("POST", "/claim", {"case": c["id"]})
    r = bob(
        "POST",
        f"/tickets/{call['id']}/rework",
        {"lease": got["lease"], "target": plan["id"], "text": "again"},
    )
    again = bob("GET", f"/tickets/{r['new_tickets'][0]}")
    assert again["skill"] == "test-planner" and again["deliver"] == "The plan for B7"

    # Someone else may take the workflow as a start, but not its name.
    d = bob("POST", "/designs", {}, 201)
    d = bob("PUT", f"/designs/{d['id']}", {"rev": d["rev"], "draft": draft(name, WHOLE), "settled": TOPICS})
    bob("POST", f"/designs/{d['id']}/publish", status=409)
    d = bob("POST", "/designs", {"base": name}, 201)
    assert len(d["draft"]["steps"]) == 3 and d["messages"][0]["asked"] == ""
    assert bob("POST", f"/designs/{d['id']}/publish")["state"] == "draft"
    bob("POST", f"/workflows/{name}/2/activate", status=403)


def test_a_draft_that_makes_no_sense_is_refused(user):
    w = user()
    d = w("POST", "/designs", {}, 201)
    for bad in (
        {"steps": [{"key": "a", "title": "A", "needs": ["a"]}]},
        {"steps": [{"key": "a", "title": "A", "nope": 1}]},
        {"name": "Not A Slug"},
    ):
        w("PUT", f"/designs/{d['id']}", {"rev": d["rev"], "draft": bad}, 422)
    w("POST", f"/designs/{d['id']}/publish", status=422)
    w("DELETE", f"/designs/{d['id']}")


def test_what_the_model_understood_waits_for_the_person(folder, user, model):
    w = user()
    path = "/designs/" + w("POST", "/designs", {}, 201)["id"]

    def turn(*changes):
        model.answers = [{**PLAN, "changes": list(changes)}]
        w("POST", path + "/say", {"text": "ok"})
        return finished(w, path.rpartition("/")[2])

    step = {"op": "step", "key": "a", "title": "Plan", "skill": "test-planner", "assignee": "@starter"}
    says = {"inputs": "None", "gates": "Nowhere", "confidential": "Only on the file server"}
    d = turn({"op": "workflow", "name": "wf-" + w.name, "description": "d"}, step,
             *({"op": "settle", "topic": k, "summary": v} for k, v in says.items()))  # fmt: skip
    assert d["proposed"] == says and d["settled"] == [] and {p["kind"] for p in d["open"]} == set(says)
    w("POST", path + "/publish", status=422)

    d = w("PUT", path, {"rev": d["rev"], "draft": d["draft"], "settled": ["inputs", "gates", "confidential"]})
    assert d["proposed"] == {} and d["open"] == []
    d = turn({**step, "approve_before": True})  # the model changes what was confirmed
    assert d["settled"] == ["confidential", "inputs"]
    w("POST", path + "/publish", status=422)
    d = turn({"op": "settle", "topic": "gates", "summary": "Before the plan"})
    d = w("PUT", path, {"rev": d["rev"], "draft": d["draft"], "settled": ["inputs", "confidential", "gates"]})
    assert w("POST", path + "/publish")["name"] == "wf-" + w.name


def test_without_a_model_the_suggested_answers_lead_to_a_published_workflow(folder, user):
    w = user()
    d = w("POST", "/designs", {"lang": "en"}, 201)
    path = f"/designs/{d['id']}"
    answers = ["Check every new build", "Write a test plan\nPhone the customer"]
    while d["open"]:
        text = (
            answers.pop(0)
            if answers
            else next(o["label"] for o in d["messages"][-1]["options"] if o["suggested"])
        )
        d = w("POST", path + "/say", {"text": text})
        assert len(d["messages"]) < 30 and not d["proposed"]
    assert w("POST", path + "/publish")["name"] == "check-every-new-build"
