#!/usr/bin/env python3
"""Batonlane command line client. Python standard library only, so installing the skill is enough."""

import argparse
import hashlib
import io
import json
import os
import re
import shlex
import shutil
import socket
import sys
import tarfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

VERSION = "0.5.0"
ICON = {"done": "x", "skipped": "-", "superseded": "~", "running": ">"}


class Fail(Exception):
    pass


class Download(bytes):
    """File content, with the name it was attached under."""

    name = ""


# --- local files: the login, and which lease this machine holds ---


def state_dirs():
    if os.environ.get("BATONLANE_STATE_DIR"):
        return [Path(os.environ["BATONLANE_STATE_DIR"])]
    # Some sandboxes only let commands write inside the workspace, so that is the fallback.
    return [Path.home() / ".batonlane", Path.cwd() / ".batonlane"]


def load(name):
    for d in state_dirs():
        try:
            return json.loads((d / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
    return {}


def leases_held():
    found = {}
    for d in reversed(state_dirs()):  # a sandboxed command may have used the fallback folder
        try:
            found.update(json.loads((d / "leases.json").read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
    return found


def save(name, data):
    for d in state_dirs():
        try:
            d.mkdir(mode=0o700, parents=True, exist_ok=True)
            if d.parent == Path.cwd():
                (d / ".gitignore").write_text("*\n")
            tmp = d / f"{name}.{os.getpid()}.tmp"
            with os.fdopen(
                os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8"
            ) as f:
                json.dump(data, f)
            os.replace(tmp, d / name)
            return
        except OSError:
            continue
    raise Fail("cannot write Batonlane state. Set BATONLANE_STATE_DIR to a folder you can write to.")


def held(ticket=None):
    """The ticket and lease to act on: the one named, else BATONLANE_TICKET, else the only one held."""
    if os.environ.get("BATONLANE_LEASE") and ticket in (None, os.environ.get("BATONLANE_TICKET")):
        return os.environ["BATONLANE_TICKET"], os.environ["BATONLANE_LEASE"]
    leases = leases_held()
    if ticket is None and len(leases) == 1:
        ticket = next(iter(leases))
    if ticket is None:
        raise Fail(
            f"say which ticket with -t. You hold: {', '.join(leases)}" if leases else "you hold no ticket"
        )
    if ticket not in leases:
        raise Fail(f"you do not hold {ticket}. Take it first: batonlane take {ticket}")
    return ticket, leases[ticket]


def forget(ticket):
    for d in state_dirs():
        try:
            path = d / "leases.json"
            leases = json.loads(path.read_text(encoding="utf-8"))
            if leases.pop(ticket, None):
                path.write_text(json.dumps(leases), encoding="utf-8")
        except (OSError, ValueError):
            pass


# --- HTTP ---


def platform():
    if os.environ.get("BATONLANE_PLATFORM"):
        return os.environ["BATONLANE_PLATFORM"]
    if os.environ.get("CLAUDECODE"):
        return "claude-code"
    if any(k.startswith("CODEX_") for k in os.environ):
        return "codex"
    if any(k.startswith("OPENCODE") for k in os.environ):
        return "opencode"
    return "cli"


def call(method, path, body=None, raw=None, ticket=None, timeout=40, login_at=None):
    """`login_at` is the server's address while there is no token yet."""
    cfg = load("config.json")
    url = login_at or os.environ.get("BATONLANE_URL") or cfg.get("url")
    token = "" if login_at else os.environ.get("BATONLANE_TOKEN") or cfg.get("token")
    if not url or not (token or login_at):
        raise Fail(
            "not logged in. The user can run: batonlane.py login --url <server>  (see references/setup.md)"
        )
    data = raw if raw is not None else (None if body is None else json.dumps(body).encode())
    kind = "application/octet-stream" if raw is not None else "application/json"
    headers = {"X-Batonlane-Platform": platform(), "Content-Type": kind}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url.rstrip("/") + path, data, headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            out = r.read()
            if "json" in r.headers.get("Content-Type", ""):
                return json.loads(out)
            out = Download(out)
            out.name = urllib.parse.unquote(r.headers.get("Content-Disposition", "").partition("UTF-8''")[2])
            return out
    except urllib.error.HTTPError as e:
        text = e.read().decode("utf-8", "replace")
        try:
            detail = json.loads(text)["detail"]
        except (ValueError, KeyError, TypeError):
            detail = text[:300]
        if isinstance(detail, list):
            detail = "; ".join(f"{'.'.join(map(str, d['loc'][1:]))}: {d['msg']}" for d in detail)
        if e.code == 409 and ticket and "no longer hold" in str(detail):
            forget(ticket)
        if e.code == 401:
            detail = "your login is no longer valid. Connect again: batonlane login"
        raise Fail(f"{detail} (HTTP {e.code})") from None
    except (urllib.error.URLError, OSError) as e:
        why = getattr(e, "reason", e)
        raise Fail(
            f"cannot reach {url}: {why}. If a sandbox blocks network access, see references/setup.md"
        ) from None


def act(args, action, **body):
    """Call an action that needs the lease."""
    tid, lease = held(args.ticket)
    return tid, call("POST", f"/v1/tickets/{tid}/{action}", {"lease": lease, **body}, ticket=tid)


# --- printing ---


def out(args, data, text):
    print(json.dumps(data, ensure_ascii=False, indent=1) if args.json else text)


def clip(text, n):
    text = str(text or "").strip()
    return text if len(text) <= n else text[:n] + f"... [{len(text) - n} more characters, use --full]"


def only_when(t):
    """A step on one of several ways says so, or its person is told to expect work that may never come."""
    if not t.get("only_if_step"):
        return ""
    if t["state"] == "skipped":
        return " (left out: the result was another one)"
    return (
        f" only if {t['only_if_step']} ends with: {' / '.join(t['only_if_results'])}"
        if t["state"] == "blocked"
        else ""
    )


def field_text(a):
    """One thing to ask the user for, and how to give it."""
    kind = {"file": "file", "lines": "longer text", "number": "number", "date": "date, as 2026-12-30"}.get(
        a["type"], ""
    )
    if a["type"] == "choice":
        kind = ("any of: " if a["many"] else "one of: ") + " | ".join(a["options"])
    elif a["type"] == "file":
        kind = ("files" if a["many"] else "file") + (f" ({', '.join(a['accept'])})" if a["accept"] else "")
    more = [kind, "" if a["required"] else "may be left out", a["help"]]
    label = f" {a['label']}" if a["label"] else ""
    more = "; ".join(x for x in more if x)
    return f"{a['name']}={'@path' if a['type'] == 'file' else '...'}{label}" + (f" ({more})" if more else "")


def case_text(c, full=False, skip=None):
    n = 100_000 if full else 1200
    lines = [f"CASE {c['id']} [{c['state']}] {c['title']}"]
    if c["goal"]:
        lines.append(f"Goal: {clip(c['goal'], n)}")
    if c["inputs"]:
        lines.append("Inputs: " + ", ".join(f"{k}={v}" for k, v in c["inputs"].items()))
    lines.append("\nSTEPS")
    for t in c["tickets"]:
        if t["state"] == "superseded" and not full:
            continue
        who = t["lease_owner"] or t["worked_by"] or t["assignee"]
        lines.append(
            f"[{ICON.get(t['state'], ' ')}] {t['id']} {t['key']}: {t['title']} ({t['state']}"
            + (f", {who}" if who else "")
            + ")"
            + (f" needs {', '.join(t['needs'])}" if t["state"] == "blocked" else "")
            + (f" result: {t['result']}" if t.get("result") else "")
            + only_when(t)
        )
        if t["id"] != skip and t["handoff"] and t["state"] in ("done", "review", "ready"):
            h = t["handoff"]
            lines.append(f"      {clip(h['summary'], n)}")
            for k in ("decisions", "next", "risks"):
                lines += [f"      {k}: {clip(x, n)}" for x in h.get(k, [])]
        if t["id"] != skip:
            lines += [f"      {k}: {clip(x, n)}" for k, x in (t.get("answers") or {}).items()]
    files = [a for a in c["artifacts"] if full or not a["outdated"]]
    if files:
        lines.append("\nFILES")
        lines += [
            f"{a['id']} {a['name']} ({'from ' + a['ticket_id'] if a['ticket_id'] else 'given at the start'}"
            + (f", {a['input']})" if a.get("input") else ")")
            + (f" {a['uri']}" if a["uri"] else "")
            for a in files
        ]
    if c["questions"]:
        lines.append("\nQUESTIONS")
        for q in c["questions"]:
            lines.append(f"{q['ticket_id']} Q: {clip(q['question'], n)}")
            lines.append(
                f"      A: {clip(q['answer'], n)} ({q['answered_by']})"
                if q["answer"]
                else "      not answered yet"
            )
    return "\n".join(lines)


def ticket_text(t):
    lines = [
        f"TICKET {t['id']} [{t['state']}] {t['title']}",
        f"Case {t['case_id']}, step '{t['key']}', attempt {t['attempts']}",
    ]
    if t["resources"]:
        lines.append(f"Reserved for you while you hold it: {', '.join(t['resources'])}")
    if t["feedback"]:
        sent = t.get("supersedes") and f"Sent back from {t['supersedes']} " in t["feedback"]
        head = "WHY THIS STEP RUNS AGAIN (check that it is solved now)" if sent else "FEEDBACK TO ADDRESS"
        lines.append(f"\n{head}\n{t['feedback']}")
    if t["previous"] and (t["previous"]["handoff"] or t["previous"]["artifacts"]):
        old = t["previous"]
        lines.append(
            f"\nEARLIER VERSION {old['id']} (start from it, do not trust the part that was sent back)"
        )
        if old["handoff"]:
            lines.append(old["handoff"]["summary"])
        lines += [f"{a['id']} {a['name']} {a['uri'] or ''}".rstrip() for a in old["artifacts"]]
    if t.get("by") == "person":
        lines.append(
            "\nDONE BY HAND\nThe user does this step themselves. Tell them what to do, wait, and record the result."
        )
    if t.get("skill"):
        lines.append(
            f"\nSKILL TO USE\n{t['skill']}  (if you do not have it: batonlane skills --install {t['skill']})"
        )
        mine = skill_version(t["skill"])
        if mine and t.get("skill_latest") and mine != t["skill_latest"]:
            lines.append(
                f"Your copy ({mine}) differs from the team's ({t['skill_latest']}). Ask the user whether to get the "
                f"team's: batonlane skills --update {t['skill']}"
            )
    lines.append(f"\nINSTRUCTIONS\n{t['instructions'] or '(none beyond the title)'}")
    if t.get("deliver"):
        lines.append(f"\nLEAVE THIS FOR THE NEXT STEP\n{t['deliver']}")
    if t.get("asks"):
        given = t.get("answers") or {}
        lines.append("\nFILLED IN BY THE USER AT THIS STEP")
        lines += [f"- {a['label'] or a['name']}: {given[a['name']]}" for a in t["asks"] if a["name"] in given]
        if left := [a for a in t["asks"] if a["name"] not in given]:
            lines.append("Ask the user for these, never make them up. Then: batonlane fill NAME=VALUE ...")
            lines += [f"- {field_text(a)}" for a in left]
    if t.get("outputs"):
        lines.append(
            "\nATTACH THESE, OR THE TICKET CANNOT BE FINISHED (* stands for anything)\n"
            + "\n".join(t["outputs"])
        )
    if t.get("results"):
        lines.append(
            '\nEND IT WITH ONE OF THESE RESULTS, because the next steps depend on it: batonlane done --result "..."\n'
            + "\n".join(f"- {x}" for x in t["results"])
        )
    if foreseen := [b for b in t.get("back") or [] if b["when"]]:
        lines.append("\nSEND IT BACK WHEN")
        lines += [
            f'- {b["when"]}: batonlane rework {b["id"]} "what is wrong" ({b["title"]})' for b in foreseen
        ]
    if t["notes"]:
        lines.append("\nNOTES FROM EARLIER WORK ON THIS TICKET")
        lines += [f"- {n['actor']}: {n['text']}" for n in t["notes"]]
    return "\n".join(lines)


def reviewer(t):
    names = t.get("reviewers") or [t.get("reviewer")]
    return ", then ".join({None: "a person", "@other": "someone else"}.get(x, x) for x in names)


def got(args, r):
    t = r["ticket"]
    save("leases.json", {**leases_held(), t["id"]: r["lease"]})
    ends = "When you finish: batonlane done -f handoff.json" + (
        f" ({reviewer(t)} then reviews it)" if t["gate_after"] else ""
    )
    out(
        args,
        r,
        f"You now hold {t['id']}.\n\n{ticket_text(t)}\n\n{case_text(r['context'], skip=t['id'])}\n\n{ends}",
    )


# --- commands ---


def login(args):
    import getpass

    url = (args.url or os.environ.get("BATONLANE_URL") or load("config.json").get("url") or "").rstrip("/")
    if not url:
        raise Fail("say which server: batonlane login --url https://batonlane.example.com")
    token = args.token or os.environ.get("BATONLANE_TOKEN")
    if not token and not args.ask_token and call("GET", "/v1/auth", login_at=url)["directory"]:
        token = connect(args, url)
        if not token:
            return
    token = token or getpass.getpass("Batonlane token: ")
    os.environ.update(BATONLANE_URL=url, BATONLANE_TOKEN=token.strip())
    who = call("GET", "/v1/me")
    first = not load("config.json").get("token")
    can = [x for x in (args.can or "").split(",") if x] or load("config.json").get("capabilities", [])
    save("config.json", {"url": url, "token": token.strip(), "capabilities": can})
    print(f"Logged in as {who['name']} (scopes: {', '.join(who['scopes'])}).")
    if set(who["scopes"]) & {"approve", "admin"}:
        print(
            "Warning: agents on this machine could approve their own work with this token. Use a 'work' token here."
        )
    if first and platform() != "cli":  # an agent ran this, so it has the skill already
        print("Next: run `batonlane guide`, and tell the user what waits for them and what they can say.")
    elif first:
        print(
            "Next: open a new session of your coding agent, so that it finds the skill. Say there what you want, for example\n"
            '"What should I work on next?" In OpenCode you can also type /batonlane.'
        )


def page(path=""):
    """An address on the web page, for the things that only a person can do there."""
    url = os.environ.get("BATONLANE_URL") or load("config.json").get("url") or ""
    return f"{url.rstrip('/')}/#/{path}"


GUIDE = """HOW A STEP GOES
1. The user says which work they want, or asks what is next. You take the step and tell them what it needs.
2. You do it with them in this session, in the folder where they opened it. Files they name are read from this machine.
3. You attach the results, write the handoff, show it to them and finish the step.
4. Batonlane says who goes on. If it is this user, offer to go on.

WHAT THE USER CAN SAY
- "What should I work on next?"
- "Start the workflow NAME", with what it asks for. A file is given as its path
- "Take T-12", "go on with T-12"
- "Attach report.md", "note that down"
- "I am stuck", "ask my manager which version to use"
- "Hand this to bob", "look again in two hours", "the plan was wrong, send it back"
- "This step is finished"

ONLY ON THE WEB PAGE
"""


def guide(args):
    """Where this user stands and what they can say. For somebody who does not know Batonlane yet."""
    if not (os.environ.get("BATONLANE_TOKEN") or load("config.json").get("token")):
        known = os.environ.get("BATONLANE_URL") or load("config.json").get("url")
        raise Fail(
            f"not connected yet. Run: batonlane login{'' if known else ' --url <server>'}, and give the user the link and "
            "the code. "
            + ("" if known else "The server is the address they open in the browser. ")
            + "Then run guide again."
        )
    me, mine = call("GET", "/v1/me"), leases_held()
    rows = call("GET", "/v1/tickets?mine=true&state=ready&state=running")
    flows = [w for w in call("GET", "/v1/workflows") if w["state"] == "active"]
    lines = [f"CONNECTED as {me['name']}"]
    lines.append("\nYOUR TURN")
    for t in rows[:10]:
        where = (
            "you hold it in this tool"
            if t["id"] in mine
            else f"running in {t['lease_platform'] or 'another session'}; move it here with: batonlane take {t['id']} --takeover"
            if t["state"] == "running"
            else f"batonlane take {t['id']}"
        )
        lines.append(f"- {t['id']} {t['title']} ({t['case_title']}): {where}")
    if not rows:
        lines.append(
            "Nothing has this user's name on it. `batonlane next` also looks for steps that anyone may take."
        )
    if coming := why_not():
        lines.append(coming)
    lines.append("\nWORKFLOWS THE USER CAN START")
    for w in flows[:15]:
        about = w.get("about") or {}
        lines.append(f"- {w['name']}: {clip(about.get('title') or about.get('description'), 120)}")
        lines += [f"    {field_text(a)}" for a in about.get("fields", [])]
    if len(flows) > 15:
        lines.append(f"and {len(flows) - 15} more: batonlane workflows")
    if not flows:
        lines.append(f"None yet. The user can build one: {page('workflows')}")
    lines.append(
        f"\n{GUIDE}- approve, review, answer questions: {page('review')}\n"
        f"- build a workflow, and see how far a run is: {page()}\n- the same guide: {page('agents')}"
    )
    out(args, {"me": me, "tickets": rows, "workflows": flows}, "\n".join(lines))


def connect(args, url):
    """Let the user confirm in the browser. The token never appears on the screen, so an agent may run this."""
    p = load("pending.json")
    if p.get("server") != url or p.get("until", 0) < time.time():
        label = f"{platform()} on {socket.gethostname()}"[:100]
        p = call("POST", "/v1/device", {"label": label}, login_at=url)
        p.update(server=url, until=time.time() + 14 * 60)
        save("pending.json", p)
    print(f"Open this page and confirm the code {p['user_code']}:\n  {p['url']}", flush=True)
    end = time.time() + args.wait
    while True:
        try:
            token = call("POST", "/v1/device/token", {"device_code": p["device_code"]}, login_at=url).get(
                "token"
            )
        except Fail:
            save("pending.json", {})
            raise
        if token:
            save("pending.json", {})
            return token
        if time.time() >= end:
            print("Not confirmed yet. After confirming, run the same command again to finish.")
            return None
        time.sleep(2)


def whoami(args):
    me, mine = call("GET", "/v1/me"), leases_held()
    out(args, {**me, "holding": list(mine), "client": VERSION},
        f"{me['name']} (scopes: {', '.join(me['scopes'])}), holding: {', '.join(mine) or 'nothing'}")  # fmt: skip


def claim_body(args):
    can = args.can.split(",") if args.can else load("config.json").get("capabilities", [])
    return {"capabilities": can, "ttl": seconds(args.hold)}


def next_(args):
    if os.environ.get("BATONLANE_TICKET") and os.environ.get(
        "BATONLANE_LEASE"
    ):  # a runner already took one for us
        args.id, args.full = os.environ["BATONLANE_TICKET"], False
        return show(args)
    r = call("POST", "/v1/claim", {**claim_body(args), "case": args.case, "wait": args.wait})
    if r:
        got(args, r)
    else:
        out(
            args,
            None,
            "Nothing to do right now."
            + why_not()
            + "\nThe user can also start a workflow. `batonlane guide` lists them, and what each one asks for.",
        )


WAITING = {
    "approval": "a person must approve it first, on the web page under Review",
    "blocked": "the steps before it are not finished",
    "review": "it is done, and a person reviews it on the web page under Review",
    "waiting": "it waits for an answer, on the web page",
}


def why_not():
    """What the user has coming, so that the agent can say what they wait for."""
    q = urllib.parse.urlencode([("mine", "true"), *(("state", s) for s in WAITING)])
    rows = sorted(call("GET", f"/v1/tickets?{q}"), key=lambda t: list(WAITING).index(t["state"]))
    lines = [
        f"{t['id']} {t['title']} ({t['case_id']} {t['case_title']}): {WAITING[t['state']]}" for t in rows[:5]
    ]
    return "\nComing up for this user:\n" + "\n".join(lines) if lines else ""


def take(args):
    got(args, call("POST", f"/v1/tickets/{args.id}/claim", {**claim_body(args), "takeover": args.takeover}))


def show(args):
    x = args.id or held()[0]
    if x.startswith("C-"):
        c = call("GET", f"/v1/cases/{x}")
        return out(args, c, case_text(c, args.full))
    t = call("GET", f"/v1/tickets/{x}")
    c = call("GET", f"/v1/cases/{t['case_id']}")
    out(args, {"ticket": t, "case": c}, f"{ticket_text(t)}\n\n{case_text(c, args.full, skip=x)}")


def list_(args):
    if args.cases:
        rows = call("GET", "/v1/cases")
        text = "\n".join(
            f"{c['id']} [{c['state']}] {c['title']} ({c['project']}) {c['tickets'] or ''}" for c in rows
        )
        return out(args, rows, text or "No cases.")
    q = [("mine", "true")] if args.mine else []
    q += [("state", s) for s in (args.state or "").split(",") if s]
    rows = call("GET", "/v1/tickets?" + urllib.parse.urlencode(q))
    text = "\n".join(
        f"{t['id']} [{t['state']}] {t['title']} ({t['case_id']} {t['case_title']})"
        + (
            f" held by {t['lease_owner']}"
            if t["lease_owner"]
            else f" for {t['assignee']}"
            if t["assignee"]
            else ""
        )
        + (f" requires {', '.join(t['requires'])}" if t["requires"] else "")
        for t in rows
    )
    out(args, rows, text or "No tickets.")


def note(args):
    tid, _ = act(args, "note", text=args.text)
    print(f"Noted on {tid}.")


def renew(args):
    tid, r = act(args, "heartbeat")
    print(f"{tid} is yours until {r['lease_expires_at']}.")


def attach(args):
    tid, lease = held(args.ticket)
    if args.uri:
        r = call(
            "POST",
            f"/v1/tickets/{tid}/links",
            {"lease": lease, "name": args.name or args.uri[:200], "uri": args.uri},
            ticket=tid,
        )
    elif args.file:
        p = Path(args.file)
        name = urllib.parse.quote(args.name or p.name, safe="")
        r = call(
            "PUT",
            f"/v1/tickets/{tid}/files/{name}?lease={lease}",
            raw=p.read_bytes(),
            ticket=tid,
            timeout=120,
        )
    else:
        raise Fail("give a file or --uri")
    print(f"Attached {r['id']} {r['name']} to {tid}.")


def given(fields, pairs):
    """name=value for every field. For a file, @path or a path uploads it, and a link stays a link."""
    if bad := [p for p in pairs if "=" not in p]:
        raise Fail(f"write inputs as name=value, not '{bad[0]}'")
    kinds = {a["name"]: a for a in fields}
    values, paths = {}, {}
    for name, value in (p.split("=", 1) for p in pairs):
        a = kinds.get(name)
        if a and a["type"] == "file":
            path = Path(value.removeprefix("@")).expanduser()
            if path.is_file():
                paths[name, len(values.setdefault(name, []))] = path
                value = str(path)
            elif value.startswith("@") or not re.match(r"[a-zA-Z][a-zA-Z0-9+.-]+://|\\\\|[UA]-\d+$", value):
                raise Fail(f"there is no file {path}")
            values.setdefault(name, []).append(value)
        elif a and a["type"] == "choice" and a["many"]:
            values[name] = [*values[name], value] if name in values else value if "," in value else [value]
        else:
            values[name] = value
    # Only when all of them exist, so that a typing error does not leave half of them on the server.
    for (name, i), path in paths.items():
        values[name][i] = upload(path)
    return values


def upload(path):
    name = urllib.parse.quote(path.name, safe="")
    return call("PUT", f"/v1/uploads/{name}", raw=path.read_bytes(), timeout=300)["id"]


def fill(args):
    """What the user gave for the fields of this step."""
    tid, lease = held(args.ticket)
    fields = call("GET", f"/v1/tickets/{tid}").get("asks")
    if not fields:
        raise Fail(f"{tid} asks for nothing. Attach a file with: batonlane attach FILE")
    r = call(
        "POST", f"/v1/tickets/{tid}/fill", {"lease": lease, "values": given(fields, args.values)}, ticket=tid
    )
    print(f"Filled in on {tid}:\n" + "\n".join(f"- {k}: {v}" for k, v in r["answers"].items()))


def fields_of(name):
    """What an active workflow asks for at the start. A server from before there were types only has names."""
    w = next((w for w in call("GET", "/v1/workflows") if w["name"] == name and w["state"] == "active"), None)
    about = (w or {}).get("about") or {}
    plain = {
        "label": "",
        "type": "text",
        "required": True,
        "many": False,
        "options": [],
        "accept": [],
        "help": "",
    }
    return about.get("fields") or [{**plain, "name": n} for n in about.get("inputs", [])]


def save_as(aid, name):
    """The name the file was attached under. The server sent it, so it may not pick a folder or replace a file."""
    name = re.sub(r'[\x00-\x1f<>:"/\\|?*]+', "_", name).lstrip(".").rstrip(". ")[:150]
    return name if name and not os.path.lexists(name) else f"{aid}-{name}".rstrip("-")


def fetch(args):
    r = call("GET", f"/v1/artifacts/{args.id}", timeout=120)
    if isinstance(r, dict):
        return print(f"{args.id} is a link: {r['uri']}")
    path = Path(args.output or save_as(args.id, r.name))
    path.write_bytes(r)
    print(f"Saved {args.id} to {path} ({len(r)} bytes).")


def finish(args, action, say, **body):
    tid, r = act(args, action, **body)
    forget(tid)
    print(say.format(tid=tid, **r))


def done(args):
    if args.file:
        h = json.loads(sys.stdin.read() if args.file == "-" else Path(args.file).read_text(encoding="utf-8"))
    elif args.summary:
        h = {"summary": args.summary}
    else:
        raise Fail("give -f handoff.json or --summary")
    missing = gaps(args, h)
    if missing:
        raise Fail(
            f"{held(args.ticket)[0]} is NOT finished yet. Batonlane read your handoff, and the next step may miss this:\n"
            + "\n".join(f"- {m}" for m in missing)
            + "\nAdd what is right and run `done` again. If it does not apply, run the same command again: this is asked only once."
        )
    ticket = call("GET", f"/v1/tickets/{held(args.ticket)[0]}")
    skill = ticket.get("skill")
    finish(
        args,
        "done",
        "{tid} is now '{state}'.",
        handoff=h,
        skill_version=skill and skill_version(skill),
        result=args.result,
    )
    if said := after(ticket):
        print(said)


def after(ticket):
    """Who goes on now, so that nobody has to look it up. The step is finished already: nothing here may fail it."""
    try:
        me, c = call("GET", "/v1/me")["name"], call("GET", f"/v1/cases/{ticket['case_id']}")
        now = {t["id"]: t for t in c["tickets"]}
        mine = now[ticket["id"]]
        if mine["state"] == "review":
            return f"Next: {reviewer(mine)} reviews it on the web page: {page('review')}"
        if c["state"] == "done":
            return f"That was the last step. The whole run: {page('cases/' + c['id'])}"
        lines = []
        for t in c["tickets"]:
            if ticket["id"] not in t["needs"] or t["state"] not in ("ready", "approval", "blocked"):
                continue
            line = f"Next: {t['id']} {t['title']}, "
            whom = t["assignee"] or " or ".join(t.get("candidates") or [])
            if t["state"] == "blocked":
                left = [n for n in t["needs"] if n in now and now[n]["state"] not in ("done", "skipped")]
                line += f"when {', '.join(left)} is finished too"
            elif t["state"] == "approval":
                line += f"after a person has approved it on the web page: {page('review')}"
            elif not whom or me in (t["assignee"], *(t.get("candidates") or [])):
                line += ("for this user" if whom else "for anyone") + f": batonlane take {t['id']}"
            else:
                line += f"for {whom}. They find it by asking their own agent what is next, or on the web page"
            lines.append(line)
        return "\n".join(lines)
    except (Fail, KeyError, TypeError):
        return ""


def answer_to(qid, patience):
    """Wait for the server's agent. Still 'thinking' when the patience runs out."""
    end = time.monotonic() + patience
    while True:
        left = max(0, min(20, int(end - time.monotonic())))
        r = call("GET", f"/v1/consults/{qid}?wait={left}")
        if r["state"] != "thinking" or not left:
            return r


def gaps(args, handoff):
    """What the server's agent finds missing in a handoff. Whatever goes wrong here must not keep a step from ending."""
    tid, lease = held(args.ticket)
    try:
        qid = call("POST", f"/v1/tickets/{tid}/check", {"lease": lease, "handoff": handoff})["id"]
        return answer_to(qid, 60)["result"].get("missing", []) if qid else []
    except Fail:
        return []


def consult(args):
    """Ask the server's agent, which sees the whole case, the queue and everyone's skills."""
    if args.more:
        qid = args.more
    elif args.text:
        tid = args.ticket or os.environ.get("BATONLANE_TICKET")
        if not tid and len(leases_held()) == 1:
            tid = next(iter(leases_held()))
        qid = call("POST", "/v1/consults", {"text": args.text, "ticket": tid})["id"]
    else:
        raise Fail("what is the question?")
    r = answer_to(qid, 90)
    if r["state"] == "failed":
        raise Fail(r["result"]["error"])
    if r["state"] == "thinking":
        return out(args, r, f"Still thinking. Get the answer with: batonlane consult --more {qid}")
    lines = [r["result"]["answer"]]
    if r["result"]["commands"]:
        lines.append(
            "\nWhat you could do next. This is advice; it allows nothing that was not allowed before:"
        )
        lines += [f"  batonlane {shlex.join(c)}" for c in r["result"]["commands"]]
    out(args, r, "\n".join(lines))


def ask(args):
    finish(
        args,
        "ask",
        "{tid} waits for an answer on the dashboard. Tell the user, and stop work on it.",
        text=args.text,
        options=args.option,
    )


def suggest(args):
    """For the owner of the workflow. Works after the ticket is finished too, so it needs no lease."""
    tid = args.ticket or held()[0]
    call("POST", f"/v1/tickets/{tid}/suggest", {"text": args.text})
    print("Saved. Whoever changes this workflow next will see it.")


def release(args):
    finish(
        args, "release", "{tid} is back in the queue.", text=args.text, after=seconds(args.after), to=args.to
    )


def fail(args):
    finish(args, "fail", "{tid} is now '{state}'.", text=args.text, retry=not args.final)


def rework(args):
    tid, r = act(args, "rework", target=args.target, text=args.text)
    forget(tid)
    print(f"{tid} was sent back. These steps are done again:")
    for x in r["new_tickets"]:
        t = call("GET", f"/v1/tickets/{x}")
        who = t["assignee"] or ", ".join(t["candidates"]) or "anyone"
        print(f"{x} {t['title']} ({t['state']}, {who})")


def new(args):
    body = {"title": args.title, "goal": args.goal, "project": args.project, "external_ref": args.ref}
    if args.workflow:
        body.update(workflow=args.workflow, inputs=given(fields_of(args.workflow), args.input))
    elif args.steps:
        body["steps"] = json.loads(Path(args.steps).read_text(encoding="utf-8"))
    else:
        raise Fail("give --workflow or --steps")
    c = call("POST", "/v1/cases", body)
    out(args, c, case_text(c))


def start(args):
    """Create a case from a workflow and take its first step, if that step is the user's."""
    everything = call("GET", "/v1/workflows")
    rows = [w for w in everything if w["state"] == "active"]
    w = next((w for w in rows if w["name"] == args.workflow), None)
    if not w:
        if any(x["name"] == args.workflow and x.get("archived_at") for x in everything):
            raise Fail(
                f"the workflow '{args.workflow}' is archived. Its owner can restore it on the web page"
            )
        raise Fail(
            f"no active workflow '{args.workflow}'. There are: {', '.join(x['name'] for x in rows) or 'none'}"
        )
    fields = fields_of(args.workflow)
    names = {i.partition("=")[0] for i in args.inputs}
    if missing := [a for a in fields if a["required"] and a["name"] not in names]:
        rest = [a for a in fields if not a["required"] and a["name"] not in names]
        raise Fail(
            "ask the user for:\n"
            + "\n".join(f"- {field_text(a)}" for a in missing + rest)
            + f"\nThen: batonlane start {args.workflow} "
            + " ".join(f"{a['name']}={'@path' if a['type'] == 'file' else '...'}" for a in missing)
        )
    about = [Path(i.partition("=")[2].lstrip("@")).name if a["type"] == "file" else i.partition("=")[2]
             for i in args.inputs for a in fields if a["name"] == i.partition("=")[0]]  # fmt: skip
    inputs = given(fields, args.inputs)
    title = args.title or " ".join(" ".join([args.workflow, *about]).split())[:200]
    c = call("POST", "/v1/cases", {"title": title, "goal": w["about"]["description"][:4000],
                                   "project": args.project, "workflow": args.workflow, "inputs": inputs})  # fmt: skip
    r = call("POST", "/v1/claim", {**claim_body(args), "case": c["id"]})
    if r:
        return got(args, r)
    out(args, c, f"Started {c['id']}, but its first step is not yours to take now.\n\n{case_text(c)}")


def local_skills():
    """SKILL.md files that the tools on this machine can already use, by name."""
    home, here, found = Path.home(), Path.cwd(), {}
    for base in (here, home):
        for sub in (".claude/skills", ".agents/skills", ".opencode/skills", ".config/opencode/skills"):
            for f in sorted((base / sub).glob("*/SKILL.md")):
                found.setdefault(f.parent.name, f)
    return found


def skill_version(name):
    """The same short hash that the server shows for the text of its copy."""
    path = local_skills().get(name)
    try:
        body = path.read_text(encoding="utf-8").replace("\x00", "") if path else ""
    except (OSError, UnicodeDecodeError):
        return None
    return hashlib.sha256(body.encode()).hexdigest()[:12] if body else None


def skills(args):
    if args.publish:
        have = local_skills()
        for name in args.publish.split(","):
            path = Path(name) / "SKILL.md" if (Path(name) / "SKILL.md").is_file() else have.get(name)
            if not path:
                raise Fail(f"no skill '{name}' on this machine. There are: {', '.join(have) or 'none'}")
            r = call("POST", "/v1/skills", {"body": path.read_text(encoding="utf-8")})
            print(f"Published {r['name']}. Everyone can see its SKILL.md now.")
        return
    if args.install or args.update:
        return install(args.install or args.update, bool(args.update))
    r = call("GET", "/v1/skills")
    have = local_skills()
    lines = [
        f"{'[ ]' if s['name'] not in have else '[x]' if s.get('version') in (None, skill_version(s['name'])) else '[!]'} {s['name']} ({s['owner'] or '-'}): {clip(s['description'], 160)}"
        for s in r["skills"]
    ]
    out(
        args,
        r,
        "\n".join(["[x] is installed here, [!] is installed but differs from the team's", *lines])
        if lines
        else "The catalog is empty.",
    )


def install(name, update=False):
    """Put a skill from the catalog where all three tools find it. Only `update` replaces one, and keeps the old."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name):
        raise Fail(f"'{name}' cannot be installed by this command")
    have = local_skills().get(name)
    if have and not update:
        return print(
            f"You already have it: {have}. To replace it with the team's: batonlane skills --update {name}"
        )
    if update and not have:
        raise Fail(f"you do not have {name} yet. Get it with: batonlane skills --install {name}")
    data = call("GET", f"/v1/skills/{urllib.parse.quote(name)}/files", timeout=120)
    main, claude = (Path.home() / d / "skills" / name for d in (".agents", ".claude"))
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        members = tar.getmembers()
        for m in members:
            p = Path(m.name)
            if not m.isfile() or p.is_absolute() or ".." in p.parts:
                raise Fail(f"unexpected entry in the archive: {m.name}")
        if update:
            mine = [d for d in (main, claude) if os.path.lexists(d)]
            if (
                not mine
                or have.parent not in mine
                or any(d.is_symlink() and d.resolve() != main.resolve() for d in mine)
            ):
                raise Fail(f"{have.parent} was not installed by Batonlane, so update it where it came from")
            old = Path.home() / ".batonlane" / "replaced" / f"{name}-{time.strftime('%Y%m%d-%H%M%S')}"
            for i, d in enumerate(mine):
                if d.is_symlink():
                    d.unlink()
                else:
                    old.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                    shutil.move(str(d), str(old) + (f"-{i}" if i else ""))
            print(f"Kept your old copy in {old}")
        for m in members:
            target = main / m.name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(tar.extractfile(m).read())
            target.chmod(0o755 if m.mode & 0o100 else 0o644)
    if not os.path.lexists(claude):
        claude.parent.mkdir(parents=True, exist_ok=True)
        try:
            claude.symlink_to(main, target_is_directory=True)
        except OSError:
            shutil.copytree(main, claude)
    print(
        f"Installed {name}. Your tool may list it only in the next session, so read it now: {main / 'SKILL.md'}"
    )


def add(args):
    split = lambda s: [x for x in (s or "").split(",") if x]
    key = args.key or re.sub(r"[^a-z0-9]+", "-", args.title.lower()).strip("-")[:40] or "extra"
    t = call("POST", f"/v1/cases/{args.case}/tickets", {
        "key": key, "title": args.title, "instructions": args.instructions, "needs": split(args.needs),
        "requires": split(args.requires), "assignee": args.to,
    })  # fmt: skip
    out(args, t, f"Added {t['id']} [{t['state']}] {t['title']}")


def workflows(args):
    if args.save:
        r = call("POST", "/v1/workflows", raw=Path(args.save).read_bytes())
        return print(
            f"Saved {r['name']} version {r['version']} as a draft. "
            "Try it and ask a colleague for a review on its page."
        )
    rows = call("GET", "/v1/workflows")
    for w in rows:
        if w.get("archived_at"):
            w["state"] = "archived"
    if args.show:
        rows = [w for w in rows if w["name"] == args.show][:1]
        return out(args, rows, rows[0]["source"] if rows else "No such workflow.")
    out(
        args,
        rows,
        "\n".join(
            f"{w['name']}@{w['version']} [{w['state']}] by {w['created_by']}"
            + (f": {clip(w['about']['description'], 160)}" if w.get("about") else "")
            + (
                f" (asks for: {', '.join(asked_for(w['about']))})"
                if w.get("about") and w["about"]["inputs"]
                else ""
            )
            for w in rows
        )
        or "None.",
    )


def asked_for(about):
    files = {a["name"] for a in about.get("fields", []) if a["type"] == "file"}
    return [f"{i} (file)" if i in files else i for i in about["inputs"]]


def seconds(text):
    m = re.fullmatch(r"(\d+)([smhd]?)", text)
    if not m:
        raise Fail(f"bad duration '{text}', use for example 30m, 2h or 1d")
    return int(m[1]) * {"": 1, "s": 1, "m": 60, "h": 3600, "d": 86400}[m[2]]


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(prog="batonlane", description="Work from the Batonlane ticket queue.")
    p.add_argument("--json", action="store_true", help="print the raw answer of the server")
    sub = p.add_subparsers(dest="cmd", required=True, metavar="command")

    def cmd(name, fn, help_, ticket=False):
        s = sub.add_parser(name, help=help_)
        s.set_defaults(fn=fn)
        if ticket:
            s.add_argument("-t", "--ticket", help="which ticket, if you hold more than one")
        return s

    s = cmd("login", login, "connect this machine to the server")
    s.add_argument("--url", help="the server. Can be left out the next time")
    s.add_argument("--token", help="use this token instead of confirming in the browser")
    s.add_argument(
        "--ask-token", action="store_true", help="type a token instead of confirming in the browser"
    )
    s.add_argument("--wait", type=int, default=100, help="seconds to wait for the confirmation (default 100)")
    s.add_argument("--can", help="what this machine can do, comma separated")
    cmd("whoami", whoami, "who you are and what you hold")
    cmd("guide", guide, "for a new user: what is waiting, what they can start, and what to say")
    for name, fn, help_ in (
        ("next", next_, "take the next ticket you can do"),
        ("take", take, "take one ticket by id"),
    ):
        s = cmd(name, fn, help_)
        s.add_argument("--can", help="what you can do, comma separated")
        s.add_argument(
            "--hold", default="4h", help="how long it stays yours without any command (default 4h)"
        )
        if name == "next":
            s.add_argument("--case", help="only from this case")
            s.add_argument("--wait", type=int, default=0, help="seconds to wait for a ticket, up to 25")
        else:
            s.add_argument("id")
            s.add_argument(
                "--takeover", action="store_true", help="move your own running ticket to this machine"
            )
    s = cmd("show", show, "show a ticket or a case")
    s.add_argument("id", nargs="?")
    s.add_argument("--full", action="store_true", help="nothing shortened, replaced steps included")
    s = cmd("list", list_, "list tickets or cases")
    s.add_argument("--mine", action="store_true")
    s.add_argument("--state", help="comma separated")
    s.add_argument("--cases", action="store_true")
    s = cmd("note", note, "save a finding on the ticket", ticket=True)
    s.add_argument("text")
    cmd("renew", renew, "keep the ticket longer", ticket=True)
    s = cmd("attach", attach, "attach a file or a link", ticket=True)
    s.add_argument("file", nargs="?")
    s.add_argument("--uri")
    s.add_argument("--name")
    s = cmd("fill", fill, "enter what the user gave for this step", ticket=True)
    s.add_argument(
        "values", nargs="+", metavar="NAME=VALUE", help="for a file: NAME=@path, more than once for several"
    )
    s = cmd("fetch", fetch, "download an attached file")
    s.add_argument("id")
    s.add_argument("-o", "--output")
    s = cmd("done", done, "finish the ticket with a handoff", ticket=True)
    s.add_argument("-f", "--file", help="handoff JSON file, or - for standard input")
    s.add_argument("--summary")
    s.add_argument("--result", help="how it turned out, for a step that lists results")
    s = cmd("ask", ask, "park the ticket until a person answers", ticket=True)
    s.add_argument("text")
    s.add_argument(
        "--option", action="append", default=[], help="an answer to pick with one click. Up to 6 times"
    )
    s = cmd("consult", consult, "ask Batonlane's agent, which sees the whole case and the queue", ticket=True)
    s.add_argument("text", nargs="?")
    s.add_argument("--more", metavar="Q-1", help="get an answer that took longer")
    s = cmd("suggest", suggest, "tell the owner of the workflow what to improve", ticket=True)
    s.add_argument("text")
    s = cmd("release", release, "give the ticket back unfinished", ticket=True)
    s.add_argument("text")
    s.add_argument("--after", default="0", help="not before this long, for example 2h")
    s.add_argument("--to", help="only this person may take it")
    s = cmd("fail", fail, "report that the ticket could not be done", ticket=True)
    s.add_argument("text")
    s.add_argument("--final", action="store_true", help="do not retry")
    s = cmd("rework", rework, "send the case back to an earlier ticket", ticket=True)
    s.add_argument("target")
    s.add_argument("text")
    s = cmd("new", new, "create a case")
    s.add_argument("title")
    s.add_argument("--goal", default="")
    s.add_argument("--project", default="default")
    s.add_argument("--workflow")
    s.add_argument("--input", action="append", default=[], metavar="KEY=VALUE")
    s.add_argument("--steps", help="JSON file with a list of steps")
    s.add_argument("--ref", help="your own unique id, so that a repeat does not make a second case")
    s = cmd("start", start, "start a workflow and take its first step")
    s.add_argument("workflow")
    s.add_argument("inputs", nargs="*", metavar="NAME=VALUE")
    s.add_argument("--title")
    s.add_argument("--project", default="default")
    s.add_argument("--can", help="what you can do, comma separated")
    s.add_argument("--hold", default="4h", help="how long the step stays yours without any command")
    s = cmd("skills", skills, "list, install or publish skills")
    s.add_argument("--install", metavar="NAME")
    s.add_argument("--update", metavar="NAME", help="replace your copy with the team's")
    s.add_argument(
        "--publish", metavar="NAME", help="share the SKILL.md of skills on this machine, comma separated"
    )
    s = cmd("add", add, "add a ticket to a case")
    s.add_argument("case")
    s.add_argument("title")
    s.add_argument("--instructions", default="")
    s.add_argument("--key")
    s.add_argument("--needs", help="ticket ids it waits for, comma separated")
    s.add_argument("--requires", help="capabilities, comma separated")
    s.add_argument("--to", help="only this person may take it")
    s = cmd("workflows", workflows, "list, show or save workflows")
    s.add_argument("--show", metavar="NAME")
    s.add_argument("--save", metavar="FILE")

    args = p.parse_args()
    try:
        args.fn(args)
    except (Fail, OSError, ValueError) as e:
        print(f"batonlane: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
