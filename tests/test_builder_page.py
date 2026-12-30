"""Building a workflow in a real browser: company account, interview, edits on the page, start, connect an agent."""

import re

import pytest
from playwright.sync_api import expect

from .test_builder import folder  # noqa: F401

NASTY = "<img src=x onerror=\"document.title='owned'\">"


@pytest.fixture
def page_as(site, company, browser):
    pages = []

    def go(name, path="", lang="en-US"):
        page = browser.new_context(locale=lang).new_page()
        page.set_default_timeout(8000)
        page.problems = []
        page.on("pageerror", lambda e: page.problems.append(str(e)))
        page.on("dialog", lambda d: d.accept())
        pages.append(page)
        page.goto(f"{site}/#/{path}")
        zh = lang.startswith("zh")
        page.get_by_label("帳號" if zh else "Account").fill(name)
        page.get_by_label("密碼" if zh else "Password").fill(name + "-demo")
        page.get_by_role("button", name="登入" if zh else "Sign in").click()
        expect(page.locator("header")).to_contain_text(name)
        return page

    yield go
    for page in pages:
        assert page.problems == []
        page.context.close()


def answer(page, text):
    n = page.locator(".bubble").count()
    page.locator("#answer").fill(text)
    page.locator("#answer").press("Enter")
    expect(page.locator(".bubble")).to_have_count(n + 2)


def test_from_a_sentence_to_a_running_case(folder, page_as, user):  # noqa: F811
    page = page_as("alice", lang="zh-TW")
    page.get_by_role("link", name="工作流", exact=True).click()
    page.get_by_role("button", name="建立工作流").click()
    expect(page.locator(".bubble")).to_have_count(1)
    answer(page, "新 build 要測試")
    answer(page, "Write a test plan\nRun tests on the bench\n寄信給客戶")
    page.get_by_role("button", name="全部採用").click()
    expect(page.locator(".node")).to_have_count(3)
    page.get_by_role("button", name="清單").click()
    cards = page.locator(".card")
    expect(cards.nth(0)).to_contain_text("test-planner")
    expect(cards.nth(1)).to_contain_text("bench-runner")
    page.locator(".options").get_by_role("button", name="由人動手做").click()
    expect(cards.nth(2)).to_contain_text("人工")
    answer(page, "2 bob")
    expect(page.locator(".arrow").first).to_contain_text("交棒給 bob")
    expect(page.locator("summary", has_text="件事沒決定")).to_be_visible()

    # Change a step on the page. Moving on to the next field saves the last one and keeps the cursor.
    cards.nth(1).locator("button.head").click()
    page.locator("#s-title").fill("Run {{build}} on the bench")
    page.locator("#s-title").press("Tab")
    expect(page.locator("#draft")).to_contain_text("每次開始時要提供：build")
    expect(page.locator("#s-how")).to_be_focused()
    page.locator("#s-before").check()
    page.locator("#s-deliver").fill("Link to the logs")
    page.get_by_role("button", name="在後面加一步").click()
    expect(page.locator("#s-title")).to_be_focused()
    page.locator("#s-title").fill("Look at the logs")
    page.get_by_role("button", name="收合").click()
    expect(cards).to_have_count(4)
    expect(cards.nth(1)).to_contain_text("Link to the logs")
    expect(cards.nth(2)).to_contain_text("Look at the logs")
    page.reload()
    expect(cards.nth(2)).to_contain_text("Look at the logs")
    expect(page.locator(".bubble").nth(1)).to_have_text("新 build 要測試")

    page.get_by_label("名稱").fill("頁面流程")
    page.get_by_role("button", name="完成", exact=True).click()
    expect(page.locator("#flash")).to_contain_text("件事沒決定，決定後才能完成")
    settled = page.locator("#draft .settled")
    while not settled.count():  # every question that is left comes with an answer to click on
        n = page.locator(".bubble").count()
        assert n < 40
        page.locator(".options .suggested").click()
        expect(page.locator(".bubble")).to_have_count(n + 2)
    expect(cards.nth(3)).to_contain_text("完成後審核")
    expect(settled).to_have_text("都決定好了。")
    page.get_by_role("button", name="完成", exact=True).click()
    expect(page.get_by_role("status")).to_contain_text("頁面流程建好了")

    # A trial is hers alone. Without a model that uses tools, the first step has to be done in her own agent.
    page.get_by_label("build", exact=True).fill("B42")
    page.get_by_role("button", name="開始試跑").click()
    expect(page.locator("h1")).to_contain_text("頁面流程 B42")
    expect(page.locator("main")).to_contain_text("試跑，只有你看得到")
    expect(page.locator("main")).to_contain_text("Run B42 on the bench")
    page.get_by_role("link", name="首頁").click()
    mine = page.locator("[data-mine]", has_text="頁面流程 B42")  # other tests may have left her work too
    expect(mine).to_contain_text("輪到你了")
    expect(mine.locator("details", has_text="改用我自己的 agent")).to_have_attribute(
        "open", ""
    )  # the only way
    expect(mine).to_contain_text(re.compile(r"用 Batonlane 接手 T-\d+"))


