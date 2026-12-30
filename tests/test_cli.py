"""The installer and the command line client, run as the agents run them."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).parents[1] / "skill" / "batonlane-tickets"


def step(key, *needs, **kw):
    return {"key": key, "title": key, "needs": list(needs), **kw}


@pytest.fixture
def batonlane(site, tmp_path):
    """batonlane(user)("next") runs the client in that user's own folder and returns what it printed."""

    def machine(user, **extra):
        home = tmp_path / user.name
        home.mkdir()
        token = user.headers["Authorization"][7:]
        env = {k: v for k, v in os.environ.items() if not k.startswith("BATONLANE_")}
        env.update(
            BATONLANE_URL=site,
            BATONLANE_TOKEN=token,
            BATONLANE_STATE_DIR=str(home / "state"),
            HOME=str(home),
            **extra,
        )

        def run(*args, code=0):
            argv = [sys.executable, str(SKILL / "scripts" / "batonlane.py"), *args]
            r = subprocess.run(
                argv, check=False, cwd=home, env=env, capture_output=True, text=True, timeout=60
            )
            assert r.returncode == code, r.stdout + r.stderr
            return r.stdout + r.stderr

        run.home, run.url = home, site
        return run

    return machine


def test_relay_between_two_people(case, user, batonlane):
    w, c, ids = case([step("plan"), step("run", "plan")])
    alice, bob = (
        batonlane(w, BATONLANE_PLATFORM="claude-code"),
        batonlane(user(projects=[c["project"]]), BATONLANE_PLATFORM="codex"),
    )
    assert f"You now hold {ids['plan']}" in alice("next")
    (alice.home / "plan.md").write_text("first plan")
    alice("attach", "plan.md")
    (alice.home / "handoff.json").write_text(json.dumps({"summary": "It costs `$(5)`", "next": ["check it"]}))
    assert "is now 'done'" in alice("done", "-f", "handoff.json")

    seen = bob("next")
    assert "It costs `$(5)`" in seen and "check it" in seen and "plan.md" in seen
    aid = next(line.split()[0] for line in seen.splitlines() if line.startswith("A-"))
    assert "to plan.md" in bob("fetch", aid)
    assert (bob.home / "plan.md").read_text() == "first plan"
    (bob.home / "plan.md").write_text("my own notes")
    assert f"to {aid}-plan.md" in bob("fetch", aid)  # a file that is already there is kept
    assert (bob.home / "plan.md").read_text() == "my own notes"
    assert "was sent back" in bob("rework", ids["plan"], "one item is missing")
    assert "EARLIER VERSION" in alice("next") and "one item is missing" in alice("show")


def test_an_attached_name_cannot_choose_a_folder(case, batonlane):
    w, _, ids = case([step("a")])
    me = batonlane(w)
    me("next")
    (me.home / "x").write_text("x")
    me("attach", "x", "--name", "..\\..\\.bashrc:evil")
    shown = me("show")
    aid = next(line.split()[0] for line in shown.splitlines() if line.startswith("A-"))
    me("fetch", aid)
    assert sorted(p.name for p in me.home.iterdir()) == ["_.._.bashrc_evil", "state", "x"]
    assert ids["a"] in shown


def test_next_in_an_unattended_worker_shows_the_ticket_it_holds(case, batonlane):
    w, _, ids = case([step("a"), step("b")])
    got = w("POST", "/claim", {})
    worker = batonlane(w, BATONLANE_TICKET=ids["a"], BATONLANE_LEASE=got["lease"])
    assert f"TICKET {ids['a']} [running]" in worker("next")
    assert w("GET", f"/tickets/{ids['b']}")["state"] == "ready"
    worker("done", "--summary", "ok")


def test_a_lost_lease_is_forgotten(case, batonlane):
    w, _, ids = case([step("a")])
    me = batonlane(w)
    me("next")
    w("POST", f"/tickets/{ids['a']}/claim", {"takeover": True})
    assert "no longer hold" in me("note", "late", code=1)
    assert "you hold no ticket" in me("note", "late", code=1)


