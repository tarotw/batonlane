"""What keeps a relay moving and trustworthy: promised results, named reviewers, reminders, questions with
options, skill versions, and suggestions that find their way back into the workflow."""

import json
import re
import uuid

import pytest
from batonlane_server import config, db, service, workflow
from batonlane_server.errors import Invalid
from playwright.sync_api import expect

from .test_builder import folder, skill_md  # noqa: F401
from .test_builder_page import page_as  # noqa: F401
from .test_cli import batonlane  # noqa: F401
from .test_dashboard import open_as  # noqa: F401


def step(key, *needs, **kw):
    return {"key": key, "title": key, "needs": list(needs), **kw}


def take(w, tid=None):
    got = w("POST", f"/tickets/{tid}/claim" if tid else "/claim", {})
    return got["ticket"]["id"], got["lease"]


def link(w, tid, lease, name):
    w("POST", f"/tickets/{tid}/links", {"lease": lease, "name": name, "uri": "https://example.com/x"}, 201)


def done(w, tid, lease, status=200, **kw):
    return w("POST", f"/tickets/{tid}/done", {"lease": lease, "handoff": {"summary": "ok"}, **kw}, status)


# --- promised results ---


def test_done_waits_for_what_was_promised(case):
    w, _, ids = case([step("a", outputs=["Plan.md", "log-*.txt"]), step("b", "a")])
    tid, lease = take(w)
    assert "Plan.md, log-*.txt" in done(w, tid, lease, 422)["detail"]
    link(w, tid, lease, "plan.md")  # upper and lower case do not matter, everything else does
    link(w, tid, lease, "log-1.txt.bak")
    assert "attached as log-*.txt." in done(w, tid, lease, 422)["detail"]
    assert w("GET", f"/tickets/{ids['b']}")["state"] == "blocked"
    link(w, tid, lease, "log-7.txt")
    assert done(w, tid, lease)["state"] == "done"

    # A copy made by rework makes the same promise, and has to keep it itself.
    tid, lease = take(w)
    new = w("POST", f"/tickets/{tid}/rework", {"lease": lease, "target": ids["a"], "text": "wrong"})
    tid, lease = take(w, new["new_tickets"][0])
    done(w, tid, lease, 422)


def test_names_are_filled_in_and_are_not_expressions():
    wf = workflow.parse("name: x\ninputs: [v]\nsteps: [{key: a, title: A, outputs: ['r[{{v}}].md']}]")
    assert workflow.render(wf, {"v": "1.2"})[0].outputs == ["r[1.2].md"]
    found = workflow.Draft.model_validate({"steps": [step("a", outputs=["{{build}}.log"])]}).inputs
    assert [i.name for i in found] == ["build"]
    with pytest.raises(Invalid):
        workflow.parse("name: x\nsteps: [{key: a, title: A, outputs: ['']}]")


# --- reviewers ---


def test_only_the_named_reviewer_decides(case, user, admin):
    w, c, ids = case([step("a", reviewer="rita"), step("b", gate={"before": True}, reviewer="rita")])
    p = {"scopes": ["work", "approve"], "projects": [c["project"]]}
    other, rita = user(**p), user("rita", **p)
    tid, lease = take(w)
    assert done(w, tid, lease)["state"] == "review"  # naming a reviewer is enough to get a review
    yes = {"approve": True}
    assert "for rita to decide" in other("POST", f"/tickets/{tid}/decision", yes, 403)["detail"]
    other("POST", f"/tickets/{tid}/skip", {"text": "x"}, 403)
    assert rita("POST", f"/tickets/{tid}/decision", yes)["state"] == "done"
    other("POST", f"/tickets/{ids['b']}/decision", yes, 403)
    assert admin("POST", f"/tickets/{ids['b']}/decision", yes)["state"] == "ready"  # stands in


def test_nobody_reviews_their_own_work(case, user):
    _, c, _ = case([step("x", assignee="nobody-here")])
    p = {"scopes": ["work", "approve"], "projects": [c["project"]]}
    ann, ben = user(**p), user(**p)
    steps = [step("a", reviewer="@other"), step("b", gate={"before": True}, reviewer="@other")]
    c = ann("POST", "/cases", {"project": c["project"], "title": "t", "steps": steps}, 201)
    a, b = (t["id"] for t in c["tickets"])
    _, lease = take(ann, a)
    done(ann, a, lease)
    assert "your own work" in ann("POST", f"/tickets/{a}/decision", {"approve": True}, 403)["detail"]
    ann("POST", f"/tickets/{b}/decision", {"approve": True}, 403)  # she started the case
    ben("POST", f"/tickets/{a}/decision", {"approve": True})
    ben("POST", f"/tickets/{b}/decision", {"approve": True})


