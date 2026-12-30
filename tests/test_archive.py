"""Putting workflows away: archived ones come back as they were, deleted ones are gone. Runs are never touched."""

import pytest
from batonlane_server import config, db, service
from playwright.sync_api import expect

from .test_builder import folder  # noqa: F401
from .test_builder_page import page_as  # noqa: F401
from .test_cli import batonlane  # noqa: F401
from .test_reviews import SOURCE, mine, people, save, state  # noqa: F401
from .test_runs import lab, lab_server  # noqa: F401


@pytest.fixture
def opened(people, save, admin):  # noqa: F811
    """A workflow of the first person that everyone can use."""
    name = "wf-" + people[0].name
    save(people[0], name)
    admin("POST", f"/workflows/{name}/1/activate")
    return name


def start(who, name, status=201, **kw):
    body = {"title": "t", "workflow": name, "inputs": {"build": "B7"}, **kw}
    return who("POST", "/cases", body, status)


def rows(who, name):
    return [w for w in who("GET", "/workflows") if w["name"] == name]


def test_an_archived_workflow_comes_back_as_it_was(people, save, opened, admin, monkeypatch):  # noqa: F811
    ann, ben, cat = people
    name = opened
    c = start(ben, name)
    save(ben, name, "改過")
    ben("POST", f"/workflows/{name}/2/review", {}, 201)
    ben("POST", f"/workflows/{name}/archive", status=403)  # not his
    monkeypatch.setattr(config, "WEBHOOK_URL", "http://unused.invalid")
    ann("POST", f"/workflows/{name}/archive")
    with db.tx() as x:
        told = x.execute("SELECT payload FROM outbox WHERE payload->>'workflow'=%s", (name,)).fetchall()
    assert [(t["payload"]["kind"], t["payload"]["to"]) for t in told][-1] == ("workflow-archived", ben.name)

    assert state(cat, name) == {1: "retired"}  # so an old copy of the skill does not offer it either
    [w] = rows(cat, name)
    assert (w["archived_by"], w["archived_version"], w["about"]["title"]) == (ann.name, 1, "測試")
    assert mine(ann, name) == [] and mine(ben, name) == []
    for who, method, path, body in (
        (ben, "POST", "/cases", {"title": "t", "workflow": name, "inputs": {"build": "B7"}}),
        (ben, "POST", "/cases", {"title": "t", "workflow": name, "inputs": {"build": "B7"}, "trial": 2}),
        (ann, "POST", f"/workflows/{name}/archive", None),
        (admin, "POST", f"/workflows/{name}/1/activate", None),
        (ann, "POST", f"/workflows/{name}/2/decision", {"approve": True}),
        (ben, "POST", f"/workflows/{name}/2/review", {}),
        (ann, "POST", "/designs", {"lang": "en", "base": name}),
    ):
        who(method, path, body, 409)
    r = ann.api.post(
        "/v1/workflows", content=SOURCE.format(name=name, title="x").encode(), headers=ann.headers
    )
    assert r.status_code == 409 and "archived" in r.text
    # What was going on is finished as usual.
    assert ben("GET", f"/cases/{c['id']}")["state"] == "open"
    ben("POST", f"/cases/{c['id']}/cancel", {"text": "x"})

    ben("POST", f"/workflows/{name}/restore", status=403)
    ann("POST", f"/workflows/{name}/restore")
    ann("POST", f"/workflows/{name}/restore", status=409)
    assert state(ben, name) == {1: "active", 2: "draft"} and rows(ben, name)[0]["archived_at"] is None
    start(ben, name)
    ben("POST", f"/workflows/{name}/2/review", {}, 201)  # his change can be reviewed after all
    ann("POST", f"/workflows/{name}/2/decision", {"approve": True})


def test_a_deleted_workflow_leaves_its_runs(people, save, opened, admin):  # noqa: F811
    ann, ben, cat = people
    name = opened
    c = start(ben, name)
    ben("POST", f"/tickets/{c['tickets'][0]['id']}/suggest", {"text": "shorter"}, 201)
    save(ben, name)
    ben("POST", f"/workflows/{name}/2/review", {}, 201)
    schedule = {"cron": "0 3 * * *", "workflow": name, "project": "p", "title": "Nightly"}
    ann("PUT", f"/schedules/{name}", schedule)

    ann("DELETE", f"/workflows/{name}", status=409)  # archived first
    ann("POST", f"/workflows/{name}/archive")
    ben("DELETE", f"/workflows/{name}", status=403)
    ann("DELETE", f"/workflows/{name}")
    ann("DELETE", f"/workflows/{name}", status=404)
    assert rows(admin, name) == [] and ann("GET", f"/suggestions?workflow={name}") == []
    [s] = [s for s in ann("GET", "/schedules") if s["name"] == name]
    assert not s["enabled"] and "deleted" in s["last_error"]
    start(ben, name, 404)
    kept = ben("GET", f"/cases/{c['id']}")
    assert (kept["workflow"], len(kept["tickets"])) == (f"{name}@1", 2)
    ben("POST", f"/tickets/{c['tickets'][0]['id']}/suggest", {"text": "still there"}, 201)

    # The name is free. No number is used twice, or the run from before would seem to come from the new workflow.
    assert save(cat, name) == 3
    assert rows(cat, name)[0]["owner"] == cat.name
    cat("DELETE", f"/workflows/{name}/drafts")
    assert save(ann, name) == 4


