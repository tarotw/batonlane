"""The interview as plain functions: no server, no database, and a model that says what the test tells it to."""

import json
import re
from pathlib import Path

import pytest
import yaml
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
    iv.suggested = []
    for a in answers:
        iv.messages.append({"who": "person", "text": a})
        turn = grill.guided(iv)
        iv.draft, iv.settled, iv.proposed = grill.advance(iv.draft, iv.settled, iv.proposed, turn, skills)
        assert not iv.proposed  # nobody has to confirm what they answered themselves
        iv.suggested += [(turn.asked, o.label) for o in turn.reply.options if o.suggested]
        iv.messages.append({"who": "batonlane", "text": turn.reply.message, "asked": turn.asked})
    return iv, turn


def kinds(iv):
    return [(p["kind"], p["step"]) for p in grill.open_points(iv.draft, iv.settled)]


def test_a_whole_interview_without_a_model():
    say = grill.SAY["zh"]
    iv, turn = talk(
        ["新 build 出來要回歸測試", "1. 撰寫測試計畫\n2. 上機執行測試\n3. 打電話給客戶\n4. 產生測試報告", say["match_yes"],
         say["hand"], "2 bob", "計畫檔案", "log 連結", "build 編號、客戶", "2 前，4 後", "2 bob、4 alice", "2 退回 1，計畫漏了項目", say["confidential_none"], "Build 回歸測試"],
        lang="zh",
    )  # fmt: skip
    assert kinds(iv) == [] and turn.reply.message == say["done"]
    d = iv.draft
    assert d.title == "Build 回歸測試" and re.fullmatch("wf-[0-9a-f]{6}", d.name)
    assert [i.name for i in d.inputs] == ["build_編號", "客戶"]
    assert [(s.approvers, s.reviewers) for s in d.steps] == [
        ([], []),
        (["bob"], []),
        ([], []),
        ([], ["alice"]),
    ]
    assert [s.skill for s in d.steps] == ["test-planner", "bench-runner", None, "report-writer"]
    assert [s.assignee for s in d.steps] == ["@starter", "bob", "@starter", "@starter"]
    assert d.steps[2].by == "person" and d.steps[1].gate.before and d.steps[3].gate.after
    assert [(r.to, r.when) for r in d.steps[1].rework] == [("step-1", "計畫漏了項目")]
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
    assert grill.open_points(same, set(grill.TOPICS)) == []
    same.steps[1].assignee = "@anyone"
    assert grill.open_points(same, set(grill.TOPICS)) == [{"kind": "deliver", "step": "a"}]


def change(**kw):
    return grill.Change(**kw)


def test_changes_are_checked_against_the_catalog_and_the_graph():
    draft = grill.apply(Draft(), [change(op="step", title="Plan it"), change(op="step", title="Run on {{build}}")], SKILLS)  # fmt: skip
    assert [(s.key, s.needs) for s in draft.steps] == [("plan-it", []), ("run-on-build", ["plan-it"])]
    assert [i.name for i in draft.inputs] == ["build"]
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
            grill.apply(draft, [bad], SKILLS)
    three = grill.apply(draft, [change(op="step", key="end", title="End")], SKILLS)
    two = grill.apply(three, [change(op="remove", key="run-on-build")], SKILLS)
    assert two.steps[1].needs == ["plan-it"]  # the chain closes over the gap


def model(*answers):
    """A stand-in for llm.chat that gives these answers in turn and remembers what it was asked."""
    left = list(answers)

    def chat(messages, schema=None):
        chat.asked.append(messages)
        return left.pop(0)

    chat.asked = []
    return chat


GOOD = {
    "message": "Who runs it?",
    "options": [{"label": "Me", "suggested": True}],
    "changes": [{"op": "step", "title": "Plan", "skill": "test-planner"}],
}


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
    invented = json.dumps({**GOOD, "changes": [{"op": "step", "title": "Plan", "skill": "super-planner"}]})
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
    assert "- tool-24 (others): Something" in user["content"] and "Only by name: tool-" in user["content"]
    assert len(user["content"]) < 12_000
    assert "- who, step 'a'" in user["content"] and "secret failure" not in user["content"]


