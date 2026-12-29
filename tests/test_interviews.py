"""The workflows of eleven interviews, run from start to end in every way they can go.

At each moment everyone tries to do what is not theirs: to start before the approval, to take a step of someone else, to
decide out of turn, or to hand over without the files. What the person set in the interview has to hold for all of them."""

from pathlib import Path

import pytest
import yaml
from batonlane_server import workflow

BUILT = yaml.safe_load((Path(__file__).parent / "interviews.yaml").read_text())
STARTERS = {
    "firmware-build-check": "dana", "bench-test-gates": "leo", "nightly-regression": "mia",
    "three-lab-test": "nina", "weekly-test-report": "eva", "customer-issue-repro": "sam",
    "hotfix-verification": "amy", "bench-test-gates-2": "leo", "nightly-regression-haiku": "mia", "hotfix-verification-haiku": "amy", "requirement-testing": "ken",
}  # fmt: skip


def ways(w):
    """Every result the steps can end with, and every way back, once each."""
    asks = [s for s in w["steps"] if s.get("results")]
    assert len(asks) <= 1  # else this would have to combine them
    results = [(s["key"], r) for s in asks for r in s["results"]] or [None]
    back = [(s["key"], r["to"]) for s in w["steps"] for r in s.get("rework", [])]
    return [(r, None) for r in results] + [(None, b) for b in back]


CASES = [
    pytest.param(w, r, b, id=f"{w['name']}-{r and r[1]}-{b and '>'.join(b)}")
    for w in BUILT
    for r, b in ways(w)
]


class Walk:
    def __init__(self, w, user, admin):
        steps = [{k: v for k, v in s.items() if k != "gate"} for s in w["steps"]]
        self.team = {n: user(name=n, scopes=["work", "approve"]) for n in people(w) | {"zoe"}}
        text = yaml.safe_dump({k: v for k, v in w.items() if k not in ("about", "steps")} | {"steps": steps})
        saved = admin.api.post("/v1/workflows", content=text, headers=admin.headers).json()
        admin("POST", f"/workflows/{w['name']}/{saved['version']}/activate")
        self.starter, self.steps = STARTERS[w["name"]], {s["key"]: s for s in w["steps"]}
        body = {"title": "t", "workflow": w["name"], "inputs": {i: "x" for i in w["inputs"]}}
        self.case = self.team[self.starter]("POST", "/cases", body, 201)["id"]
        self.done, self.decided = [], []

    def now(self):
        tickets = self.team[self.starter]("GET", f"/cases/{self.case}")["tickets"]
        return {t["key"]: t for t in tickets if t["state"] != "superseded"}

    def doer(self, key):
        who = self.steps[key]["assignee"]
        return {"@starter": self.starter, "@anyone": "zoe"}.get(who, one_of(who)[-1])

    def refused(self, names, method, path, body):
        for n in sorted(names):
            assert self.team[n].api.request(method, f"/v1{path}", json=body, headers=self.team[n].headers).status_code in (403, 409), n  # fmt: skip

    def decide(self, t, judges):
        """Each of them agrees, in the order of the workflow, and nobody else can."""
        path, yes = f"/tickets/{t['id']}/decision", {"approve": True}
        for either in map(one_of, judges):
            judge = either[-1]
            self.refused(self.team.keys() - set(either), "POST", path, yes)
            self.team[judge]("POST", path, yes)
            self.decided.append((t["key"], judge))

    def do(self, key, result=None, back=None):
        s, me = self.steps[key], self.team[self.doer(key)]
        t = self.now()[key]
        if s.get("approvers"):
            assert t["state"] == "approval"
            self.refused(self.team, "POST", f"/tickets/{t['id']}/claim", {})
            self.decide(t, s["approvers"])
        if s["assignee"] != "@anyone":
            self.refused(
                self.team.keys() - set(one_of(s["assignee"])) - {me.name},
                "POST",
                f"/tickets/{t['id']}/claim",
                {},
            )
        lease = me("POST", f"/tickets/{t['id']}/claim", {})["lease"]
        if back:
            target = self.now()[back]["id"]
            return me(
                "POST", f"/tickets/{t['id']}/rework", {"lease": lease, "target": target, "text": "wrong"}
            )
        body = {"lease": lease, "handoff": {"summary": "ok"}}
        for name in s.get("outputs", []):
            assert name in str(me("POST", f"/tickets/{t['id']}/done", body, 422)["detail"])
            me(
                "POST",
                f"/tickets/{t['id']}/links",
                {"lease": lease, "name": name, "uri": "https://x.test/1"},
                201,
            )
        if s.get("results"):
            assert "how it turned out" in me("POST", f"/tickets/{t['id']}/done", body, 422)["detail"]
            body["result"] = result or s["results"][0]
        me("POST", f"/tickets/{t['id']}/done", body)
        if s.get("reviewers"):
            after = [k for k, x in self.steps.items() if key in x.get("needs", [])]
            assert all(self.now()[k]["state"] == "blocked" for k in after)
            self.decide(t, s["reviewers"])
        self.done.append(key)

    def go(self, results, stop=None):
        """Do whatever can be done until nothing is left, or until `stop` can be done."""
        for _ in range(40):
            can = [k for k, t in self.now().items() if t["state"] in ("ready", "approval")]
            if not can or stop in can:
                return can
            for k in can:
                waits = self.now()
                assert all(
                    waits[n]["state"] == "done" or waits[n]["unused"] for n in self.steps[k].get("needs", [])
                )
                self.do(k, results.get(k))
        raise AssertionError("it never ends")


