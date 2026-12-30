"""How work really goes: several people decide one after the other, a result decides what comes next, work goes back
to an earlier step, and one of a few people takes a step. First what the server enforces, then the same on the page."""

import pytest
from batonlane_server import workflow
from batonlane_server.errors import Invalid
from playwright.sync_api import expect

from .test_builder import folder  # noqa: F401
from .test_builder_page import answer, page_as  # noqa: F401


def step(key, *needs, **kw):
    return {"key": key, "title": key, "needs": list(needs), **kw}


def finish(w, tid, status=200, **kw):
    got = w("POST", f"/tickets/{tid}/claim", {})
    return w(
        "POST", f"/tickets/{tid}/done", {"lease": got["lease"], "handoff": {"summary": "ok"}, **kw}, status
    )


def now(w, c):
    """Every step that was not replaced, by key."""
    tickets = w("GET", f"/cases/{c['id']}")["tickets"]
    return {t["key"]: t for t in tickets if t["state"] != "superseded"}


def states(w, c):
    return {k: "unused" if t["unused"] else t["state"] for k, t in now(w, c).items()}


BRANCHES = [
    step("run", results=["all passed", "some failed", "stop"]),
    step("triage", "run", only_if={"step": "run", "results": ["some failed"]}),
    step("issue", "triage"),
    step("report", "issue", "run", only_if={"step": "run", "results": ["all passed", "some failed"]}),
    step("alarm", "run", only_if={"step": "run", "results": ["stop"]}),
]


@pytest.fixture
def team(user):
    """People who may both work and approve, by name."""
    made = {}

    def get(name):
        return made.setdefault(name, user(name=f"{name}-{id(made)}", scopes=["work", "approve"]))

    return get


# --- what a workflow file may say ---


@pytest.mark.parametrize(
    "steps, problem",
    [
        ([step("a", rework=[{"to": "b", "when": "x"}]), step("b", "a")], "does not come before"),
        ([step("a", results=["one"])], "at least two"),
        ([step("a", results=["x", "x"])], "different"),
        ([step("a", results=["x", "y"]), step("b", only_if={"step": "a", "results": ["x"]})], "must need it"),
        ([step("a", results=["x", "y"]), step("b", "a", only_if={"step": "a", "results": ["z"]})], "no result"),
    ],
)  # fmt: skip
def test_what_cannot_work_is_refused(steps, problem):
    import yaml

    with pytest.raises(Invalid, match=problem):
        workflow.parse(yaml.safe_dump({"name": "x", "steps": steps}))


def test_the_short_way_to_name_a_reviewer_still_works():
    text = "name: x\nsteps:\n- {key: a, title: A, reviewer: rita}\n- {key: b, title: B, gate: {before: true}, reviewer: rita}"
    a, b = workflow.parse(text).steps
    assert (a.reviewers, a.approvers, a.gate.after) == (["rita"], [], True)
    assert (b.reviewers, b.approvers, b.gate.after) == ([], ["rita"], False)


# --- people who decide ---


def test_one_person_approves_the_start_and_two_others_the_result_in_order(case, team):
    leo, nina, mia, w = (team(n) for n in ("leo", "nina", "mia", "sam"))
    _, c, ids = case([step("a", approvers=[leo.name], reviewers=[nina.name, mia.name]), step("b", "a")])
    a, path = ids["a"], f"/tickets/{ids['a']}/decision"
    w("POST", f"/tickets/{a}/claim", {}, 409)  # nobody starts before leo
    nina("POST", path, {"approve": True}, 403)
    leo("POST", path, {"approve": True})
    assert finish(w, a)["state"] == "review"
    mia("POST", path, {"approve": True}, 403)  # not before nina
    assert nina("POST", path, {"approve": True})["state"] == "review"
    nina("POST", path, {"approve": True}, 403)  # and not twice
    assert now(w, c)["a"]["reviewer"] == mia.name and states(w, c)["b"] == "blocked"
    # Mia says no: it is done again, and nina looks at the new result first.
    mia("POST", path, {"approve": False, "comment": "no"})
    assert finish(w, a)["state"] == "review" and now(w, c)["a"]["reviewer"] == nina.name
    nina("POST", path, {"approve": True})
    assert mia("POST", path, {"approve": True})["state"] == "done" and states(w, c)["b"] == "ready"