def test_the_page_offers_a_decision_only_to_those_who_may_take_it(case, user, open_as):  # noqa: F811
    _, c, _ = case([step("x", assignee="nobody-here")])
    p = {"scopes": ["work", "approve"], "projects": [c["project"]]}
    ann, ben = user(**p), user(**p)
    c = ann(
        "POST",
        "/cases",
        {"project": c["project"], "title": "t", "steps": [step("a", reviewer="@other")]},
        201,
    )
    tid = c["tickets"][0]["id"]
    _, lease = take(ann, tid)
    done(ann, tid, lease)
    later(tid, 72)
    page = open_as(ann)
    expect(page.locator("main")).to_contain_text("Waiting for someone else to review it")
    page.get_by_role("link", name="Look at reviews").click()
    expect(page.locator("main")).to_contain_text("No step waits for you")
    page.goto(page.url.split("#")[0] + "#/cases/" + c["id"])
    expect(page.locator("#" + tid)).to_contain_text("Only someone other than its author can decide this")
    page = open_as(ben)
    page.get_by_role("link", name="Start reviewing").click()
    card = page.locator(f"[data-ticket={tid}]")
    expect(card).to_contain_text("waiting for 3 days")
    card.get_by_role("button", name="Accept").click()
    expect(page.get_by_role("status")).to_contain_text("accepted")


# --- reminders ---


@pytest.fixture
def quiet(api):
    """No messages and no waiting tickets from other tests."""
    with db.tx() as c:
        c.execute("UPDATE tickets SET updated_at=now()")
        c.execute("DELETE FROM outbox")


def messages(tid):
    with db.tx() as c:
        rows = c.execute("SELECT payload FROM outbox ORDER BY id").fetchall()
    return [
        r["payload"] for r in rows if r["payload"]["ticket"] == tid and r["payload"]["kind"] == "reminder"
    ]


def later(tid, hours):
    """Move a ticket into the past, together with what it remembers about its last reminder."""
    with db.tx() as c:
        c.execute(
            """UPDATE tickets SET updated_at=updated_at-make_interval(hours => %(h)s),
                 not_before=not_before-make_interval(hours => %(h)s),
                 reminded_since=reminded_since-make_interval(hours => %(h)s) WHERE id=%(id)s""",
            {"h": hours, "id": tid},
        )


def test_a_forgotten_step_is_reported_less_and_less_often(case, user, quiet):
    _, c, ids = case([step("a", assignee="zoe")])
    tid = ids["a"]
    later(tid, 23)
    assert service.remind() == 0
    later(tid, 2)
    assert (service.remind(), service.remind()) == (1, 0)
    [m] = messages(tid)
    assert m["to"] == "zoe" and m["text"] == "has waited 25 hours for zoe to take it"
    later(tid, 22)  # 47 hours
    assert service.remind() == 0
    later(tid, 2)
    assert service.remind() == 1 and "2 days" in messages(tid)[-1]["text"]
    later(tid, 40)  # 89 hours, and the next one is due at 96
    assert service.remind() == 0

    zoe = user("zoe", projects=[c["project"]])
    _, lease = take(zoe, tid)
    later(tid, 500)
    assert service.remind() == 0  # someone is on it. The lease looks after that
    zoe("POST", f"/tickets/{tid}/ask", {"lease": lease, "text": "?"})
    assert service.remind() == 0  # a new wait starts at zero
    later(tid, 25)
    assert service.remind() == 1 and "an answer to its question" in messages(tid)[-1]["text"]


def test_a_reminder_goes_to_the_reviewer_and_not_too_early(case, quiet, monkeypatch):
    w, _, ids = case([step("a", reviewer="rita", assignee=None), step("b")])
    tid, lease = take(w)
    done(w, tid, lease)
    _, lease = take(w)
    w("POST", f"/tickets/{ids['b']}/release", {"lease": lease, "text": "job runs", "after": 86400})
    later(tid, 30)
    with db.tx() as c:
        c.execute("UPDATE tickets SET updated_at=updated_at-interval '30 hours' WHERE id=%s", (ids["b"],))
    monkeypatch.setattr(config, "REMIND_HOURS", 0)
    assert service.remind() == 0
    monkeypatch.setattr(config, "REMIND_HOURS", 24)
    assert service.remind() == 1  # b was put off on purpose
    assert messages(tid)[0]["to"] == "rita" and "rita to review" in messages(tid)[0]["text"]


# --- the client: questions with options, skill versions ---


def test_a_question_with_options(case, user, batonlane, open_as):  # noqa: F811
    w, c, ids = case([step("a")])
    me = batonlane(w)
    me("next")
    me("ask", "Which bench?", "--option", "Bench 1", "--option", "Bench 2")
    page = open_as(user(scopes=["approve"], projects=[c["project"]]), "review")
    page.locator(f"[data-ticket={ids['a']}]").get_by_role("button", name="Bench 2").click()
    expect(page.get_by_role("status")).to_contain_text("answered")
    assert "A: Bench 2" in me("next")


