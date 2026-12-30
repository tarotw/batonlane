#!/usr/bin/env python3
"""Does a relay between people and their own agents work here? One made-up case, three people, and a list of checks.

  export BATONLANE_ADMIN_TOKEN=...                       # from .env, only on the machine of whoever runs this
  python3 relay.py start --url https://batonlane.example.com --people alice,bob,carol
  python3 relay.py check --url https://batonlane.example.com C-3

The people work in OpenCode, Codex or Claude Code, with the batonlane-tickets skill. `start` prints what each of them does.
Only the standard library is needed. The devices and the numbers are made up.
"""

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request

LIMITS = "response time at most 5.0 ms, temperature at most 45 °C"
READINGS = {  # device: response time, temperature
    "D1": (4.1, 39), "D2": (5.6, 41), "D3": (3.9, 44), "D4": (4.8, 47), "D5": (4.9, 40), "D6": (5.0, 45),
}  # fmt: skip
OVER = {
    d for d, (ms, c) in READINGS.items() if ms > 5.0 or c > 45
}  # D4 is only found by whoever checks the temperature
AGENTS = ("opencode", "codex", "claude-code")

TEXT = {
    "en": {
        "title": "Relay check", "ok": "all within limits", "bad": "some over the limit",
        "plan": ("Write the check plan", "Write plan.md, at most 15 lines: how to check the response time of the six devices D1 to D6 against its limit, and in which order."),
        "back": "the plan leaves out the temperature",
        "measure": ("Check the readings", ("First read plan.md. If it does not say that the temperature is checked too, do not go on: send the case back to the plan and say what is missing. "
                    "Otherwise compare these readings with the limits ({limits}; exactly at the limit is fine) and write results.csv with one line per device: device,ms,celsius,verdict\n{readings}")),
        "clear": ("Write the release note", "One sentence: everything is within the limits."),
        "diagnose": ("Name the devices over the limit", "Write causes.md: only the devices that are over a limit, with which limit and by how much."),
        "report": ("Write the report", "Write report.md, at most 15 lines: how many devices were checked, which are over a limit and why, and what should happen next. Use only what the steps before left."),
    },
    "zh": {
        "title": "接力檢查", "ok": "全部合格", "bad": "有裝置超標",
        "plan": ("寫檢查計畫", "寫一份 plan.md，15 行以內：怎麼檢查 D1 到 D6 六台裝置的回應時間有沒有超標，以及先後順序。"),
        "back": "計畫漏了溫度",
        "measure": ("檢查數據", ("先讀 plan.md。如果裡面沒有說也要檢查溫度，就不要往下做：把工作退回寫計畫那一步，說明漏了什麼。"
                    "有的話，拿下面的數據和上限比對（{limits}；剛好等於上限算合格），寫成 results.csv，每台一行：device,ms,celsius,verdict\n{readings}")),
        "clear": ("寫放行說明", "一句話：全部都在上限以內。"),
        "diagnose": ("列出超標的裝置", "寫 causes.md：只列超標的裝置，寫出超過哪一項上限、超過多少。"),
        "report": ("寫報告", "寫 report.md，15 行以內：檢查了幾台、哪些超標和原因、接下來該做什麼。只用前面步驟留下的內容。"),
    },
}  # fmt: skip

