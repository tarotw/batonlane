"""The unattended runner, with a script where the agent would be."""

import os
import signal
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]
TOOL = f"{sys.executable} {ROOT / 'skill/batonlane-tickets/scripts/batonlane.py'}"


def test_every_ticket_gets_its_own_folder_and_lease(case, site, tmp_path):
    w, _, ids = case([{"key": k, "title": k, "requires": ["docs"], "needs": []} for k in ("a", "b")])
    # OpenCode 1.x works in $PWD, so that has to be the ticket's folder, not wherever the runner was started.
    do = f'test "$PWD" = "$(pwd -P)" && ls && echo "$BATONLANE_TICKET" > "$PWD/x.md" && {TOOL} attach x.md && {TOOL} done --summary "$BATONLANE_TICKET"'
    env = {**os.environ, "BATONLANE_URL": site, "BATONLANE_TOKEN": w.headers["Authorization"][7:], "BATONLANE_AGENT": "command",
           "BATONLANE_CAPABILITIES": "docs", "BATONLANE_COMMAND": do, "BATONLANE_WORKDIR": str(tmp_path), "PWD": "/"}  # fmt: skip
    p = subprocess.Popen(
        [sys.executable, ROOT / "runner/batonlane_runner.py"],
        env=env,
        cwd="/",
        text=True,
        stdout=subprocess.PIPE,
    )
    try:
        lines = []
        for line in p.stdout:
            lines.append(line)
            assert '"fail"' not in line, lines
            if sum('"finished"' in x for x in lines) == 2:
                break
    finally:
        p.send_signal(signal.SIGTERM)
        p.wait(30)
    for t in ids.values():
        got = w("GET", f"/tickets/{t}")
        assert got["state"] == "done" and got["handoff"]["summary"] == t
    assert not any(tmp_path.iterdir())
