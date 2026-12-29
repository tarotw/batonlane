"""Workflows that others may use: a trial that only its author sees, and a review by someone else."""

import pytest
from playwright.sync_api import expect

from .test_builder import folder  # noqa: F401
from .test_builder_page import page_as  # noqa: F401
from .test_runs import lab, lab_server  # noqa: F401

SOURCE = """name: {name}
title: {title}
inputs: [build]
steps:
  - {{key: a, title: 'Test {{{{build}}}}', by: agent, assignee: rita, deliver: x}}
  - {{key: b, title: Report, by: agent, needs: [a], reviewer: rita}}
"""


@pytest.fixture
def save(api):
    def go(who, name, title="測試"):
        r = api.post(
            "/v1/workflows", content=SOURCE.format(name=name, title=title).encode(), headers=who.headers
        )
        assert r.status_code == 201, r.text
        return r.json()["version"]

    return go


@pytest.fixture
def people(user):
    return [user(scopes=["work", "approve"]) for _ in range(3)]


def state(who, name):
    return {w["version"]: w["state"] for w in who("GET", "/workflows") if w["name"] == name}


def mine(who, name):
    return [r for r in who("GET", "/reviews") if r["name"] == name]


def test_a_new_workflow_is_opened_by_someone_else(people, save):
    ann, ben, cat = people
    name = "wf-" + ann.name
    save(ann, name)
    decision = f"/workflows/{name}/1/decision"
    ben("POST", decision, {"approve": True}, 409)  # nobody asked
    ben("POST", f"/workflows/{name}/1/review", {}, 403)
    ann("POST", f"/workflows/{name}/1/review", {"reviewer": ann.name}, 422)
    ann("POST", f"/workflows/{name}/1/review", {"reviewer": ben.name, "note": "for releases"}, 201)
    ann("POST", decision, {"approve": True}, 403)
    cat("POST", decision, {"approve": True}, 403)  # ben was asked
    cat("POST", f"/workflows/{name}/1/activate", status=403)
    assert [r["may"] for who in people for r in mine(who, name)] == [False, True, False]
    ben("POST", decision, {"approve": False}, 422)  # say why
    ben("POST", decision, {"approve": False, "comment": "no report"})
    [r] = mine(ann, name)
    assert (r["approved"], r["comment"], r["decided_by"]) == (False, "no report", ben.name)
    assert state(ann, name) == {1: "draft"}

    save(ann, name)
    ann("POST", f"/workflows/{name}/2/review", {}, 201)
    ann("DELETE", f"/workflows/{name}/2/review")
    cat("POST", f"/workflows/{name}/2/decision", {"approve": True}, 409)
    ann("POST", f"/workflows/{name}/2/review", {}, 201)
    cat("POST", f"/workflows/{name}/2/decision", {"approve": True})
    assert state(ben, name) == {2: "active"}
    cat("POST", f"/workflows/{name}/2/decision", {"approve": True}, 409)


def test_changes_need_the_owner(people, save, admin):
    ann, ben, cat = people
    name = "wf-" + ann.name
    save(ann, name)
    admin("POST", f"/workflows/{name}/1/activate")
    save(ben, name, "改過")
    ben("POST", f"/workflows/{name}/2/activate", status=403)
    cat("POST", f"/workflows/{name}/2/activate", status=403)
    ben(
        "POST", f"/workflows/{name}/2/review", {"reviewer": cat.name}, 201
    )  # it goes to the owner all the same
    [r] = mine(ann, name)
    assert r["may"] and r["reviewer"] == ann.name and r["owner"] == ann.name
    assert (r["before"]["title"], r["about"]["title"]) == ("測試", "改過")
    cat("POST", f"/workflows/{name}/2/decision", {"approve": True}, 403)
    assert state(cat, name) == {1: "active", 2: "draft"}  # nothing changed until now

    # Ann's own change also needs someone else. After it, ben's was made for a version that is gone.
    save(ann, name)
    ann("POST", f"/workflows/{name}/3/activate", status=403)
    ann("POST", f"/workflows/{name}/3/review", {}, 201)
    cat("POST", f"/workflows/{name}/3/decision", {"approve": True})
    ann("POST", f"/workflows/{name}/2/decision", {"approve": True}, 409)
    ann("POST", f"/workflows/{name}/2/decision", {"approve": False, "comment": "start from 3"})
    ben("POST", f"/workflows/{name}/1/activate", status=403)
    ann("POST", f"/workflows/{name}/1/activate")  # she may go back to what was open before
    assert state(ann, name) == {1: "active", 3: "retired"}


