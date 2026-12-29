"""Three small extensions of the interview, which docs/zh-TW/harness.md uses as patterns: a point that must be
settled, a tool, and showing what is being read."""

import threading
from pathlib import Path

import pytest
from batonlane_server import config, designs, grill, interviewer
from playwright.sync_api import expect

from .test_builder import finished, folder  # noqa: F401
from .test_builder_page import page_as  # noqa: F401
from .test_grill import kinds, talk
from .test_interviewer import PLAN, Shelf, interview, reply, results

EXAMPLE = Path(__file__).parents[1] / "examples/equipment.yaml"


def test_equipment_progress_and_confidential_data(folder, user, tool_model, monkeypatch):  # noqa: F811
    monkeypatch.setattr(config, "EQUIPMENT_FILE", str(EXAMPLE))
    go, reached = threading.Event(), threading.Event()

    def second(body):
        reached.set()
        go.wait(10)
        return [("find_equipment", {"words": "5G bench"})]

    def third(body):
        assert "bench-a" in results(body)[-1]
        assert "confidential" in body["messages"][0]["content"]
        return reply("ok?", [PLAN, {"op": "settle", "topic": "confidential", "summary": "None of them"}])

    tool_model.answers = [[("read_skill", {"name": "test-planner"})], second, third]
    w = user()
    d = w("POST", "/designs", {}, 201)["id"]
    w("POST", f"/designs/{d}/say", {"text": "hi"})
    assert reached.wait(10)
    now = w("GET", f"/designs/{d}")
    assert now["thinking"] and now["doing"] == "test-planner"
    go.set()
    done = finished(w, d)
    assert done["doing"] is None and done["proposed"] == {"confidential": "None of them"}, done["messages"]
    assert "confidential" in [p["kind"] for p in done["open"]]  # until the person confirms it


def test_the_fixed_questions_ask_about_confidential_data():
    say = grill.SAY["zh"]
    iv, _ = talk(
        [
            "新 build 出來要回歸測試",
            "撰寫測試計畫\n上機執行測試",
            say["match_yes"],
            say["who_me"],
            say["inputs_none"],
            say["gates_none"],
            say["rework_none"],
            "2 只能放在內部檔案伺服器",
        ],
        lang="zh",
    )
    assert "檔案伺服器" in iv.draft.steps[1].instructions and iv.draft.steps[0].instructions == ""
    assert kinds(iv) == [("name", None)]


def test_the_page_says_what_is_being_read(folder, page_as, tool_model):  # noqa: F811
    go = threading.Event()

    def second(body):
        go.wait(15)
        return reply("Bob 上機前需要 build 編號嗎？", [PLAN], [{"label": "需要", "suggested": True}])

    tool_model.answers = [[("read_skill", {"name": "test-planner"})], second]
    page = page_as("alice", lang="zh-TW")
    page.get_by_role("link", name="工作流", exact=True).click()
    page.get_by_role("button", name="建立工作流").click()
    expect(page.locator(".bubble")).to_have_count(1)
    page.locator("#answer").fill("新 build 出來我寫測試計畫，再由 bob 上機")
    page.locator("#answer").press("Enter")
    expect(page.locator(".thinking")).to_have_text("正在查閱 test-planner…")
    go.set()
    expect(page.locator(".bubble")).to_have_count(3)
    expect(page.locator(".topics")).to_contain_text("機密資料")


@pytest.mark.parametrize("text", [None, "- just text", "a: [", "7"])
def test_without_a_usable_file_there_is_no_equipment(tool_model, monkeypatch, tmp_path, text):
    path = tmp_path / "equipment.yaml"
    if text:
        path.write_text(text)
    monkeypatch.setattr(config, "EQUIPMENT_FILE", str(path))
    assert designs.Library("D-0", 0).equipment() == []
    tool_model.answers = [reply()]
    interviewer.ask(interview(), Shelf())
    assert "find_equipment" not in str(tool_model.asked[0][2])
