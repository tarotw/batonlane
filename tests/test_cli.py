"""The installer and the command line client, run as the agents run them."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).parents[1] / "skill" / "batonworks-tickets"


def step(key, *needs, **kw):
    return {"key": key, "title": key, "needs": list(needs), **kw}


@pytest.fixture
def batonworks(site, tmp_path):
    """batonworks(user)("next") runs the client in that user's own folder and returns what it printed."""

    def machine(user, **extra):
        home = tmp_path / user.name
        home.mkdir()
        token = user.headers["Authorization"][7:]
        env = {k: v for k, v in os.environ.items() if not k.startswith("BATONWORKS_")}
        env.update(
            BATONWORKS_URL=site,
            BATONWORKS_TOKEN=token,
            BATONWORKS_STATE_DIR=str(home / "state"),
            HOME=str(home),
            **extra,
        )

        def run(*args, code=0):
            argv = [sys.executable, str(SKILL / "scripts" / "batonworks.py"), *args]
            r = subprocess.run(
                argv, check=False, cwd=home, env=env, capture_output=True, text=True, timeout=60
            )
            assert r.returncode == code, r.stdout + r.stderr
            return r.stdout + r.stderr

        run.home = home
        return run

    return machine


def test_relay_between_two_people(case, user, batonworks):
    w, c, ids = case([step("plan"), step("run", "plan")])
    alice, bob = (
        batonworks(w, BATONWORKS_PLATFORM="claude-code"),
        batonworks(user(projects=[c["project"]]), BATONWORKS_PLATFORM="codex"),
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


def test_an_attached_name_cannot_choose_a_folder(case, batonworks):
    w, _, ids = case([step("a")])
    me = batonworks(w)
    me("next")
    (me.home / "x").write_text("x")
    me("attach", "x", "--name", "..\\..\\.bashrc:evil")
    shown = me("show")
    aid = next(line.split()[0] for line in shown.splitlines() if line.startswith("A-"))
    me("fetch", aid)
    assert sorted(p.name for p in me.home.iterdir()) == ["_.._.bashrc_evil", "state", "x"]
    assert ids["a"] in shown


def test_next_in_an_unattended_worker_shows_the_ticket_it_holds(case, batonworks):
    w, _, ids = case([step("a"), step("b")])
    got = w("POST", "/claim", {})
    worker = batonworks(w, BATONWORKS_TICKET=ids["a"], BATONWORKS_LEASE=got["lease"])
    assert f"TICKET {ids['a']} [running]" in worker("next")
    assert w("GET", f"/tickets/{ids['b']}")["state"] == "ready"
    worker("done", "--summary", "ok")


def test_a_lost_lease_is_forgotten(case, batonworks):
    w, _, ids = case([step("a")])
    me = batonworks(w)
    me("next")
    w("POST", f"/tickets/{ids['a']}/claim", {"takeover": True})
    assert "no longer hold" in me("note", "late", code=1)
    assert "you hold no ticket" in me("note", "late", code=1)


def test_login_keeps_the_token_private_and_warns_about_approval(user, batonworks, site):
    me = batonworks(user(scopes=["work", "approve"]))
    assert "could approve their own work" in me("login", "--url", site)
    if os.name == "posix":
        assert (me.home / "state" / "config.json").stat().st_mode & 0o077 == 0


def test_install_for_all_three_tools(site, api, tmp_path):
    env = {**os.environ, "BATONWORKS_INSTALL_HOME": str(tmp_path), "BATONWORKS_URL": site}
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
        assert (tmp_path / folder / "skills" / "batonworks-tickets" / "SKILL.md").read_text() == (
            SKILL / "SKILL.md"
        ).read_text()
    assert "permissions.allow" in r.stdout and "login --url" in r.stdout


def test_connecting_in_the_browser_and_starting_a_workflow(api, company, site, tmp_path, user, monkeypatch):
    """What a new colleague does: one login command, confirm, then start a workflow by name."""
    from batonworks_server import accounts, catalog
    from batonworks_server.service import Actor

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
    lead("POST", "/workflows/cli-flow/1/activate")

    home = tmp_path / "home"
    home.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.startswith("BATONWORKS_")}
    env.update(HOME=str(home), USERPROFILE=str(home))

    def batonworks(*args, code=0):
        argv = [sys.executable, str(SKILL / "scripts/batonworks.py"), *args]
        r = subprocess.run(argv, check=False, cwd=home, env=env, capture_output=True, text=True, timeout=60)
        assert r.returncode == code, r.stdout + r.stderr
        return r.stdout + r.stderr

    said = batonworks("login", "--url", site, "--wait", "0")
    code = said.split("/#/connect/")[1].split()[0]
    assert "Not confirmed yet" in said and code in batonworks(
        "login", "--url", site, "--wait", "0"
    )  # the same code again
    accounts.device_confirm(Actor("alice", {"work"}, human=True), code)
    said = batonworks("login", "--url", site)
    assert (
        "Logged in as alice (scopes: work)" in said and "batonworks_" not in said
    )  # no secret on the screen

    assert "ask the user for: build" in batonworks("start", "cli-flow", code=1)
    assert "cli-flow" in batonworks("start", "nope", code=1)
    said = batonworks("start", "cli-flow", "build=B7")
    assert "Run B7" in said and "SKILL TO USE\ncli-runner" in said and "NEXT STEP\nThe log" in said
    case = re.search(r"C-\d+", said)[0]
    assert "[ ] cli-runner (lab): Runs" in batonworks("skills")
    assert "read it now" in batonworks("skills", "--install", "cli-runner")
    for base in (".agents", ".claude"):
        assert os.access(home / base / "skills/cli-runner/scripts/go.sh", os.X_OK) or os.name != "posix"
    assert "already have it" in batonworks("skills", "--install", "cli-runner")
    assert "[x] cli-runner" in batonworks("skills")
    batonworks("done", "--summary", "ran")
    assert "DONE BY HAND" in batonworks("next", "--case", case)

    own = home / ".claude/skills/my-own"
    own.mkdir()
    (own / "SKILL.md").write_text("---\nname: my-own\ndescription: Mine\n---\n")
    assert "Published my-own" in batonworks("skills", "--publish", "my-own")