def test_an_agent_cannot_decide_for_its_owner(people, save, user, admin):
    ann, ben, _ = people
    name = "wf-" + ann.name
    save(ann, name)
    admin("POST", f"/workflows/{name}/1/activate")
    save(ben, name)
    ben("POST", f"/workflows/{name}/2/review", {}, 201)
    agent = user(name=ann.name, scopes=["work"])
    assert not mine(agent, name)[0]["may"]
    agent("POST", f"/workflows/{name}/2/decision", {"approve": True}, 403)


def test_a_trial_belongs_to_one_person(people, save, admin, api):
    ann, ben, _ = people
    name = "wf-" + ann.name
    save(ann, name)
    assert state(ben, name) == {}  # nobody sees a draft before a review is asked for
    ben("POST", "/cases", {"title": "t", "workflow": name, "inputs": {"build": "B7"}, "trial": 1}, 404)
    body = {"title": "t", "workflow": name, "inputs": {"build": "B7"}}
    ann("POST", "/cases", body, 404)  # not open yet
    c = ann("POST", "/cases", {**body, "trial": 1}, 201)
    a, b = c["tickets"]
    assert c["trial_of"] == ann.name and {a["assignee"], b["assignee"]} == {ann.name}
    assert not b["gate_after"] and b["reviewer"] is None

    ids = [x["id"] for x in ben("GET", "/tickets?state=ready")]
    assert a["id"] not in ids and c["id"] not in [x["id"] for x in ben("GET", "/cases")]
    ben("GET", f"/cases/{c['id']}", status=404)
    ben("GET", f"/cases/{c['id']}/events", status=404)
    ben("GET", f"/tickets/{a['id']}", status=404)
    ben("POST", f"/tickets/{a['id']}/claim", {}, 404)
    ben("POST", f"/cases/{c['id']}/cancel", {"text": "x"}, 404)
    ben("POST", "/claim", {"case": c["id"]}, 204)

    got = ann("POST", "/claim", {"case": c["id"]})
    r = api.put(
        f"/v1/tickets/{a['id']}/files/a.txt",
        params={"lease": got["lease"]},
        content=b"x",
        headers=ann.headers,
    )
    ben("GET", f"/artifacts/{r.json()['id']}", status=404)
    ann("POST", f"/tickets/{a['id']}/suggest", {"text": "secret"}, 201)
    assert ben("GET", f"/suggestions?workflow={name}") == []
    for t in (a, b):
        got = got if t is a else ann("POST", "/claim", {"case": c["id"]})
        ann("POST", f"/tickets/{t['id']}/done", {"lease": got["lease"], "handoff": {"summary": "ok"}})
    assert ann("GET", f"/cases/{c['id']}")["state"] == "done"  # without any review

    c = ann("POST", "/cases", {**body, "trial": 1}, 201)
    ann("POST", f"/cases/{c['id']}/cancel", {"text": "enough"})
    ann("POST", "/cases", {"title": "t", "steps": [{"key": "a", "title": "a"}], "trial": 1}, 422)


HAND_OVER = [("hand_over", {"summary": "All good", "decisions": ["Ship it"], "next": [], "risks": []})]