def one_of(who):
    """ "bob, eva" is either of them."""
    return [x.strip() for x in who.split(",")]


def people(w):
    named = {p for s in w["steps"] for p in [s["assignee"], *s.get("approvers", []), *s.get("reviewers", [])]}
    return {p for some in named for p in one_of(some) if p[0] != "@"} | {STARTERS[w["name"]]}


@pytest.mark.parametrize("w, result, back", CASES)
def test_it_runs_as_it_was_told(w, result, back, user, admin):
    walk = Walk(w, user, admin)
    results = dict([result]) if result else {}
    if back:
        at, to = back
        for s in w["steps"]:  # a branch that leads there
            if s.get("only_if") and s["key"] in before(walk.steps, at):
                results[s["only_if"]["step"]] = s["only_if"]["results"][0]
        if walk.steps[at].get("reviewers"):  # the reviewer sends it back
            walk.go(results, at)
            nobody = walk.steps[at].pop("reviewers")
            walk.do(at)
            walk.steps[at]["reviewers"] = nobody
            judge, path = walk.team[one_of(nobody[0])[0]], f"/tickets/{walk.now()[at]['id']}/decision"
            judge("POST", path, {"approve": False, "comment": "wrong", "back_to": walk.now()[to]["id"]})
        else:
            walk.go(results, at)
            walk.do(at, back=to)
        assert walk.now()[to]["state"] in ("ready", "approval") and walk.now()[at]["state"] == "blocked"
        walk.done.clear()
    walk.go(results)
    end = walk.now()
    left_out = {k for k, t in end.items() if t["unused"]}
    assert {k for k, t in end.items() if t["state"] == "done"} | left_out == set(walk.steps)
    assert walk.team[walk.starter]("GET", f"/cases/{walk.case}")["state"] == "done"
    if result:
        assert left_out == LEFT_OUT[result[1]] & set(walk.steps)
        assert set(walk.done) == set(walk.steps) - left_out
    if back:
        assert walk.done[0] == back[1] and back[0] in walk.done


def before(steps, key):
    found = {key}
    for n in steps[key].get("needs", []):
        found |= before(steps, n)
    return found


# What the person in the interview said that nobody does then
LEFT_OUT = {
    "有失敗": set(), "全部通過": {"open-issues"},
    "全過": {"triage-log", "open-issue", "notify-build"}, "有掛（三成以內）": {"notify-build"},
    "掛超過三成": {"triage-log", "open-issue", "write-report"},
    "重複": {"request-log", "read-spec", "write-cases", "reproduce", "analyze-log", "open-issue"}, "不是重複": set(),
    "all passed": {"investigate-fails", "notify-submitter"}, "some failed": {"notify-submitter"},
    "over 30% failed": {"investigate-fails", "write-report"}, "triage is done": set(),
    "可以出報告": set(), "build 不能用": {"write-report"},
    "hotfix is broken": {"report", "write-report"}, "hotfix is fine": set(),
}  # fmt: skip


def test_the_file_is_what_the_page_would_publish():
    for w in BUILT:
        made = workflow.parse(yaml.safe_dump({k: v for k, v in w.items() if k != "about"}))
        assert [s.key for s in made.steps] == [s["key"] for s in w["steps"]]