def test_two_people_who_did_not_do_it(case, team):
    ann, ben, w = (team(n) for n in ("ann", "ben", "sam"))
    _, _, ids = case([step("a", reviewers=["@other", "@other"])])
    path = f"/tickets/{ids['a']}/decision"
    finish(w, ids["a"])
    w("POST", path, {"approve": True}, 403)
    ann("POST", path, {"approve": True})
    assert "second person" in ann("POST", path, {"approve": True}, 403)["detail"]
    assert ben("POST", path, {"approve": True})["state"] == "done"


def test_either_of_two_people(case, team):
    ann, ben, eve, w = (team(n) for n in ("ann", "ben", "eve", "sam"))
    _, c, ids = case([step("a", assignee=f"{ann.name}, {ben.name}", reviewers=[f"{eve.name}, {w.name}"])])
    assert "is for one of" in w("POST", f"/tickets/{ids['a']}/claim", {}, 409)["detail"]
    assert w("POST", "/claim", {"case": c["id"]}, 204) is None
    assert [t["id"] for t in ben("GET", "/tickets?mine=true")] == [ids["a"]]
    finish(ben, ids["a"])
    ann("POST", f"/tickets/{ids['a']}/decision", {"approve": True}, 403)
    assert eve("POST", f"/tickets/{ids['a']}/decision", {"approve": True})["state"] == "done"


def test_a_reviewer_sends_it_back_to_an_earlier_step(case, team):
    nina, w = team("nina"), team("sam")
    routes = [{"to": "plan", "when": "the plan missed something"}]
    steps = [step("plan"), step("run", "plan"), step("report", "run", reviewers=[nina.name], rework=routes)]
    _, c, ids = case(steps)
    finish(w, ids["plan"]), finish(w, ids["run"]), finish(w, ids["report"])
    back = nina("GET", f"/tickets/{ids['report']}")["back"]
    assert [(b["key"], b["when"]) for b in back] == [("plan", "the plan missed something"), ("run", None)]
    path = f"/tickets/{ids['report']}/decision"
    nina("POST", path, {"approve": True, "back_to": ids["plan"]}, 422)
    nina("POST", path, {"approve": False, "comment": "no soak test", "back_to": ids["plan"]})
    assert states(w, c) == {"plan": "ready", "run": "blocked", "report": "blocked"}
    again = now(w, c)
    assert "no soak test" in again["plan"]["feedback"] and again["report"]["reviewer"] == nina.name
    for key in ("plan", "run", "report"):  # and the next time she is asked again
        finish(w, now(w, c)[key]["id"])
    assert states(w, c)["report"] == "review"


# --- results that decide what comes next ---


@pytest.mark.parametrize(
    "result, left",
    [
        ("all passed", {"triage": "unused", "issue": "unused", "report": "ready", "alarm": "unused"}),
        ("some failed", {"triage": "ready", "issue": "blocked", "report": "blocked", "alarm": "unused"}),
        ("stop", {"triage": "unused", "issue": "unused", "report": "unused", "alarm": "ready"}),
    ],
)
def test_the_result_decides_which_steps_are_done(case, result, left):
    w, c, ids = case(BRANCHES)
    assert "say how it turned out" in finish(w, ids["run"], 422)["detail"]
    got = w("GET", f"/tickets/{ids['run']}")
    assert got["results"] == ["all passed", "some failed", "stop"]
    w("POST", f"/tickets/{ids['run']}/claim", {"takeover": True})
    w("POST", f"/tickets/{ids['run']}/skip", {"text": "x"}, 403)
    finish_held(w, ids["run"], result)
    assert states(w, c) == {"run": "done", **left}
    for key in ("triage", "issue", "report", "alarm"):
        if states(w, c)[key] == "ready":
            finish(w, ids[key])
    assert w("GET", f"/cases/{c['id']}")["state"] == "done"


