"""The interview as plain functions: no server, no database, and a model that says what the test tells it to."""

import json

import pytest
from batonlane_server import catalog, config, grill, llm, llm_check
from batonlane_server.errors import Invalid
from batonlane_server.workflow import Draft, dump, parse

SKILLS = [
    {
        "name": "test-planner",
        "description": "Write a test plan from requirements. 撰寫測試計畫",
        "owner": "planning",
    },
    {"name": "bench-runner", "description": "Run a suite on the lab bench. 上機執行測試", "owner": "lab"},
    {"name": "report-writer", "description": "Write a test report. 產生測試報告", "owner": ""},
]


def talk(answers, lang="en", skills=SKILLS):
    """Answer the guided questions in order and return the workflow and the last thing Batonlane said."""
    iv = grill.Interview(Draft(), skills, set(), [{"who": "batonlane", "text": "", "asked": "goal"}], lang)
    for a in answers:
        iv.messages.append({"who": "person", "text": a})
        turn = grill.guided(iv)
        iv.draft, iv.settled = grill.apply(iv.draft, iv.settled, turn.reply.changes, skills)
        iv.messages.append({"who": "batonlane", "text": turn.reply.message, "asked": turn.asked})
    return iv, turn


def kinds(iv):
    return [(p["kind"], p["step"]) for p in grill.open_points(iv.draft, iv.settled)]


def test_a_whole_interview_without_a_model():
    say = grill.SAY["zh"]
    iv, turn = talk(
        ["新 build 出來要回歸測試", "1. 撰寫測試計畫\n2. 上機執行測試\n3. 打電話給客戶\n4. 產生測試報告", say["match_yes"],
         say["hand"], "2 bob", "計畫檔案", "log 連結", "2 前，4 後", "2 退回 1，計畫漏了項目", say["confidential_none"], "Build regression"],
        lang="zh",
    )  # fmt: skip
    assert kinds(iv) == [] and turn.reply.message == say["done"]
    d = iv.draft
    assert d.name == "build-regression"
    assert [s.skill for s in d.steps] == ["test-planner", "bench-runner", None, "report-writer"]
    assert [s.assignee for s in d.steps] == ["@starter", "bob", "@starter", "@starter"]
    assert d.steps[2].by == "person" and d.steps[1].gate.before and d.steps[3].gate.after
    assert "撰寫測試計畫" in d.steps[1].instructions
    assert parse(dump(d)).model_dump() == d.model_dump()  # what is published is what was on the page


def test_a_missing_skill_is_written_down_and_nonsense_is_asked_again():
    say = grill.SAY["en"]
    iv, turn = talk(["Check a build", "Phone a friend", "zzz"])
    assert "zzz" in turn.reply.message and turn.asked == "how:phone-a-friend"
    iv, turn = talk(["Check a build", "Phone a friend", say["gap"], "Book the bench by itself", "???"])
    assert iv.draft.steps[0].gap == "Book the bench by itself" and iv.draft.steps[0].by == "person"
    assert turn.reply.message.startswith(say["unclear"]) and turn.asked == "who"


def test_what_is_open_depends_on_who_goes_on():
    step = {"by": "agent", "title": "x"}
    same = Draft(description="d", name="n", steps=[{**step, "key": "a", "assignee": "bob"}, {**step, "key": "b", "needs": ["a"], "assignee": "bob"}])  # fmt: skip
    assert grill.open_points(same, {"gates", "rework", "confidential"}) == []
    same.steps[1].assignee = "@anyone"
    assert grill.open_points(same, {"gates", "rework", "confidential"}) == [{"kind": "deliver", "step": "a"}]


def change(**kw):
    return grill.Change(**kw)


def test_changes_are_checked_against_the_catalog_and_the_graph():
    draft, _ = grill.apply(Draft(), set(), [change(op="step", title="Plan it"), change(op="step", title="Run on {{build}}")], SKILLS)  # fmt: skip
    assert [(s.key, s.needs) for s in draft.steps] == [("plan-it", []), ("run-on-build", ["plan-it"])]
    assert draft.inputs == ["build"]
    for bad, reason in [
        (change(op="step", key="plan-it", skill="planner"), "closest: test-planner"),
        (change(op="step", key="plan-it", needs=["run-on-build"]), "cycle"),
        (change(op="step", key="plan-it", needs=["nope"]), "unknown step"),
        (change(op="step", key="new"), "needs a title"),
        (change(op="step", key="plan-it", assignee="Bob Lin"), "not an account name"),
        (change(op="remove", key="nope"), "no such step"),
        (change(op="workflow", name="Not A Slug"), "name"),
    ]:
        with pytest.raises(Invalid, match=reason):
            grill.apply(draft, set(), [bad], SKILLS)
    three, _ = grill.apply(draft, set(), [change(op="step", key="end", title="End")], SKILLS)
    two, _ = grill.apply(three, set(), [change(op="remove", key="run-on-build")], SKILLS)
    assert two.steps[1].needs == ["plan-it"]  # the chain closes over the gap


