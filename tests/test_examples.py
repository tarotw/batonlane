"""The files in examples/ work as they are."""

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
from batonlane_server import workflow

from .test_cli import batonlane  # noqa: F401

EXAMPLES = Path(__file__).parents[1] / "examples"
FILES = sorted((EXAMPLES / "workflows").glob("*.yaml"))


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_an_example_can_be_started(path):
    wf = workflow.parse(path.read_text(encoding="utf-8"))
    assert wf.name == path.stem and wf.description
    assert len(workflow.render(wf, {i.name: "x" for i in wf.inputs})) == len(wf.steps)
    for page in ("README.md", "README.zh-TW.md"):
        assert f"(workflows/{path.name})" in (EXAMPLES / page).read_text(encoding="utf-8")


def test_the_script_worker_finishes_its_ticket(case, batonlane, tmp_path):  # noqa: F811
    wf = workflow.parse((EXAMPLES / "workflows/disk-report.yaml").read_text(encoding="utf-8"))
    w, _, ids = case([s.model_dump(exclude={"assignee"}) for s in wf.steps])
    got = w("POST", "/claim", {"capabilities": ["script"]})
    client = tmp_path / "home/.agents/skills/batonlane-tickets"
    client.parent.mkdir(parents=True)
    client.symlink_to(Path(__file__).parents[1] / "skill/batonlane-tickets")
    me = batonlane(w)
    env = {
        **os.environ,
        "HOME": str(tmp_path / "home"),
        "BATONLANE_URL": me.url,
        "BATONLANE_TOKEN": w.headers["Authorization"][7:],
        "BATONLANE_TICKET": ids["measure"],
        "BATONLANE_LEASE": got["lease"],
    }
    subprocess.run(
        ["sh", EXAMPLES / "unattended/disk-report.sh"], cwd=tmp_path, env=env, check=True, timeout=60
    )
    out = me("next")
    assert f"You now hold {ids['judge']}" in out and re.search(r"A-\d+ disk\.txt", out)


def test_the_steps_of_pydantic_ai_run_without_a_model():
    env = {k: v for k, v in os.environ.items() if k != "BATONLANE_LLM_URL"}
    done = subprocess.run(
        [sys.executable, EXAMPLES / "pydantic_ai_steps.py"],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    assert "There is no skill 'bench-robot'" in done.stdout and "50 of 50 got their own answer" in done.stdout