def finish_held(w, tid, result):
    lease = w("POST", f"/tickets/{tid}/claim", {"takeover": True})["lease"]
    w("POST", f"/tickets/{tid}/done", {"lease": lease, "handoff": {"summary": "ok"}, "result": result})


def test_going_back_before_a_branch_opens_the_other_way_again(case):
    w, c, ids = case(BRANCHES)
    finish(w, ids["run"], result="some failed")
    lease = w("POST", f"/tickets/{ids['triage']}/claim", {})["lease"]
    w("POST", f"/tickets/{ids['triage']}/rework", {"lease": lease, "target": ids["run"], "text": "bad bench"})
    assert set(states(w, c).values()) == {"ready", "blocked"}  # nothing is left out any more
    finish(w, now(w, c)["run"]["id"], result="stop")
    assert states(w, c) == {"run": "done", "triage": "unused", "issue": "unused", "report": "unused", "alarm": "ready"}  # fmt: skip


def test_a_result_that_is_reviewed_decides_only_after_the_review(case, team):
    nina = team("nina")
    w, c, ids = case([step("a", results=["go", "no go"], reviewers=[nina.name]), step("b", "a", only_if={"step": "a", "results": ["go"]})])  # fmt: skip
    finish(w, ids["a"], result="no go")
    assert states(w, c) == {"a": "review", "b": "blocked"}
    nina("POST", f"/tickets/{ids['a']}/decision", {"approve": False, "comment": "look again"})
    finish(w, ids["a"], result="go")
    nina("POST", f"/tickets/{ids['a']}/decision", {"approve": True})
    assert states(w, c) == {"a": "done", "b": "ready"}


# --- on the page ---


def test_setting_all_of_it_by_hand(folder, page_as):  # noqa: F811
    page = page_as("alice", "workflows", lang="zh-TW")
    page.get_by_role("button", name="建立工作流").click()
    expect(page.locator(".bubble")).to_have_count(1)
    answer(page, "新 build 要測試")
    answer(page, "Plan\nRun\nTriage\nReport")
    node, edit = page.locator(".node"), page.locator("#draft-step")
    expect(node).to_have_count(4)

    node.nth(1).click()  # two people look at the result, one after the other
    page.locator("#s-after").check()
    expect(page.locator("#s-after-0")).to_have_value("@other")
    page.locator("#s-after-more").click()
    expect(page.locator("#s-after-1")).to_be_visible()
    for i, name in enumerate(("Nina", "mia,Leo")):
        page.locator(f"#s-after-{i}").select_option("name")
        page.locator(f"#s-after-{i}-account").fill(name)
        page.locator(f"#s-after-{i}-account").press("Tab")
        expect(node.nth(1)).to_contain_text("nina" if i == 0 else "nina › mia/leo 審核")
    page.locator("#s-before").check()  # somebody else decides about the start
    page.locator("#s-before-0").select_option("")
    expect(node.nth(1)).to_contain_text("任何有核准權限的人核准")

    page.locator("#s-results").fill("全過")
    page.locator("#s-results").press("Tab")
    expect(page.locator("#flash")).to_contain_text("至少要寫兩種結果")
    page.locator("#s-results").fill("全過\n有失敗")
    page.locator("#s-results").press("Tab")
    node.nth(2).click()
    edit.get_by_label("有失敗").check()
    expect(page.locator(".g-when")).to_have_text(["有失敗", "全過"])  # and the other one ends it
    page.locator("#s-back-more").click()
    page.locator("#s-back-0").select_option("plan")
    page.locator("#s-back-0-when").fill("計畫漏了項目")
    page.locator("#s-back-0-when").press("Tab")
    expect(page.locator(".g-tag")).to_have_text("退回：計畫漏了項目")

    node.nth(1).click()  # a new name for a result keeps what depends on it
    page.locator("#s-results").fill("全過\n有 fail")
    page.locator("#s-results").press("Tab")
    expect(page.locator(".g-when")).to_have_text(["有 fail", "全過"])

    page.get_by_role("button", name="播放流程").click()
    page.get_by_role("slider", name="播放位置").press("End")
    expect(page.locator(".g-player")).to_contain_text("由人把關 3 次")
    page.get_by_role("button", name="上一格").click()
    expect(page.locator(".g-player")).to_contain_text("會退回「Plan」")
    page.get_by_role("button", name="結束播放").click()

    page.reload()
    expect(page.locator(".g-tag")).to_have_text("退回：計畫漏了項目")
    page.get_by_role("button", name="清單").click()
    card = page.locator(".card")
    expect(card.nth(1)).to_contain_text("nina，再由 mia 或 leo")
    expect(card.nth(2)).to_contain_text("「Triage」發現「計畫漏了項目」時，退回「Plan」")
    page.get_by_role("button", name="流程圖").click()
    node.nth(0).click()  # without the step, nothing may go back to it
    edit.get_by_role("button", name="移除步驟").click()
    expect(page.locator(".g-tag")).to_have_count(0)
    expect(node).to_have_count(3)