def model(*answers):
    """A stand-in for llm.chat that gives these answers in turn and remembers what it was asked."""
    left = list(answers)

    def chat(messages, schema=None):
        chat.asked.append(messages)
        return left.pop(0)

    chat.asked = []
    return chat


GOOD = {"message": "Who runs it?", "changes": [{"op": "step", "title": "Plan", "skill": "test-planner"}]}


@pytest.mark.parametrize(
    "text",
    [
        json.dumps(GOOD),
        "Sure!\n```json\n" + json.dumps(GOOD, indent=2) + "\n```\nHope this helps {really}.",
        "<think>maybe {this}?</think>" + json.dumps(GOOD),
        "thinking without a start tag {x}</think>\n" + json.dumps({**GOOD, "extra": 1}),
        json.dumps({**GOOD, "message": "two\nlines"}).replace("\\n", "\n"),
    ],
)
def test_wrapping_around_the_json_is_ignored(text):
    turn = grill.ask_model(grill.Interview(Draft(), SKILLS), model(text))
    assert turn.repairs == 0 and turn.reply.changes[0].skill == "test-planner"


def test_a_wrong_answer_goes_back_once_with_the_reason():
    invented = json.dumps(
        {"message": "ok", "changes": [{"op": "step", "title": "Plan", "skill": "super-planner"}]}
    )
    chat = model(invented, json.dumps(GOOD))
    assert grill.ask_model(grill.Interview(Draft(), SKILLS), chat).repairs == 1
    assert "no skill 'super-planner'" in chat.asked[1][-1]["content"]
    with pytest.raises(llm.ModelError, match="twice"):
        grill.ask_model(grill.Interview(Draft(), SKILLS), model("I would rather talk.", invented))


def test_the_prompt_holds_the_state_and_stays_small(monkeypatch):
    monkeypatch.setattr(config, "LLM_MAX_SKILLS", 5)
    many = [
        {"name": f"tool-{i}", "description": "Something else " * 50, "owner": ""} for i in range(500)
    ] + SKILLS
    draft = Draft(steps=[{"key": "a", "title": "Report", "skill": "tool-7", "by": "agent"}])
    said = [
        {"who": "person", "text": "I run the suite on the lab bench"},
        {"who": "batonlane", "text": "secret failure", "error": True},
    ]
    system, user = grill.prompt(grill.Interview(draft, many, set(), said, "zh"))
    assert "Traditional Chinese" in system["content"]
    assert "- tool-7:" in user["content"] and "- bench-runner (lab):" in user["content"]
    assert "more are not shown" in user["content"] and len(user["content"]) < 6000
    assert "- who, step 'a'" in user["content"] and "secret failure" not in user["content"]


def test_matching_works_in_both_languages():
    assert catalog.match("上機跑測試", SKILLS)[0]["name"] == "bench-runner"
    assert catalog.match("Write the final reports", SKILLS)[0]["name"] == "report-writer"
    assert catalog.match("lunch", SKILLS) == []


def test_the_model_check_tells_good_from_bad():
    """llm_check itself, with a model that does everything right at once, and one that forgets half."""
    skills = [{"name": n, "description": n, "owner": ""} for n in ("plan", "run", "slides")]
    scenario = {"opening": "hi", "facts": "...", "skills": skills}
    expect = {"skills": ["plan", "run"], "assignee": {"run": "bob"}, "approve_before": ["run"], "gap": False}
    changes = [
        {"op": "workflow", "name": "x", "description": "d"},
        {"op": "step", "title": "Plan", "skill": "plan", "assignee": "@starter", "deliver": "a file"},
        {"op": "step", "title": "Run", "skill": "run", "assignee": "bob", "approve_before": True},
        {"op": "settle", "topic": "gates"}, {"op": "settle", "topic": "rework"},
        {"op": "settle", "topic": "confidential"},
    ]  # fmt: skip
    draft, n = llm_check.interview(
        scenario, 5, chat=model(json.dumps({"message": "Done.", "changes": changes}))
    )
    assert n["finished"] and n["turns"] == 1 and all(ok for _, ok in llm_check.judge(draft, expect))
    lazy = json.dumps({"message": "Next?", "changes": []})
    draft, n = llm_check.interview(scenario, 2, chat=model(lazy, "Yes.", lazy, "Yes."))
    assert not n["finished"] and not all(ok for _, ok in llm_check.judge(draft, expect))