def test_the_model_answers_later(folder, page_as, model):  # noqa: F811
    page = page_as("bob", "workflows")
    page.get_by_role("button", name="New workflow").click()
    step = {"op": "step", "key": "a", "title": NASTY, "skill": "test-planner"}
    model.answers = [
        {
            "message": NASTY,
            "options": [{"label": "Me", "note": "most likely", "suggested": True}],
            "changes": [step],
        }
    ]
    expect(page.locator(".bubble")).to_have_count(1)
    page.locator("#answer").fill("half a wor")
    page.locator("#answer").evaluate(  # Enter that only confirms a word in a Chinese input method
        "x => x.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', isComposing: true, bubbles: true}))"
    )
    assert page.locator(".bubble").count() == 1
    page.locator("#answer").press("Enter")
    expect(page.locator(".bubble").last).to_contain_text("onerror")
    expect(page.locator(".node")).to_contain_text("onerror")
    page.get_by_role("button", name="List", exact=True).click()
    expect(page.locator(".card")).to_contain_text("onerror")
    assert page.locator("main img").count() == 0 and "owned" not in page.title()
    model.answers = [500]
    page.get_by_role("button", name="Suggested Me most likely").click()
    expect(page.locator(".bubble.bad")).to_contain_text("HTTP 500")
    page.get_by_role("button", name="Go on without the model").click()
    expect(page.locator(".bubble").last).to_contain_text("Who takes each step?")
    expect(page.get_by_role("button", name="Use the model again")).to_be_visible()


def test_confirming_an_agent(api, page_as):
    ask = api.post("/v1/device", json={"label": "codex on laptop"}).json()
    page = page_as("bob", "connect/" + ask["user_code"])  # the link works before signing in
    expect(page.locator(".code")).to_have_text(ask["user_code"])
    page.get_by_role("button", name="Yes, connect it").click()
    expect(page.get_by_role("status")).to_contain_text("It is connected")
    assert api.post("/v1/device/token", json={"device_code": ask["device_code"]}).status_code == 200
    page.get_by_role("link", name="Use your own agent").click()
    page.reload()
    page.get_by_role("button", name="Disconnect codex on laptop").first.click()
    expect(page.locator("main")).to_contain_text("Nothing is connected yet")


def test_running_from_opencode(api, site, user, page_as):
    """The page explains it, and gives a sentence that can be pasted as it is."""
    lead = user(scopes=["work", "approve"])
    source = "name: oc-flow\ntitle: From OpenCode\ndescription: d\ninputs: [build, {name: spec, type: file}]\nsteps: [{key: a, title: A}]\n"
    assert lead.api.post("/v1/workflows", content=source, headers=lead.headers).status_code == 201
    user(scopes=["approve"])("POST", "/workflows/oc-flow/1/activate")
    page = page_as("bob", "agents")
    main = page.locator("main")
    expect(page.locator("#set-up")).to_contain_text(f"curl -fsSL {site}/install.py | python3 -")
    expect(page.locator("#set-up")).to_contain_text("/batonlane")
    page.get_by_label("Workflow", exact=True).select_option("oc-flow")
    expect(page.locator("#say-start code")).to_have_text(
        "Use Batonlane to start the workflow oc-flow, build: …, spec: (path of the file)"
    )
    page.get_by_role("button", name="Codex", exact=True).click()
    expect(main).to_contain_text("Codex cannot reach localhost")
    expect(page.get_by_label("Workflow", exact=True)).to_have_value("oc-flow")
    expect(page.locator("#set-up")).not_to_contain_text("type /batonlane")
    page.get_by_role("button", name="OpenCode", exact=True).click()

    page.goto(site + "/#/workflows/oc-flow")
    page.get_by_text("Run it from OpenCode or another agent").click()
    page.get_by_label("build", exact=True).fill("B7")
    expect(page.locator(".elsewhere code")).to_contain_text("oc-flow, build: B7, spec: (path of the file)")
    page.locator(".elsewhere a").click()
    expect(page.locator("h1")).to_have_text("Use your own agent")