def test_from_a_trial_to_everyone_on_the_page(lab, page_as, tool_model, api):  # noqa: F811
    """She tries her workflow, he opens it, he wants to change it, and she sends that back."""
    ann = page_as("alice", lang="zh-TW")
    source = SOURCE.replace("rita", "bob").format(name="page-review", title="版本檢查")
    base = ann.url.split("#")[0]
    r = ann.request.post(
        base + "v1/workflows", data=source.encode(), headers={"X-Batonlane-Platform": "dashboard"}
    )
    assert r.ok, r.text()
    ann.goto(base + "#/workflows")
    row = ann.locator("[data-workflow=page-review]")
    expect(row).to_contain_text("只有你看得到")
    row.get_by_role("link", name="打開").click()
    tool_model.answers = [
        [("attach_text", {"name": "report.md", "text": "# 結論\n沒有問題"})], HAND_OVER, HAND_OVER,
    ]  # fmt: skip
    ann.get_by_label("build", exact=True).fill("B7")
    ann.get_by_role("button", name="開始試跑").click()
    expect(ann.locator("#run-where")).to_contain_text("第 1 步，共 2 步，之後還是由你繼續")
    expect(ann.locator("#run-rail .node.now")).to_contain_text("Test B7")
    expect(ann.locator("#ho-summary")).to_have_value("All good")
    ann.goto(base + "#/")
    expect(ann.locator("main")).to_contain_text("等你確認交接內容")
    expect(ann.locator("nav a[aria-current] .count")).to_have_text("1")
    ann.get_by_role("link", name="繼續").first.click()
    expect(ann.locator("#ho-decisions")).to_be_hidden()
    ann.get_by_role("button", name="完成，做下一步").click()
    expect(ann.locator("h1")).to_have_text("Report")
    ann.get_by_role("button", name="完成這一步").click()
    ann.get_by_role("link", name="開放給大家").click()
    ann.locator("#ask-who").fill("alice")
    ann.get_by_role("button", name="送出審核").click()
    expect(ann.get_by_role("alert")).to_contain_text("不能是自己")
    ann.locator("#ask-who").fill("bob")
    ann.locator("#ask-note").fill("試過了")
    ann.get_by_role("button", name="送出審核").click()
    expect(ann.locator("#own")).to_contain_text("等 bob 審核")

    ben = page_as("bob", lang="zh-TW")
    ben.get_by_role("link", name="開始審核").click()
    ben.get_by_role("link", name="工作流的改動").click()  # other tests may have left steps to review
    card = ben.locator("[data-change=page-review]")
    expect(card).to_contain_text("alice 想開放一條新的工作流給大家用：版本檢查")
    expect(card).to_contain_text("試過了")
    card.get_by_role("button", name="退回給 alice").click()
    expect(card.get_by_role("alert")).to_contain_text("請先寫下意見")
    card.get_by_role("button", name="通過並開放").click()
    expect(ben.get_by_role("status")).to_contain_text("版本檢查已開放給大家使用")

    # His change waits for her, and she sees what is different.
    changed = source.replace("title: Report", "title: Summary").replace(", reviewer: bob", "")
    r = ben.request.post(
        base + "v1/workflows", data=changed.encode(), headers={"X-Batonlane-Platform": "dashboard"}
    )
    assert r.ok, r.text()
    ben.goto(base + "#/workflows/page-review")
    expect(ben.locator("#own")).to_contain_text("這條工作流是 alice 的")
    ben.get_by_role("button", name="送出審核").click()
    expect(ben.locator("#own")).to_contain_text("等 alice 審核")
    ann.goto(base + "#/review/changes")
    card = ann.locator("[data-change=page-review]")
    expect(card).to_contain_text("bob 想修改你的工作流")
    expect(card.locator(".changed")).to_have_count(1)
    expect(card.locator(".changed del").first).to_have_text("Report")
    expect(card.locator(".changed ins").nth(1)).to_have_text("不用審核")
    card.get_by_role("textbox").last.fill("報告還是要有人看")
    card.get_by_role("button", name="退回給 bob").click()
    expect(ann.get_by_role("status")).to_contain_text("已退回")
    ben.goto(base + "#/")
    expect(ben.locator("main")).to_contain_text("alice 退回了你的工作流：報告還是要有人看")


def test_a_report_is_read_where_it_is_judged(lab, page_as, tool_model, user):  # noqa: F811
    nasty = "# Findings\n<img src=x onerror=\"document.title='owned'\">\n\n| Suite | Failed |\n|---|---|\n| Login | <b>2</b> |\n"
    ann = user(name="alice")
    c = ann(
        "POST",
        "/cases",
        {"title": "Check B7", "steps": [{"key": "a", "title": "Write it up", "reviewer": "bob"}]},
        201,
    )
    got = ann("POST", "/claim", {"case": c["id"]})
    tid = c["tickets"][0]["id"]
    r = ann.api.put(
        f"/v1/tickets/{tid}/files/report.md",
        params={"lease": got["lease"]},
        content=nasty.encode(),
        headers=ann.headers,
    )
    assert r.status_code == 201
    ann("POST", f"/tickets/{tid}/done", {"lease": got["lease"], "handoff": {"summary": "see the file"}})
    page = page_as("bob", "review")
    card = page.locator(f"[data-ticket={tid}]")
    expect(card).to_contain_text("alice finished “Write it up”")
    expect(card.locator(".report")).to_contain_text("onerror")
    expect(card.locator(".report b")).to_have_text("Findings")
    expect(card.locator(".report td")).to_have_text(["Login", "<b>2</b>"])
    assert page.locator("main img").count() == 0 and "owned" not in page.title()
    card.get_by_role("button", name="Accept").click()
    expect(page.get_by_role("status")).to_contain_text("Write it up accepted")