def test_a_person_does_it_all_on_the_page(user, page_as, admin):  # noqa: F811
    """By hand, with a result, one of two people, and sent back further than to its author."""
    boss = user(name="carol", scopes=["work", "approve"])
    steps = [
        step("plan", assignee="alice", by="person", outputs=["plan.md"]),
        step("run", "plan", assignee="alice, bob", by="person", results=["passed", "failed"], reviewers=["carol"], rework=[{"to": "plan", "when": "plan incomplete"}]),
        step("report", "run", assignee="bob", by="person", only_if={"step": "run", "results": ["passed"]}),
        step("alarm", "run", assignee="bob", by="person", only_if={"step": "run", "results": ["failed"]}),
    ]  # fmt: skip
    c = admin("POST", "/cases", {"title": "By hand", "steps": steps}, 201)
    alice, bob = page_as("alice", f"cases/{c['id']}"), page_as("bob", f"cases/{c['id']}")
    form = alice.locator(".hand")
    form.get_by_label("What was done and what came out").fill("The plan")
    form.get_by_role("button", name="Finish this step").click()
    expect(form.get_by_role("alert")).to_contain_text("plan.md")  # it was promised
    form.locator("input[type=file]").set_input_files(
        {"name": "my notes.md", "mimeType": "text/plain", "buffer": b"# Plan"}
    )
    form.get_by_role("button", name="Finish this step").click()
    expect(alice.get_by_role("status")).to_contain_text("is finished")

    bob.reload()  # one of two, so he may take it
    form = bob.locator(".hand")
    form.get_by_label("What was done and what came out").fill("3 of 9 failed")
    form.get_by_label("failed", exact=True).check()
    form.get_by_role("button", name="Finish this step").click()
    expect(bob.locator(".chip.result")).to_have_text("It turned out: failed")
    tid = next(t["id"] for t in boss("GET", f"/cases/{c['id']}")["tickets"] if t["key"] == "run")
    assert boss("GET", f"/tickets/{tid}")["state"] == "review"

    # Carol has a token, not an account, but the same page.
    carol = bob.context.browser.new_context(locale="en-US").new_page()
    carol.goto(bob.url.split("#")[0] + "#/review")
    carol.get_by_role("button", name="Use an access token instead").click()
    carol.get_by_label("Access token").fill(boss.headers["Authorization"][7:])
    carol.get_by_role("button", name="Sign in").click()
    card = carol.locator(f"[data-ticket={tid}]")
    expect(card).to_contain_text("It turned out: failed")
    options = card.get_by_label("Back to whom?").locator("option")
    expect(options).to_have_text(["run, done again by bob", "plan, done again by alice (plan incomplete)"])
    card.get_by_label("Back to whom?").select_option(index=1)
    card.locator("textarea").fill("no soak test in it")
    card.get_by_role("button", name="Send back").click()
    expect(carol.get_by_role("status")).to_contain_text("plan went back")
    carol.context.close()

    alice.reload()
    expect(alice.locator(".g-tag")).to_have_text("back 1 times")
    expect(alice.locator(".stage")).to_contain_text("no soak test in it")
