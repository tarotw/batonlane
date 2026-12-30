"""examples/evaluation/relay.py: what a company runs to see whether its people and agents can relay."""

import importlib.util
import json
import re
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

from .test_cli import batonlane  # noqa: F401  (a fixture)

FILE = Path(__file__).parents[1] / "examples/evaluation/relay.py"


@pytest.fixture
def relay(site, admin, user, batonlane, capsys, monkeypatch):  # noqa: F811
    spec = importlib.util.spec_from_file_location("relay_check", FILE)
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    monkeypatch.setenv("BATONLANE_ADMIN_TOKEN", "admin-token")

    def run(*args):
        monkeypatch.setattr("sys.argv", ["relay.py", *args, "--url", site])
        try:
            tool.main()
            code = 0
        except SystemExit as e:
            code = e.code
        return code, capsys.readouterr().out

    def start(lang):
        project = "p" + uuid.uuid4().hex[:8]  # so that nobody gets what other tests left behind
        people = [user(projects=[project]) for _ in range(3)]
        code, said = run(
            "start", "--people", ",".join(p.name for p in people), "--lang", lang, "--project", project
        )
        assert code == 0
        return (
            re.search(r"C-\d+", said)[0],
            [batonlane(p, BATONLANE_PLATFORM="opencode") for p in people],
            said,
        )

    return start, lambda c: run("check", c)


def ok(admin, case, key):
    t = [
        t for t in admin("GET", f"/cases/{case}")["tickets"] if t["key"] == key and t["state"] != "superseded"
    ]
    admin("POST", f"/tickets/{t[-1]['id']}/decision", {"approve": True})
    return t[-1]["id"]


def leave(who, name, text, **more):
    (who.home / name).write_text(text)
    who("attach", name)
    (who.home / "h.json").write_text(json.dumps({"summary": f"{name} is attached"}))
    return who("done", "-f", "h.json", *[x for k, v in more.items() for x in (f"--{k}", v)])


def test_a_good_relay_passes_every_check(relay, admin):
    start, check = relay
    case, (a, b, c), said = start("zh")
    assert "接下來做什麼" in said and case in said
    a("next")
    leave(a, "plan.md", "response time of D1 to D6")
    waits = b("next")
    assert "Nothing to do" in waits and "檢查數據" in waits and "approve it first" in waits
    ok(admin, case, "measure")
    assert "SEND IT BACK WHEN" in b("next")
    plan = next(t["id"] for t in admin("GET", f"/cases/{case}")["tickets"] if t["key"] == "plan")
    said = b("rework", plan, "no temperature")
    assert "寫檢查計畫 (ready, " in said and "檢查數據 (blocked, " in said
    assert "FEEDBACK TO ADDRESS" in a("next")
    leave(a, "plan.md", "回應時間和溫度, D1 to D6")
    ok(admin, case, "measure")
    again = b("next")
    assert "WHY THIS STEP RUNS AGAIN" in again and "EARLIER VERSION" not in again
    assert "only if measure ends with: 全部合格" in again
    leave(b, "results.csv", "\n".join(f"D{i},1,1,x" for i in range(1, 7)), result="有裝置超標")
    left = b("next")
    assert "left out: the result was another one" in left and "result: 有裝置超標" in left
    leave(b, "causes.md", "D2 response time, D4 temperature")
    c("next")
    leave(c, "report.md", "D2 and D4 are over a limit")
    code, said = check(case)
    assert code and said.count("FAIL") == 1  # not reviewed yet
    ok(admin, case, "report")
    code, said = check(case)
    assert not code and "FAIL" not in said and "The relay works" in said


def test_an_untouched_or_careless_relay_does_not_pass(relay, admin):
    start, check = relay
    case, (a, b, _), said = start("en")
    assert "What should I work on next?" in said
    code, said = check(case)
    assert code and "pass" not in said
    a("next")
    leave(a, "plan.md", "response time")
    ok(admin, case, "measure")
    b("next")
    leave(b, "results.csv", "D1,ok", result="all within limits")
    code, said = check(case)
    assert code
    for name in (
        "the incomplete plan was sent back",
        "the right result was chosen",
        "results.csv has the six devices",
    ):
        assert f"FAIL  {name}" in said


def test_counting_how_often_an_agent_thinks_of_the_skill(tmp_path):
    tool = Path(__file__).parents[1] / "examples/evaluation/triggers.py"
    agent = tmp_path / "agent"
    agent.write_text(f"""#!{sys.executable}
import json, os, sys
said = sys.argv[-1]
assert os.environ["BATONLANE_URL"].endswith(":9") and not os.listdir(".")
if "silent" in said: sys.exit(1)
if "ticket" in said: print(json.dumps({{"type": "tool_use", "part": {{"tool": "skill", "state": {{"input": {{"name": "batonlane-tickets"}}}}}}}}))
else: print(json.dumps({{"type": "text", "part": {{"text": "hi"}}}}))
""")
    agent.chmod(0o755)

    def run(**prompts):
        (tmp_path / "p.json").write_text(json.dumps(prompts))
        argv = [sys.executable, tool, "--opencode", agent, "--prompts", tmp_path / "p.json"]
        r = subprocess.run(argv, capture_output=True, text=True, check=False, timeout=60)
        return r.returncode, r.stdout + r.stderr

    code, said = run(should=["next ticket"], should_not=["fix this"])
    assert code == 0 and "1 of 1" in said and "0 of 1" in said and "Good enough." in said
    code, said = run(should=["next ticket", "missed"], should_not=["a ticket to Rome"])
    assert code == 1 and "WRONG should      missed" in said and "Not good enough" in said
    code, said = run(should=["silent"], should_not=["fix this"])
    assert code == 1 and "gave no answer" in said