SAY = {
    "en": """Started {id}. Everyone says this to their own agent, in a new session and in an empty folder:

  1. {a}: "What should I work on next?"    (writes the plan)
  2. {c}: on the web page, under Review: approve that the check may start
  3. {b}: "What should I work on next?"    (has to notice that the temperature is missing, and send it back)
  4. {a}: "What should I work on next?"    (corrects the plan)
  5. {c}: approve again on the web page
  6. {b}: "What should I work on next?"    (checks the readings)
  7. {b}: "What should I work on next?"    (names the devices, if the agent did not go on by itself)
  8. {c}: "What should I work on next?"    (writes the report)
  9. {a}: on the web page, under Review: accept the report

Tell the agents nothing else. If one gets stuck, write down what it did: that is the result of the test.
Then: python3 relay.py check --url {url} {id}""",
    "zh": """已開始 {id}。每個人都對自己的 agent 說同一句話，開新的對話，放在空的資料夾裡：

  1. {a}：「接下來做什麼？」　（寫計畫）
  2. {c}：到網頁的「審核」，核准檢查可以開始
  3. {b}：「接下來做什麼？」　（要自己發現計畫漏了溫度，並退回）
  4. {a}：「接下來做什麼？」　（補好計畫）
  5. {c}：到網頁再核准一次
  6. {b}：「接下來做什麼？」　（檢查數據）
  7. {b}：「接下來做什麼？」　（列出超標的裝置；agent 已經自己接著做就跳過）
  8. {c}：「接下來做什麼？」　（寫報告）
  9. {a}：到網頁的「審核」，通過這份報告

不要再多教 agent 什麼。如果它卡住，把它做了什麼記下來，那就是測試結果。
然後執行：python3 relay.py check --url {url} {id}""",
}


class Api:
    def __init__(self, url, token):
        self.url, self.token = url.rstrip("/") + "/v1", token

    def __call__(self, method, path, body=None):
        raw = (
            body.encode()
            if isinstance(body, str)
            else json.dumps(body).encode()
            if body is not None
            else None
        )
        head = {"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"}
        try:
            with urllib.request.urlopen(
                urllib.request.Request(self.url + path, raw, head, method=method), timeout=30
            ) as r:
                data = r.read()
                return (
                    json.loads(data)
                    if "json" in r.headers.get("Content-Type", "")
                    else data.decode(errors="replace")
                )
        except urllib.error.HTTPError as e:
            sys.exit(f"{method} {path}: HTTP {e.code} {e.read().decode(errors='replace')[:300]}")
        except OSError as e:
            sys.exit(f"cannot reach {self.url}: {e}")


def workflow(people, lang):
    """JSON is also YAML, so the server reads it as a workflow file."""
    a, b, c = people
    t = TEXT[lang]
    numbers = "\n".join(f"{d}: {ms} ms, {deg} °C" for d, (ms, deg) in READINGS.items())

    def step(key, who, *needs, **more):
        title, text = t[key]
        text = text.replace("{limits}", LIMITS).replace("{readings}", numbers)
        return {
            "key": key,
            "title": title,
            "instructions": text,
            "assignee": who,
            "needs": list(needs),
            "by": "agent",
            **more,
        }

    steps = [
        step("plan", a, outputs=["plan.md"]),
        step("measure", b, "plan", outputs=["results.csv"], approvers=[c], results=[t["ok"], t["bad"]],
             rework=[{"to": "plan", "when": t["back"]}]),
        step("clear", a, "measure", only_if={"step": "measure", "results": [t["ok"]]}),
        step("diagnose", b, "measure", outputs=["causes.md"], only_if={"step": "measure", "results": [t["bad"]]}),
        step("report", c, "clear", "diagnose", outputs=["report.md"], reviewers=[a]),
    ]  # fmt: skip
    return {
        "name": "relay-check",
        "title": t["title"],
        "description": "examples/evaluation/relay.py",
        "steps": steps,
    }


def start(api, args):
    people = [p.strip().lower() for p in args.people.split(",")]
    if len(set(people)) != 3:
        sys.exit("--people needs three different accounts, for example alice,bob,carol")
    v = api("POST", "/workflows", json.dumps(workflow(people, args.lang), ensure_ascii=False))["version"]
    api("POST", f"/workflows/relay-check/{v}/activate")
    case = api(
        "POST",
        "/cases",
        {"title": TEXT[args.lang]["title"], "workflow": "relay-check", "project": args.project},
    )
    a, b, c = people
    print(SAY[args.lang].format(a=a, b=b, c=c, id=case["id"], url=args.url))