def test_signing_in_and_out(site, page_as):
    page = page_as("alice")
    page.reload()
    expect(page.locator("header")).to_contain_text("alice")
    page.get_by_role("button", name="Sign out").click()
    page.get_by_label("Account").fill("alice")
    page.get_by_label("Password").fill("wrong")
    page.get_by_role("button", name="Sign in").click()
    expect(page.get_by_role("alert")).to_contain_text("is wrong")
    expect(page.get_by_label("Account")).to_have_value("alice")
    page.get_by_role("button", name="Use an access token instead").click()
    expect(page.get_by_label("Access token")).to_be_visible()


def test_the_catalog_page(folder, page_as):  # noqa: F811
    page = page_as("alice", "skills")
    expect(page.locator("[data-skill]")).to_have_count(2)
    page.get_by_label("Search").fill("bench")
    expect(page.locator("[data-skill]")).to_have_count(1)
    page.get_by_text("Show SKILL.md").click()
    expect(page.locator("pre")).to_contain_text("# bench-runner")
    page.get_by_text("Publish a skill").click()
    page.get_by_label("SKILL.md").fill("---\nname: from-the-page\ndescription: x\n---\n")
    page.get_by_role("button", name="Publish").click()
    expect(page.get_by_role("status")).to_contain_text("from-the-page is in the catalog")
    page.get_by_role("button", name="Remove from-the-page").click()
    expect(page.get_by_role("status")).to_contain_text("removed")


def test_the_page_says_what_was_looked_up(folder, page_as, tool_model):  # noqa: F811
    tool_model.answers = [
        [("read_skill", {"name": "test-planner"})],
        [("reply", {"message": "Who plans?", "options": [{"label": "Me", "suggested": True}], "changes": [{"op": "step", "title": "Plan", "skill": "test-planner"}]})],
    ]  # fmt: skip
    page = page_as("alice", lang="zh-TW")
    page.get_by_role("link", name="工作流", exact=True).click()
    page.get_by_role("button", name="建立工作流").click()
    answer(page, "新 build 要測試")
    expect(page.locator(".bubble").last).to_contain_text("查閱了：test-planner")
    expect(page.locator(".node").first).to_contain_text("test-planner")


def test_the_person_confirms_what_the_model_understood(folder, page_as, model):  # noqa: F811
    page = page_as("bob", "workflows")
    page.get_by_role("button", name="New workflow").click()
    step = {"op": "step", "key": "a", "title": "Plan", "skill": "test-planner", "assignee": "@starter"}
    settle = [{"op": "settle", "topic": k, "summary": NASTY} for k in ("inputs", "gates", "confidential")]
    gate = {**step, "approve_before": True, "reviewer": "alice"}
    model.answers = [{"message": "Please confirm.", "changes": [{"op": "workflow", "name": "bobs", "description": "d"}, gate, *settle]}]  # fmt: skip
    expect(page.locator(".bubble")).to_have_count(1)
    answer(page, "I plan")
    gates, secret = (page.get_by_role("group", name=n) for n in ("Approval", "Confidential data"))
    expect(gates).to_contain_text("1. Plan: Approval before, decided by alice")  # read from the workflow
    expect(gates).not_to_contain_text("onerror")
    expect(secret).to_contain_text("onerror")
    assert page.locator("main img").count() == 0
    page.get_by_role("button", name="Finish building", exact=True).click()
    expect(page.locator("#flash")).to_contain_text("3 things are still open")
    page.get_by_role("group", name="Inputs").get_by_role("button", name="Yes, that is right").click()
    secret.get_by_role("button", name="No, change it").click()
    expect(page.locator("#answer")).to_have_value("Confidential data is not right: ")
    secret.get_by_role("button", name="Yes, that is right").click()
    expect(secret).to_have_count(0)
    gates.get_by_role("button", name="Yes, that is right").click()
    expect(page.locator("#draft .settled")).to_have_text("Everything is decided.")
    page.get_by_role("button", name="Finish building", exact=True).click()
    expect(page.get_by_role("status")).to_contain_text("bobs is ready")