def test_a_skill_that_differs_from_the_teams(folder, case, batonlane):  # noqa: F811
    w, c, _ = case([step("a", skill="test-planner"), step("b", "a", skill="test-planner")])
    me = batonlane(w)
    assert "do not have test-planner yet" in me("skills", "--update", "test-planner", code=1)
    me("skills", "--install", "test-planner")
    assert "[x] test-planner" in me("skills")
    assert "differs from the team's" not in me("next")
    me("done", "--summary", "ok")

    root = me.home
    mine = root / ".agents/skills/test-planner/SKILL.md"
    mine.write_text(skill_md("test-planner", "My own changes"))
    assert "[!] test-planner" in me("skills")
    assert "batonlane skills --update test-planner" in me("next")
    me("done", "--summary", "ok")
    a, b = (t["skill_version"] for t in w("GET", f"/cases/{c['id']}")["tickets"])
    assert re.fullmatch(r"[0-9a-f]{12}", a) and a != b  # the history says which text each step followed

    assert "Kept your old copy" in me("skills", "--update", "test-planner")
    assert "[x] test-planner" in me("skills")
    [old] = (root / ".batonlane/replaced").iterdir()
    assert "My own changes" in (old / "SKILL.md").read_text()
    assert (root / ".claude/skills/test-planner/SKILL.md").read_text() == mine.read_text()


# --- suggestions ---


def test_a_suggestion_reaches_whoever_changes_the_workflow(company, page_as, user, admin, batonlane):  # noqa: F811
    page = page_as("alice", "workflows")
    name = "wf-" + uuid.uuid4().hex[:6]
    source = f"name: {name}\ndescription: d\nsteps: [{{key: a, title: Measure}}]"
    page.evaluate(
        """async ([source, name]) => {
          const go = (path, body) => fetch("/v1" + path, {method: "POST", headers: {"X-Batonlane-Platform": "test"}, body});
          await go("/workflows", source); }""",
        [source, name],
    )
    admin("POST", f"/workflows/{name}/1/activate")
    page.reload()
    w = user()
    me = batonlane(w)
    me("start", name)
    me("suggest", "Say which <b>bench</b> to use")
    tid = re.search(r"T-\d+", me("show"))[0]
    me("done", "--summary", "ok")
    for _ in range(4):
        me("suggest", "-t", tid, "again")
    assert "Leave it at that" in me("suggest", "-t", tid, "again", code=1)
    [first, *rest] = w("GET", f"/suggestions?workflow={name}")
    assert (first["step"], first["version"], len(rest)) == ("a", 1, 4)
    w("POST", f"/suggestions/{first['id']}/close", None, 403)
    assert user(projects=["elsewhere"])("GET", f"/suggestions?workflow={name}") == []

    page.goto(page.url.split("#")[0] + "#/workflows/" + name)
    idea = page.locator(f"[data-idea='{first['id']}']")
    expect(idea).to_contain_text("Say which <b>bench</b> to use")
    page.get_by_role("button", name="Change").click()
    expect(page.locator(".bubble").first).to_contain_text("Measure: Say which <b>bench</b> to use")
    page.go_back()
    idea.get_by_role("button", name="Handled").click()
    expect(idea).to_have_count(0)
    assert len(w("GET", f"/suggestions?workflow={name}")) == 4


def test_only_workflows_can_be_improved(case):
    w, _, ids = case([step("a")])
    w("POST", f"/tickets/{ids['a']}/suggest", {"text": "x"}, 422)


# --- building it on the page ---


def test_promises_and_reviewers_on_the_page(folder, page_as, model):  # noqa: F811
    page = page_as("alice", "workflows")
    page.get_by_role("button", name="New workflow").click()
    expect(page.locator(".bubble")).to_have_count(1)
    change = {"op": "step", "key": "a", "title": "Plan", "outputs": ["plan.md"], "review_after": True}
    model.answers = [
        {
            "message": "ok?",
            "options": [{"label": "Yes", "suggested": True}],
            "changes": [{**change, "reviewer": "@other"}],
        }
    ]
    page.locator("#answer").fill("I plan")
    page.locator("#answer").press("Enter")
    page.get_by_role("button", name="List", exact=True).click()
    card = page.locator(".card")
    expect(card).to_contain_text("plan.md")
    expect(card).to_contain_text("someone other than its author")
    card.locator("button.head").click()
    page.locator("#s-outputs").fill("plan.md\n\n log-*.txt ")
    page.locator("#s-after-0").select_option("name")
    page.locator("#s-after-0-account").fill("Bob")
    page.locator("#s-after-0-account").press("Tab")
    expect(page.locator("#s-after-0")).to_have_value("name")
    page.get_by_role("button", name="Close").click()
    expect(card).to_contain_text("plan.md, log-*.txt")
    expect(card).to_contain_text("bob")
    card.locator("button.head").click()
    page.locator("#s-after").uncheck()  # without a review there is no reviewer, and it stays that way
    expect(page.locator("#s-after-0")).to_have_count(0)
    page.reload()
    expect(card).to_contain_text("log-*.txt")
    expect(card).not_to_contain_text("Review after")
    sent = json.dumps(model.asked[0][2], ensure_ascii=False)
    assert "@other" in sent and "{other}" not in sent