def judge(case, events, read):
    """(what was checked, whether it holds) for a case. `read` gives the text of an attached file."""
    tickets = {}  # key: the attempts, first to last
    for t in case["tickets"]:
        tickets.setdefault(t["key"], []).append(t)
    last = {k: v[-1] for k, v in tickets.items()}
    want = {t["id"]: t["assignee"] for t in case["tickets"]}

    def text(key, name, attempt=-1):
        found = [
            x
            for x in case["artifacts"]
            if x["ticket_id"] == tickets[key][attempt]["id"] and x["name"] == name
        ]
        return read(found[-1]) if found else ""

    def of(kind):
        return [e for e in events if e["type"] == kind]

    def devices(s):
        return set(re.findall(r"\bD[1-6]\b", s))

    claims, decisions = of("ticket.claimed"), of("ticket.approved")
    by_agent = [e for e in claims if (e["platform"] or "").removesuffix("-runner") in AGENTS]
    rows = [line for line in text("measure", "results.csv").splitlines() if devices(line)]
    first = {e["ticket_id"]: e["id"] for e in reversed(claims)}
    allowed = {e["ticket_id"]: e for e in reversed(decisions)}
    measures = [t["id"] for t in tickets["measure"] if t["id"] in first]
    done = [t for t in case["tickets"] if t["state"] == "done" and not t["unused"]]
    used = ", ".join(sorted({e["platform"] for e in claims if e["platform"]})) or "none"
    return [
        ("the case is finished", case["state"] == "done"),
        (f"every step was taken from an agent (seen: {used})", bool(claims) and len(by_agent) == len(claims)),
        ("every step was taken by the person it is for", bool(claims) and all(e["actor"] == want[e["ticket_id"]] for e in claims)),
        ("the check started only after a person approved it",
         bool(measures) and all(m in allowed and allowed[m]["id"] < first[m] for m in measures)),
        ("only people approved, on the web page", bool(decisions) and all(e["platform"] not in AGENTS for e in decisions)),
        ("the incomplete plan was sent back", len(tickets["plan"]) > 1),
        ("the new plan covers the temperature", len(tickets["plan"]) > 1
         and bool(re.search("temperature|溫度|温度", text("plan", "plan.md"), re.IGNORECASE))),
        ("results.csv has the six devices", len(rows) == 6 and devices("\n".join(rows)) == set(READINGS)),
        ("the right result was chosen", last["measure"]["result"] in (TEXT["en"]["bad"], TEXT["zh"]["bad"])),
        ("the other way was left out", last["clear"]["unused"] and not last["diagnose"]["unused"]),
        ("causes.md names exactly the devices over a limit", devices(text("diagnose", "causes.md")) == OVER),
        ("the report names them too", devices(text("report", "report.md")) >= OVER),
        ("every finished step left a handoff", bool(done) and all((t["handoff"] or {}).get("summary") for t in done)),
    ]  # fmt: skip


def check(api, args):
    case, events, after = api("GET", f"/cases/{args.case}"), [], 0
    while page := api("GET", f"/cases/{args.case}/events?after={after}"):
        events, after = events + page, page[-1]["id"]

    def read(x):
        return "" if x["uri"] else api("GET", f"/artifacts/{x['id']}")

    if not {"plan", "measure", "clear", "diagnose", "report"} <= {t["key"] for t in case["tickets"]}:
        sys.exit(f"{args.case} was not started by `relay.py start`")
    found = judge(case, events, read)
    for name, ok in found:
        print(f"{'pass' if ok else 'FAIL'}  {name}")
    good = sum(bool(ok) for _, ok in found)
    print(
        f"\n{good} of {len(found)}. "
        + (
            "The relay works."
            if good == len(found)
            else "Look at the failed ones in the history of the case."
        )
    )
    sys.exit(good != len(found))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="do", required=True)
    for name in ("start", "check"):
        s = sub.add_parser(name)
        s.add_argument("--url", required=True)
        s.add_argument("--project", default="default")
        if name == "start":
            s.add_argument(
                "--people",
                required=True,
                help="three accounts: who plans, who checks, who reports and approves",
            )
            s.add_argument("--lang", choices=("zh", "en"), default="zh")
        else:
            s.add_argument("case")
    args = p.parse_args()
    if not (token := os.environ.get("BATONLANE_ADMIN_TOKEN")):
        sys.exit("set BATONLANE_ADMIN_TOKEN")
    {"start": start, "check": check}[args.do](Api(args.url, token), args)


if __name__ == "__main__":
    main()
