#!/usr/bin/env python3
"""Does the agent think of the skill by itself? Says 30 sentences to OpenCode, one session each, and counts.

  python3 triggers.py                    # uses the `opencode` on this machine, with your own model settings
  python3 triggers.py --only 5 --show    # a quick try with the first 5 of each kind

Every session gets an empty folder and an address where no Batonlane answers, and is stopped as soon as it is clear
whether the skill is used, so no real ticket is touched. The sentences are in docs/trigger-prompts.json.
"""

import argparse
import json
import os
import signal
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PROMPTS = Path(__file__).resolve().parents[2] / "docs/trigger-prompts.json"


def stop(p):
    """With everything it started: `opencode` is often only a launcher."""
    for sig in ("SIGTERM", "SIGKILL"):
        try:
            os.killpg(p.pid, getattr(signal, sig)) if os.name == "posix" else p.kill()
            p.wait(3)
        except (ProcessLookupError, subprocess.TimeoutExpired):
            pass


def uses_skill(command, prompt, seconds):
    """True, False, or a text when the agent gave no answer at all."""
    with tempfile.TemporaryDirectory() as empty:
        env = {**os.environ, "BATONLANE_URL": "http://127.0.0.1:9", "BATONLANE_TOKEN": "none",
               "BATONLANE_STATE_DIR": empty + "/state",
               "PWD": empty + "/work"}  # fmt: skip
        os.mkdir(empty + "/work")
        try:
            p = subprocess.Popen(
                [*command, "run", "--format", "json", prompt], cwd=empty + "/work", env=env, text=True,
                encoding="utf-8", stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                start_new_session=True,
            )  # fmt: skip
        except OSError as e:
            return str(e)
        clock = threading.Timer(seconds, stop, [p])
        clock.start()
        spoke = False
        try:
            for line in p.stdout:
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                kind, part = event.get("type"), event.get("part") or {}
                if kind == "tool_use" and "batonlane-tickets" in json.dumps(
                    (part.get("state") or {}).get("input")
                ):
                    return True
                if kind == "error":
                    return json.dumps(event.get("error"), ensure_ascii=False)[:200]
                spoke = spoke or kind in ("text", "tool_use")
            return False if spoke else f"no answer within {seconds} s, or it stopped at once"
        finally:
            clock.cancel()
            stop(p)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--opencode", default="opencode", help="the command, if it is not on the PATH")
    a.add_argument("--prompts", type=Path, default=PROMPTS)
    a.add_argument("--only", type=int, help="the first N sentences of each kind")
    a.add_argument("--seconds", type=int, default=120, help="how long one session may take")
    a.add_argument("--at-once", type=int, default=3)
    a.add_argument("--show", action="store_true", help="print every sentence, not only the wrong ones")
    args = a.parse_args()
    said = json.loads(args.prompts.read_text(encoding="utf-8"))
    todo = [(kind, s) for kind in ("should", "should_not") for s in said[kind][: args.only]]
    with ThreadPoolExecutor(args.at_once) as pool:
        got = list(pool.map(lambda x: uses_skill([args.opencode], x[1], args.seconds), todo))
    silent = [x for x in got if isinstance(x, str)]
    for (kind, s), x in zip(todo, got):
        right = x is (kind == "should")
        if args.show or not right:
            print(f"{'ok   ' if right else 'WRONG'} {'should    ' if kind == 'should' else 'should not'}  {s}"
                  + (f"\n      {x}" if isinstance(x, str) else ""))  # fmt: skip
    n = {k: sum(kind == k for kind, _ in todo) for k in ("should", "should_not")}
    hit = {k: sum(x is True for (kind, _), x in zip(todo, got) if kind == k) for k in n}
    print(f"\nUsed the skill when it should: {hit['should']} of {n['should']}")
    print(f"Used it when it should not:    {hit['should_not']} of {n['should_not']}")
    if silent:
        sys.exit(
            f"{len(silent)} sessions gave no answer, so this does not count. Check that `opencode run hello` works."
        )
    good = hit["should"] >= 0.9 * n["should"] and hit["should_not"] <= 0.1 * n["should_not"]
    print(
        "Good enough."
        if good
        else "Not good enough: at least 9 of 10 should, and at most 1 of 10 should not."
    )
    sys.exit(not good)


if __name__ == "__main__":
    main()