def test_matching_works_in_both_languages():
    english = [{**s, "description": s["description"].split("。")[0]} for s in SKILLS]
    english += [{"name": "bench-reserve", "description": "Book a lab bench (deprecated)", "owner": ""}]
    english += [{"name": "bench-booking", "description": "Book a bench in the lab calendar", "owner": ""}]
    found = [s["name"] for s in catalog.match("預約實驗室的設備", english)]
    assert found.index("bench-booking") < found.index("bench-reserve")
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
        *({"op": "settle", "topic": t, "summary": "None."} for t in grill.TOPICS),
    ]  # fmt: skip
    draft, n = llm_check.interview(
        scenario, 5, chat=model(json.dumps({"message": "Done.", "changes": changes}))
    )
    assert n["finished"] and n["turns"] == 1 and all(ok for _, ok in llm_check.judge(draft, expect))
    lazy = json.dumps({"message": "Next?", "changes": []})
    draft, n = llm_check.interview(scenario, 2, chat=model(lazy, lazy, "Yes.", lazy, lazy, "Yes."))
    assert (n["asked"], n["suggested"], n["repairs"]) == (2, 0, 2)
    assert not n["finished"] and not all(ok for _, ok in llm_check.judge(draft, expect))


def test_every_fixed_question_after_the_first_two_suggests_an_answer():
    """And each suggestion is an answer that the next question accepts."""
    for lang, steps in (("en", "Write the test plan\nPhone a friend"), ("zh", "撰寫測試計畫\n打電話給客戶")):
        say = grill.SAY[lang]
        iv, turn = talk(["新 build 要測試", steps], lang)
        while kinds(iv):
            label = next(o.label for o in turn.reply.options if o.suggested)
            assert turn.reply.options[0].label == label
            iv, turn = talk([m["text"] for m in iv.messages if m["who"] == "person"] + [label], lang)
        assert turn.reply.message == say["done"]
        assert [k for k, _ in iv.suggested] == ["match", "how:phone-a-friend" if lang == "en" else "how:step-2", "who", "inputs", "gates", "reviewer", "rework", "confidential", "name"]  # fmt: skip
        plan, call = iv.draft.steps
        assert plan.skill == "test-planner" and call.by == "person" and call.gate.after
        assert [r.to for r in call.rework] == [plan.key] and iv.draft.title == "新 build 要測試"
        assert (
            "@other" in (*call.approvers, *call.reviewers) and iv.draft.inputs
        )  # nobody checks their own work
        assert plan.instructions and call.instructions  # confidential, for every step


def test_a_question_without_a_suggestion_goes_back_once_and_then_counts():
    bare = json.dumps({**GOOD, "options": [{"label": "Me"}]})
    chat = model(bare, json.dumps(GOOD))
    turn = grill.ask_model(grill.Interview(Draft(), SKILLS), chat)
    assert turn.repairs == 1 and turn.reply.options[0].suggested
    assert "no suggested answer" in chat.asked[1][-1]["content"]
    assert grill.ask_model(grill.Interview(Draft(), SKILLS), model(bare, bare)).reply.message
    two = {"message": "?", "options": [{"label": "a"}, {"label": "b", "suggested": True}, {"label": "c", "suggested": True}]}  # fmt: skip
    assert [(o.label, o.suggested) for o in grill.Reply.model_validate(two).options] == [("b", True), ("a", False), ("c", False)]  # fmt: skip


def settle(topic, summary="None."):
    return change(op="settle", topic=topic, summary=summary)


def test_only_the_person_settles_a_topic():
    draft = grill.apply(Draft(), [change(op="step", title="Plan"), change(op="step", title="Run")], SKILLS)

    def after(settled, proposed, *changes, draft=draft):
        turn = grill.Turn(grill.Reply(message="ok", changes=list(changes)))
        return grill.advance(draft, set(settled), dict(proposed), turn, SKILLS)

    _, settled, proposed = after([], {}, settle("gates", "Nowhere"))
    assert settled == set() and proposed == {"gates": "Nowhere"}
    assert "gates" in [p["kind"] for p in grill.open_points(draft, settled)]
    assert "gates" not in [p["kind"] for p in grill.to_ask(draft, settled, proposed)]
    text = grill.situation(grill.Interview(draft, SKILLS, proposed=proposed))
    assert "WAITING FOR CONFIRMATION\n- gates: Nowhere" in text and "- gates: which steps" not in text

    # What was confirmed counts only as long as it is still true.
    everything, gate = grill.TOPICS, change(op="step", key="run", approve_before=True)
    assert after(everything, {}, change(op="step", key="run", instructions="x"))[1] == set(everything)
    assert after(everything, {}, settle("gates"))[1:] == (set(everything), {})
    rest = set(everything) - {"gates"}
    assert after(everything, {}, gate)[1] == rest
    _, settled, proposed = after(["rework"], {"gates": "Nowhere"}, gate)
    assert (
        settled == {"rework"} and "has changed" in proposed["gates"]
    )  # nobody has to ask again, only to look again
    assert after(everything, {}, change(op="step", title="New"))[1] == {"inputs"}
    assert after(everything, {}, gate, settle("gates", "Before run"))[1:] == (rest, {"gates": "Before run"})  # fmt: skip

    with pytest.raises(llm.ModelError, match="needs a summary"):
        silent = json.dumps({**GOOD, "changes": [{"op": "settle", "topic": "rework"}]})
        grill.ask_model(grill.Interview(draft, SKILLS), model(silent, silent))


