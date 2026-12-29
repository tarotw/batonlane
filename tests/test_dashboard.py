"""The dashboard in a real browser: someone who never types a command can do every human step.

Needs `uv run playwright install chromium` once, or BATONLANE_TEST_CHROMIUM with the path of a Chromium you have.
"""

import pytest
from playwright.sync_api import expect

NASTY = "<img src=x onerror=\"document.title='owned'\"><script>document.title='owned'</script>"


@pytest.fixture
def open_as(site, browser):
    contexts = []

    def go(user, path="", lang="en-US"):
        context = browser.new_context(locale=lang, accept_downloads=True)
        contexts.append(context)
        page = context.new_page()
        page.problems = []
        page.on("pageerror", lambda e: page.problems.append(str(e)))
        page.on("dialog", lambda d: d.accept())
        page.goto(site + "/#/" + path)
        page.get_by_label("Access token" if lang.startswith("en") else "存取 token").fill(
            user.headers["Authorization"][7:]
        )
        page.get_by_role("button", name="Sign in" if lang.startswith("en") else "登入").click()
        return page

    yield go
    for c in contexts:
        for page in c.pages:
            assert page.problems == []
        c.close()


@pytest.fixture
def boss(user):
    return lambda c: user(scopes=["approve"], projects=[c["project"]])


def step(key, *needs, **kw):
    return {"key": key, "title": key, "needs": list(needs), **kw}


def claim(w):
    got = w("POST", "/claim", {})
    return got["ticket"]["id"], got["lease"]


def state(w, tid):
    return w("GET", f"/tickets/{tid}")["state"]


def test_approve_send_back_and_accept(case, boss, open_as):
    w, c, ids = case([step("a", gate={"before": True, "after": True}, instructions="Use bench 2")])
    page = open_as(boss(c), "review")
    card = page.locator(f"[data-ticket={ids['a']}]")
    expect(card).to_contain_text("Use bench 2")
    card.get_by_role("button", name="Approve").click()
    expect(page.get_by_role("status")).to_contain_text("approved")
    expect(page.get_by_text("No step waits for you.")).to_be_visible()

    tid, lease = claim(w)
    page.reload()  # the token survives a reload of the same tab
    w(
        "POST",
        f"/tickets/{tid}/done",
        {"lease": lease, "handoff": {"summary": "42 passed", "risks": ["no soak test"]}},
    )
    page.reload()
    expect(card).to_contain_text("42 passed")
    expect(card).to_contain_text("no soak test")
    card.get_by_role("button", name="Send back").click()
    expect(card.get_by_role("alert")).to_contain_text("Write a comment first")
    assert state(w, tid) == "review"
    card.get_by_role("textbox").fill("run the soak test")
    card.get_by_role("button", name="Send back").click()
    expect(page.get_by_role("status")).to_contain_text("sent back")

    got = w("POST", "/claim", {})
    assert got["ticket"]["feedback"] == "run the soak test"
    w("POST", f"/tickets/{tid}/done", {"lease": got["lease"], "handoff": {"summary": "done"}})
    page.reload()
    card.get_by_role("button", name="Accept").click()
    expect(page.get_by_role("status")).to_contain_text("accepted")
    assert w("GET", f"/cases/{c['id']}")["state"] == "done"


def test_answer_and_retry(case, boss, open_as):
    w, c, _ = case([step("a"), step("b")])
    a, lease = claim(w)
    w("POST", f"/tickets/{a}/ask", {"lease": lease, "text": "Which build?"})
    b, lease = claim(w)
    w("POST", f"/tickets/{b}/fail", {"lease": lease, "text": "bench is on fire", "retry": False})
    page = open_as(boss(c), "review", lang="zh-TW")
    first, second = (page.locator(f"[data-ticket={x}]") for x in (a, b))
    expect(first).to_contain_text("Which build?")
    expect(second).to_contain_text("bench is on fire")
    second.get_by_role("textbox").fill("換一台設備")
    first.get_by_role("textbox").fill("B7")
    first.get_by_role("button", name="送出回答").click()
    expect(page.get_by_role("status")).to_contain_text("已回答")
    expect(second.get_by_role("textbox")).to_have_value(
        "換一台設備"
    )  # acting on one card keeps the other's draft
    second.get_by_role("button", name="重試").click()
    expect(page.get_by_text("沒有等你處理的步驟")).to_be_visible()
    assert w("GET", f"/tickets/{a}")["questions"][0]["answer"] == "B7"
    assert [n["text"] for n in w("GET", f"/tickets/{b}")["notes"]] == ["bench is on fire", "換一台設備"]


def test_someone_else_was_faster(case, boss, open_as):
    w, c, ids = case([step("a", gate={"before": True})])
    lead = boss(c)
    page = open_as(lead, "review")
    card = page.locator(f"[data-ticket={ids['a']}]")
    expect(card).to_be_visible()
    lead("POST", f"/tickets/{ids['a']}/decision", {"approve": True})
    card.get_by_role("button", name="Approve").click()
    expect(card.get_by_role("alert")).to_contain_text("nothing to approve")
    assert state(w, ids["a"]) == "ready"