def test_versions_that_were_never_open(people, save, admin, user):  # noqa: F811
    ann, ben, _ = people
    name = "wf-" + ann.name
    save(ann, name)
    ann("POST", f"/workflows/{name}/1/review", {}, 201)
    save(ann, name)
    ann("POST", f"/workflows/{name}/archive", status=409)  # nothing to archive
    user(name=ann.name, scopes=["work"])("DELETE", f"/workflows/{name}/drafts", status=403)  # an agent
    ben("DELETE", f"/workflows/{name}/drafts", status=404)
    ben("POST", f"/workflows/{name}/restore", status=403)
    ann("DELETE", f"/workflows/{name}/drafts")
    assert rows(admin, name) == [] and mine(ben, name) == []
    ben("POST", f"/workflows/{name}/archive", status=404)

    # Her first version was never open, his second one is. Without the first one it is still hers.
    assert (save(ann, name), save(ben, name)) == (3, 4)
    admin("POST", f"/workflows/{name}/4/activate")
    ben("DELETE", f"/workflows/{name}/drafts", status=404)
    ann("DELETE", f"/workflows/{name}/drafts")
    assert state(ann, name) == {4: "active"} and rows(ben, name)[0]["owner"] == ann.name
    ben("POST", f"/workflows/{name}/archive", status=403)
    ann("POST", f"/workflows/{name}/archive")


def test_nobody_builds_on_a_version_they_cannot_see(people, save, opened):  # noqa: F811
    ann, ben, _ = people
    secret = "s-" + ann.name
    save(ann, secret, "secret plan")
    save(ann, opened, "secret change")
    ben("POST", "/designs", {"lang": "en", "base": secret}, 404)
    ben("POST", "/designs", {"lang": "en", "base": opened, "version": 2}, 404)
    assert ben("POST", "/designs", {"lang": "en", "base": opened}, 201)["draft"]["title"] == "測試"
    assert ann("POST", "/designs", {"lang": "en", "base": secret}, 201)["draft"]["title"] == "secret plan"


def test_a_schedule_stands_still_until_the_restore(people, opened):  # noqa: F811
    ann = people[0]
    schedule = {"cron": "0 3 * * *", "workflow": opened, "project": "p", "title": "Nightly " + opened,
                "inputs": {"build": "B7"}}  # fmt: skip
    ann("PUT", f"/schedules/{opened}", schedule)

    def fire():
        with db.tx() as c:
            c.execute("UPDATE schedules SET next_run_at=now() - interval '1 minute' WHERE name=%s", (opened,))
        service.run_schedules()
        [s] = [s for s in ann("GET", "/schedules") if s["name"] == opened]
        return s["last_error"], [c["title"] for c in ann("GET", "/cases")].count("Nightly " + opened)

    ann("POST", f"/workflows/{opened}/archive")
    error, n = fire()
    assert "is archived" in error and n == 0
    ann("POST", f"/workflows/{opened}/restore")
    assert fire() == (None, 1)


def test_the_client_says_that_it_is_archived(people, opened, batonlane):  # noqa: F811
    ann, ben, _ = people
    ann("POST", f"/workflows/{opened}/archive")
    me = batonlane(ben)
    assert f"{opened}@1 [archived]" in me("workflows")
    assert "is archived. Its owner can restore it" in me("start", opened, "build=B7", code=1)


def test_putting_away_on_the_page(lab, page_as, user, save):  # noqa: F811
    alice = user(name="alice", scopes=["work"])
    save(alice, "page-away", "夜間檢查")
    page = page_as("alice", "workflows", lang="zh-TW")
    asked = []
    page.on("dialog", lambda d: asked.append(d.message))
    row, done = page.locator("[data-workflow=page-away]"), page.get_by_role("status")
    row.get_by_role("button", name="刪除 夜間檢查").click()
    expect(done).to_contain_text("「夜間檢查」已刪除")
    expect(row).to_have_count(0)
    assert "共 1 版" in asked[-1]

    save(alice, "page-away", "夜間檢查")
    user(scopes=["admin"])("POST", "/workflows/page-away/2/activate")
    page.reload()
    row.get_by_role("button", name="封存 夜間檢查").click()
    expect(done).to_contain_text("已封存")
    expect(row).to_have_count(0)
    page.locator("#archived summary").click()
    away = page.locator("[data-archived=page-away]")
    expect(away).to_contain_text("由 alice 封存")
    away.get_by_role("button", name="還原 夜間檢查").click()
    expect(row).to_contain_text("大家都能用")

    row.get_by_role("link", name="執行").click()
    page.get_by_role("button", name="封存 夜間檢查").click()
    expect(done).to_contain_text("已封存")
    page.locator("#archived summary").click()
    away.get_by_role("link").click()
    expect(page.locator("#away")).to_contain_text("已由 alice 封存")
    expect(page.locator(".graph")).to_be_visible()
    for gone in ("開始執行", "修改", "改用這一版"):
        expect(page.get_by_role("button", name=gone, exact=True)).to_have_count(0)
    bob = page_as("bob", "workflows/page-away")
    expect(bob.locator("#away")).to_contain_text("Archived by alice")
    page.get_by_role("button", name="永久刪除 夜間檢查").click()
    expect(done).to_contain_text("已刪除")
    assert "執行紀錄會保留" in asked[-1]
    bob.reload()
    expect(bob.locator("main")).to_contain_text("It may have been deleted")


def test_a_long_description_does_not_stop_the_start(lab, page_as, user, save):  # noqa: F811
    save(user(name="alice"), "page-long", "x\ndescription: " + "long " * 1000)
    user(scopes=["admin"])("POST", "/workflows/page-long/1/activate")
    page = page_as("bob", "workflows/page-long")
    page.get_by_label("build", exact=True).fill("B7")
    page.get_by_role("button", name="Start here").click()
    expect(page.locator("h1")).to_contain_text("B7")