def test_login_keeps_the_token_private_and_warns_about_approval(user, batonlane, site):
    me = batonlane(user(scopes=["work", "approve"]))
    assert "could approve their own work" in me("login", "--url", site)
    if os.name == "posix":
        assert (me.home / "state" / "config.json").stat().st_mode & 0o077 == 0


def test_install_for_all_three_tools(site, api, tmp_path):
    state = tmp_path / "state"
    env = {**os.environ, "BATONLANE_INSTALL_HOME": str(tmp_path), "BATONLANE_URL": site}
    env["BATONLANE_STATE_DIR"] = str(state)
    command = (
        tmp_path / ".opencode/commands/batonlane.md"
    )  # in a project; at home it is .config/opencode/commands
    for _ in range(2):  # a second run is an update
        r = subprocess.run(
            [sys.executable, "-"],
            check=False,
            input=api.get("/install.py").text,
            env=env,
            capture_output=True,
            text=True,
        )
        assert r.returncode == 0, r.stderr
    for folder in (".agents", ".claude"):
        assert (tmp_path / folder / "skills" / "batonlane-tickets" / "SKILL.md").read_text() == (
            SKILL / "SKILL.md"
        ).read_text()
    assert "permissions.allow" in r.stdout and "login --url" in r.stdout
    assert "$ARGUMENTS" in command.read_text() and str(command) in r.stdout
    assert json.loads((state / "config.json").read_text()) == {
        "url": site
    }  # an agent can start the login itself


def test_installing_keeps_what_others_wrote(site, api, tmp_path):
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in ("BATONLANE_INSTALL_HOME", "BATONLANE_STATE_DIR", "XDG_CONFIG_HOME")
    }
    env.update(HOME=str(tmp_path), USERPROFILE=str(tmp_path), BATONLANE_URL=site)
    command, login = tmp_path / ".config/opencode/commands/batonlane.md", tmp_path / ".batonlane/config.json"
    for path, text in ((command, "my own command"), (login, '{"url": "x", "token": "t"}')):
        path.parent.mkdir(parents=True)
        path.write_text(text)
    r = subprocess.run(
        [sys.executable, "-"],
        input=api.get("/install.py").text,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "left as it is" in r.stdout and command.read_text() == "my own command"
    assert json.loads(login.read_text())["token"] == "t"


def test_connecting_in_the_browser_and_starting_a_workflow(api, company, site, tmp_path, user, monkeypatch):
    """What a new colleague does: one login command, confirm, then start a workflow by name."""
    from batonlane_server import accounts, catalog
    from batonlane_server.service import Actor

    lead = user(scopes=["work", "approve"])
    skill = tmp_path / "catalog/lab/runner"
    (skill / "scripts").mkdir(parents=True)
    (skill / "SKILL.md").write_text("---\nname: cli-runner\ndescription: Runs\n---\n")
    (skill / "scripts/go.sh").write_text("echo go")
    (skill / "scripts/go.sh").chmod(0o755)
    monkeypatch.setattr(company, "CATALOG_DIR", str(tmp_path / "catalog"))
    catalog.sync()
    lead.api.post(
        "/v1/workflows",
        content="name: cli-flow\ndescription: d\ninputs: [build]\nsteps:\n"
        "  - {key: a, title: 'Run {{build}}', skill: cli-runner, assignee: '@starter', deliver: The log}\n"
        "  - {key: b, title: Call, by: person, needs: [a]}\n",
        headers=lead.headers,
    )
    user(scopes=["approve"])("POST", "/workflows/cli-flow/1/activate")

    home = tmp_path / "home"
    home.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.startswith("BATONLANE_")}
    env.update(HOME=str(home), USERPROFILE=str(home))

    def batonlane(*args, code=0):
        argv = [sys.executable, str(SKILL / "scripts/batonlane.py"), *args]
        r = subprocess.run(argv, check=False, cwd=home, env=env, capture_output=True, text=True, timeout=60)
        assert r.returncode == code, r.stdout + r.stderr
        return r.stdout + r.stderr

    assert "not connected yet. Run: batonlane login --url" in batonlane("guide", code=1)
    said = batonlane("login", "--url", site, "--wait", "0")
    code = said.split("/#/connect/")[1].split()[0]
    assert "Not confirmed yet" in said and code in batonlane(
        "login", "--url", site, "--wait", "0"
    )  # the same code again
    accounts.device_confirm(Actor("alice", {"work"}, human=True), code)
    said = batonlane("login", "--url", site)
    assert "Logged in as alice (scopes: work)" in said and "batonlane_" not in said  # no secret on the screen

    said = batonlane("guide")
    assert "CONNECTED as alice" in said and "- cli-flow: d\n    build=" in said and site + "/#/review" in said
    assert "ask the user for:\n- build=" in batonlane("start", "cli-flow", code=1)
    assert "cli-flow" in batonlane("start", "nope", code=1)
    said = batonlane("start", "cli-flow", "build=B7")
    assert "Run B7" in said and "SKILL TO USE\ncli-runner" in said and "NEXT STEP\nThe log" in said
    case = re.search(r"C-\d+", said)[0]
    assert "[ ] cli-runner (lab): Runs" in batonlane("skills")
    assert "read it now" in batonlane("skills", "--install", "cli-runner")
    for base in (".agents", ".claude"):
        assert os.access(home / base / "skills/cli-runner/scripts/go.sh", os.X_OK) or os.name != "posix"
    assert "already have it" in batonlane("skills", "--install", "cli-runner")
    assert "[x] cli-runner" in batonlane("skills")
    ticket = re.search(r"T-\d+", said)[0]
    assert "you hold it in this tool" in next(
        x for x in batonlane("guide").splitlines() if f"- {ticket} " in x
    )
    assert re.search(
        r"Next: T-\d+ Call, for anyone: batonlane take T-", batonlane("done", "--summary", "ran")
    )
    assert "DONE BY HAND" in batonlane("next", "--case", case)

    own = home / ".claude/skills/my-own"
    own.mkdir()
    (own / "SKILL.md").write_text("---\nname: my-own\ndescription: Mine\n---\n")
    assert "Published my-own" in batonlane("skills", "--publish", "my-own")