def test_hostile_text_and_links_stay_text(case, boss, open_as):
    w, c, _ = case([step("a", gate={"after": True}, instructions=NASTY)], goal=NASTY)
    tid, lease = claim(w)
    w("POST", f"/tickets/{tid}/links", {"lease": lease, "name": "bad", "uri": "javascript:alert(1)"}, 201)
    w(
        "POST",
        f"/tickets/{tid}/links",
        {"lease": lease, "name": "good", "uri": "https://example.com/log"},
        201,
    )
    r = w.api.put(
        f"/v1/tickets/{tid}/files/a.txt", params={"lease": lease}, content=b"hello", headers=w.headers
    )
    assert r.status_code == 201
    w("POST", f"/tickets/{tid}/done", {"lease": lease, "handoff": {"summary": NASTY, "next": [NASTY]}})
    page = open_as(boss(c), f"cases/{c['id']}")
    expect(page.locator(f"#{tid}")).to_contain_text("onerror")
    assert page.locator("img, main script").count() == 0
    assert "owned" not in page.title()
    assert page.get_by_role("link", name="bad").count() == 0
    expect(page.get_by_role("link", name="good")).to_have_attribute("href", "https://example.com/log")
    with page.expect_download() as d:
        page.get_by_role("button", name="a.txt").first.click()
    assert d.value.suggested_filename == "a.txt" and d.value.path().read_bytes() == b"hello"


def test_history_shows_who_and_which_tool(case, boss, open_as):
    w, c, ids = case([step("plan"), step("run", "plan")])
    w.headers["X-Batonlane-Platform"] = "codex"
    tid, lease = claim(w)
    w("POST", f"/tickets/{tid}/done", {"lease": lease, "handoff": {"summary": "planned"}})
    tid, lease = claim(w)
    w(
        "POST",
        f"/tickets/{tid}/rework",
        {"lease": lease, "target": ids["plan"], "text": "one item is missing"},
    )
    page = open_as(boss(c), f"cases/{c['id']}")
    expect(page.locator("ol.log")).to_contain_text(f"{w.name} (codex)")
    expect(page.locator("ol.log")).to_contain_text("one item is missing")
    expect(page.get_by_text("Earlier versions (2)")).to_be_visible()
    page.get_by_role("button", name="Cancel this run").click()
    expect(page.get_by_role("status")).to_contain_text("cancelled")
    assert w("GET", f"/cases/{c['id']}")["state"] == "cancelled"


def test_workflow_diff_activation_and_schedules(api, admin, user, open_as):
    author, lead = user(), user(scopes=["work", "approve"], projects=["dash"])
    for title in ("Run it", "Run it twice"):
        api.post(
            "/v1/workflows",
            content=f"name: dash\nsteps:\n  - {{key: a, title: {title}}}\n",
            headers=author.headers,
        )
    lead("POST", "/workflows/dash/1/activate")
    lead(
        "PUT",
        "/schedules/dash",
        {"cron": "0 2 * * *", "workflow": "dash", "project": "dash", "title": "Nightly"},
    )
    author("POST", "/workflows/dash/2/review", {}, 201)  # until then nobody else sees it
    admin("PUT", "/resources/scope?capacity=3")
    page = open_as(lead, "workflows/dash")
    area = page.locator("main")
    area.get_by_text("Versions", exact=True).click()
    area.get_by_text("Changes from the active version (dash@1)").click()
    expect(area.locator(".add")).to_have_text("+   - {key: a, title: Run it twice}")
    assert "false" not in area.inner_text()
    area.get_by_role("button", name="Activate").first.click()
    expect(page.get_by_role("status")).to_contain_text("dash@2 is now active")
    expect(page.get_by_role("link", name="Schedules")).to_have_count(0)  # it works, but is not in the menu
    page.goto(page.url.split("#")[0] + "#/schedules")
    expect(page.locator("main")).to_contain_text("0 2 * * * (UTC)")
    expect(page.locator("tr", has_text="scope")).to_contain_text("0 / 3")


def test_tokens_that_cannot_decide(case, open_as, site, browser):
    w, _, ids = case([step("a", gate={"before": True})])
    page = open_as(w, "review")
    expect(page.locator(f"[data-ticket={ids['a']}]")).to_be_visible()
    expect(page.locator("main")).to_contain_text("can look but not decide")
    assert page.get_by_role("button", name="Approve").count() == 0
    w.headers = {"Authorization": "Bearer nope"}
    expect(open_as(w).get_by_role("alert")).to_contain_text("not valid")


def test_page_policy(api):
    r = api.get("/")
    assert "default-src 'none'" in r.headers["content-security-policy"]
    body = r.text
    assert not any(f"{x}=" in body or f"{x} =" in body for x in ("innerHTML", "outerHTML"))
    assert 'src="http' not in body and "@import" not in body