HARD = yaml.safe_load(Path(llm_check.__file__).with_name("llm_check_hard.yaml").read_text())


def test_the_hard_scenarios_only_name_skills_that_exist():
    names = {s["name"] for s in HARD["skills"]}
    assert len(names) == len(HARD["skills"]) > config.LLM_MAX_SKILLS
    for scenario in HARD["scenarios"]:
        e = scenario["expect"]
        refs = [
            *e["skills"],
            *e.get("may", []),
            *e.get("assignee", {}),
            *(x for b in e.get("back", []) for x in b),
        ]
        refs += [*e.get("approvers", {}), *e.get("reviewers", {}), *e.get("results", {}), *e.get("ends", {})]
        assert {n for r in refs if r[0] != "~" for n in r.split("|")} <= names, scenario["name"]


def test_the_hard_check_sees_branches_ways_back_and_who_decides():
    expect = next(
        s["expect"] for s in HARD["scenarios"] if "ends" in s["expect"] and "ordered" in s["expect"]
    )
    who = {
        "bench-runner": "sam",
        "log-triage": "ken",
        "issue-router": "ken",
        "report-writer": "joy",
        "build-notifier": "@starter",
    }
    steps = {k: {"key": k, "title": k, "skill": k, "by": "agent", "assignee": v} for k, v in who.items()}
    steps["bench-runner"]["results"] = ["全部通過", "有失敗", "失敗超過三成"]
    steps["log-triage"] |= {
        "needs": ["bench-runner"],
        "only_if": {"step": "bench-runner", "results": ["有失敗"]},
    }
    steps["issue-router"]["needs"] = ["log-triage"]
    steps["report-writer"] |= {
        "needs": ["issue-router", "bench-runner"],
        "only_if": {"step": "bench-runner", "results": ["全部通過", "有失敗"]},
    }
    steps["build-notifier"] |= {
        "needs": ["bench-runner"],
        "only_if": {"step": "bench-runner", "results": ["失敗超過三成"]},
    }
    failed = lambda: [n for n, ok in llm_check.judge(Draft(steps=list(steps.values())), expect) if not ok]
    assert failed() == []
    del steps["report-writer"]["only_if"]  # then a broken build gets a report too
    assert len(failed()) == 1 and "三成" in failed()[0]

    steps["bench-runner"] |= {"approvers": ["leo"], "reviewers": ["nina", "mia"]}
    steps["issue-router"]["rework"] = [{"to": "bench-runner", "when": "flaky"}]
    e = {
        "skills": [],
        "may": list(who),
        "ordered": False,
        "approvers": {"bench-runner": ["leo"]},
        "reviewers": {"bench-runner": ["mia", "nina"]},
        "back": [["issue-router", "bench-runner"], ["issue-router", "log-triage"]],
        "parallel": [["log-triage", "build-notifier"], ["bench-runner", "log-triage"]],
    }
    assert [ok for _, ok in llm_check.judge(Draft(steps=list(steps.values())), e)] == [
        True,
        True,
        False,
        True,
        False,
        True,
        False,
    ]


def test_a_step_that_depends_on_a_result_waits_for_it():
    draft = Draft(steps=[{"key": "run", "title": "Run"}, {"key": "say", "title": "Say", "needs": ["run"]}])
    only_if = {"step": "run", "results": ["bad"]}
    changes = [
        grill.Change(op="step", key="run", results=["good", "bad"]),
        grill.Change(op="step", key="stop", title="Stop", needs=[], only_if=only_if),
        grill.Change(op="step", key="mail", title="Mail", needs=["say"], only_if=only_if),
        grill.Change(op="step", key="mail", needs=["say"]),
    ]
    new = {s.key: s for s in grill.apply(draft, changes, SKILLS).steps}
    assert new["stop"].needs == ["run"] and new["mail"].needs == ["say", "run"]