def test_done_says_who_goes_on(user, batonlane):
    ann, bob = user(scopes=["work", "approve"]), user(scopes=["work", "approve"])
    steps = [
        {"key": "a", "title": "A", "assignee": ann.name, "gate": {"after": True}, "reviewers": [bob.name]},
        {"key": "b", "title": "B", "assignee": ann.name},
        {"key": "c", "title": "C", "needs": ["b"], "assignee": bob.name},
        {"key": "d", "title": "D", "needs": ["b"], "gate": {"before": True}},
        {"key": "e", "title": "E", "needs": ["a", "b"]},
        {"key": "f", "title": "F", "needs": ["b"], "assignee": ann.name},
    ]
    c = ann("POST", "/cases", {"title": "next", "steps": steps}, 201)
    ids = {t["key"]: t["id"] for t in c["tickets"]}
    me = batonlane(ann)

    def finish(key):
        me("take", ids[key])
        return me("done", "--summary", "x")

    assert f"Next: {bob.name} reviews it on the web page: " in finish("a")
    said = finish("b")
    assert (
        f"{ids['c']} C, for {bob.name}." in said and f"{ids['d']} D, after a person has approved it" in said
    )
    assert f"{ids['e']} E, when {ids['a']} is finished too" in said
    assert f"{ids['f']} F, for this user: batonlane take {ids['f']}" in said
    alone = ann("POST", "/cases", {"title": "one", "steps": [{"key": "a", "title": "Only"}]}, 201)
    me("take", alone["tickets"][0]["id"])
    assert "That was the last step. The whole run: " in me("done", "--summary", "x")
