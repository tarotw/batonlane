#!/usr/bin/env python3
"""Headless worker: take a ticket, start a coding agent on it, keep the lease alive, repeat.

The agent finishes the ticket itself through the skill. The runner only covers what an agent cannot
do about itself: renewing the lease, stopping it on a timeout or a lost lease, and reporting a crash.
"""

import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

URL, TOKEN = os.environ["BATONLANE_URL"].rstrip("/"), os.environ["BATONLANE_TOKEN"]
KIND = os.environ.get("BATONLANE_AGENT", "claude")
CAN = [c for c in os.environ.get("BATONLANE_CAPABILITIES", "").split(",") if c]
WORK = Path(os.environ.get("BATONLANE_WORKDIR", "/work"))
TIMEOUT = int(os.environ.get("BATONLANE_TICKET_TIMEOUT", "3600"))
TTL = int(os.environ.get("BATONLANE_LEASE_SECONDS", "120"))
PLATFORM = {"claude": "claude-code"}.get(KIND, KIND) + "-runner"

PROMPT = """Use the batonlane-tickets skill. You already hold ticket {id}. Run its `show` command to read it, do the work,
attach the results, and end the ticket with done, ask, release, rework or fail. Nobody is watching this
session, so use `ask` when a person has to decide."""

# The container is the boundary, so the agent's own prompts are off. Do not run this on a workstation.
AGENTS = {
    "claude": ["claude", "-p", "{prompt}", "--dangerously-skip-permissions"],
    "codex": [
        "codex",
        "exec",
        "--skip-git-repo-check",
        "--dangerously-bypass-approvals-and-sandbox",
        "{prompt}",
    ],
    "opencode": ["opencode", "run", "--auto", "{prompt}"],
    "command": ["sh", "-c", os.environ.get("BATONLANE_COMMAND", "exit 64")],
}

stopping = threading.Event()


def api(path, body):
    req = urllib.request.Request(
        URL + path, json.dumps(body).encode(),
        {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json", "X-Batonlane-Platform": PLATFORM},
    )  # fmt: skip
    with urllib.request.urlopen(req, timeout=40) as r:
        data = r.read()
        return json.loads(data) if data else None


def log(**kw):
    print(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **kw}), flush=True)


def kill(p, sig):
    try:
        os.killpg(p.pid, sig)
    except ProcessLookupError:
        pass


def work(got):
    tid, lease = got["ticket"]["id"], got["lease"]
    folder = WORK / tid
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    (folder / "ticket.json").write_text(json.dumps(got, ensure_ascii=False, default=str))
    env = {**os.environ, "BATONLANE_TICKET": tid, "BATONLANE_LEASE": lease, "BATONLANE_PLATFORM": PLATFORM,
           "BATONLANE_STATE_DIR": str(folder / ".batonlane"),
           "PWD": str(folder)}  # fmt: skip  # OpenCode 1.x works where PWD says, not where it was started
    argv = [a.replace("{prompt}", PROMPT.format(id=tid)) for a in AGENTS[KIND]]
    log(event="start", ticket=tid)
    p = subprocess.Popen(argv, cwd=folder, env=env, stdin=subprocess.DEVNULL, start_new_session=True)
    began = beat = time.monotonic()
    why = None  # why the runner stopped the agent; None when it ended by itself
    while p.poll() is None and why is None:
        stopping.wait(1) if not stopping.is_set() else time.sleep(1)
        now = time.monotonic()
        if stopping.is_set():
            why = "shutdown"
        elif now - began > TIMEOUT:
            why = "timeout"
        elif now - beat > TTL / 4:
            try:
                api(f"/v1/tickets/{tid}/heartbeat", {"lease": lease})
                beat = now
            except urllib.error.HTTPError as e:
                if e.code in (403, 404, 409):
                    why = "ended"  # finished by the agent, or taken away from it
                    try:
                        p.wait(30)  # let it write its last lines
                    except subprocess.TimeoutExpired:
                        pass
            except OSError:
                if now - beat > TTL:
                    why = "lost contact"
    kill(p, signal.SIGTERM)
    try:
        p.wait(10)
    except subprocess.TimeoutExpired:
        kill(p, signal.SIGKILL)
        p.wait()
    # A Conflict here is the normal case: the agent already ended the ticket.
    if why == "shutdown":
        end = ("release", {"text": "worker is shutting down"})
    else:
        reason = why if why else f"agent exited with code {p.returncode} without ending the ticket"
        end = ("fail", {"text": reason, "retry": True})
    try:
        api(f"/v1/tickets/{tid}/{end[0]}", {"lease": lease, **end[1]})
        log(event=end[0], ticket=tid, reason=end[1]["text"])
    except urllib.error.HTTPError as e:
        if e.code != 409:
            raise
        log(event="finished", ticket=tid)
    shutil.rmtree(folder, ignore_errors=True)


def main():
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, lambda *_: stopping.set())
    log(event="ready", agent=KIND, capabilities=CAN)
    while not stopping.is_set():
        try:
            got = api("/v1/claim", {"capabilities": CAN, "ttl": TTL, "wait": 20})
            if got:
                work(got)
        except (OSError, ValueError) as e:  # HTTPError is an OSError
            log(event="error", error=str(e))
            stopping.wait(5)


if __name__ == "__main__":
    sys.exit(main())
