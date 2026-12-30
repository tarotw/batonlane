"""The server's agent for workstations: what it may see, what it may propose, and that nothing depends on it."""

import json
import time

import pytest
from batonlane_server import agent, config

from .test_builder import folder  # noqa: F401
from .test_cli import batonlane, step  # noqa: F401


def advice(answer="Look at A-1.", *proposals):
    return [("reply", {"answer": answer, "proposals": [dict(zip(("action", "target", "text"), p, strict=False)) for p in proposals]})]  # fmt: skip


def gaps(*missing):
    return [("reply", {"missing": list(missing)})]


def answer(w, text, ticket=None, status=201):
    r = w("POST", "/consults", {"text": text, "ticket": ticket}, status)
    return r if status != 201 else w("GET", f"/consults/{r['id']}?wait=20")


def seen(model, n=-1):
    return json.dumps(model.asked[n][2]["messages"], ensure_ascii=False)


def results(model):
    return [m["content"] for m in model.asked[-1][2]["messages"] if m["role"] == "tool"]


def test_an_agent_that_is_stuck_gets_advice_it_can_use(case, tool_model, batonlane):  # noqa: F811
    w, c, ids = case([step("plan"), step("run", "plan")], goal="Release 7")
    me = batonlane(w)
    me("next")
    (me.home / "plan.txt").write_text("start " + "x" * 20_000 + " limit is 42 mA")
    me("attach", "plan.txt")
    tool_model.answers = [gaps()]
    me("done", "--summary", "The limit is in plan.txt")
    me("next")
    aid = w("GET", f"/cases/{c['id']}")["artifacts"][0]["id"]
    tool_model.answers = [
        [("load_capability", {"id": "missing-information"}), ("read_file", {"id": aid})],
        advice("The limit is 42 mA, from the plan.", ("fetch", aid), ("rework", ids["plan"], "say it; rm -rf $(x)")),
    ]  # fmt: skip
    said = me("consult", "Which limit applies?")
    assert "42 mA" in said and f"batonlane fetch {aid}" in said and "This is advice" in said
    assert f"rework -t {ids['run']} {ids['plan']} 'say it; rm -rf $(x)'" in said  # safe to paste into a shell
    asked = seen(tool_model, -2)
    assert "Release 7" in asked and "The limit is in plan.txt" in asked and "they hold it" in asked
    assert "42 mA" in results(tool_model)[-1] and "left out" in results(tool_model)[-1]
    assert w("GET", f"/tickets/{ids['run']}")["state"] == "running"  # advice changes nothing
    log = [e for e in w("GET", f"/cases/{c['id']}/events") if e["type"] == "ticket.consulted"]
    assert log[0]["data"] == {"question": "Which limit applies?"}

    tool_model.answers = [advice("As I said.")]
    me("consult", "Are you sure?")
    assert "The limit is 42 mA, from the plan." in seen(tool_model)  # it knows what it said before


@pytest.mark.parametrize(
    "bad, reason",
    [
        (("rework", "T-999", "x"), "finished earlier ticket"),
        (("take", "OTHER"), "no ticket"),
        (("take", "SELF"), "cannot be taken"),
        (("start", "nope"), "no active workflow"),
        (("install", "nope"), "no skill"),
        (("fetch", "A-999999"), "no artifact"),
        (("done", "SELF", "x"), "action"),
        (("fail", "", ""), "needs the words"),
    ],
)
def test_it_can_only_propose_what_would_work(case, tool_model, bad, reason):
    _, _, hidden = case([step("secret")])
    w, _, ids = case([step("a")])
    w("POST", "/claim", {})
    bad = tuple({"OTHER": hidden["secret"], "SELF": ids["a"]}.get(x, x) for x in bad)
    tool_model.answers = [advice("Try this", bad), advice("Never mind")]
    r = answer(w, "help", ids["a"])
    assert r["state"] == "done" and r["result"] == {"answer": "Never mind", "commands": []}
    assert reason in seen(tool_model)


def test_it_reads_with_the_rights_of_the_one_who_asks(case, tool_model, user):
    w1, c1, ids1 = case([step("s", instructions="TOPSECRET")], goal="TOPSECRET")
    got = w1("POST", "/claim", {})
    f = w1.api.put(f"/v1/tickets/{ids1['s']}/files/x.txt?lease={got['lease']}", content=b"TOPSECRET", headers=w1.headers).json()  # fmt: skip
    w2, _, _ = case([step("mine")])
    look = [("read_ticket", {"id": ids1["s"]}), ("read_case", {"id": c1["id"]}), ("read_file", {"id": f["id"]}), ("find_tickets", {"words": ""})]  # fmt: skip
    tool_model.answers = [look, advice("I see nothing.")]
    r = answer(w2, "What is in the other project?")
    assert "TOPSECRET" not in seen(tool_model) and "mine" in results(tool_model)[3]
    w1("GET", f"/consults/{r['id']}", status=404)  # and questions are private
    w1("POST", "/consults", {"text": "x", "ticket": w2("GET", "/tickets")[0]["id"]}, 404)
    user(scopes=["approve"])("POST", "/consults", {"text": "x"}, 403)


def test_finding_work_from_a_description(case, tool_model, user):
    w, _, ids = case(
        [step("bench", title="Run the nightly suite on the bench"), step("x", title="Write slides")]
    )
    name = "wf-" + w.name
    boss = user(scopes=["work", "approve"])
    boss.api.post("/v1/workflows", content=f"name: {name}\ndescription: Nightly suite\nsteps: [{{key: a, title: 'Test {{{{build}}}}'}}]\ninputs: [build]", headers=boss.headers)  # fmt: skip
    boss("POST", f"/workflows/{name}/1/review", {}, 201)
    user(scopes=["approve"])("POST", f"/workflows/{name}/1/decision", {"approve": True})
    tool_model.answers = [
        [("find_tickets", {"words": "nightly suite"}), ("find_workflows", {"words": "nightly suite"}), ("find_skills", {"words": "zzz"})],
        advice("That is it.", ("take", ids["bench"]), ("start", name)),
    ]  # fmt: skip
    r = answer(w, "something with the nightly tests")
    assert r["result"]["commands"] == [["take", ids["bench"]], ["start", name, "build=…"]]
    tickets, workflows, _ = results(tool_model)
    assert ids["bench"] in tickets and "slides" not in tickets and name in workflows


def test_a_thin_handoff_is_held_up_once_and_only_once(case, tool_model, batonlane):  # noqa: F811
    w, c, ids = case([step("plan", deliver="The limit"), step("run", "plan", instructions="Use the limit")])
    me = batonlane(w)
    me("next")
    tool_model.answers = [gaps("The limit is not mentioned.")]
    said = me("done", "--summary", "planned", code=1)
    assert "NOT finished" in said and "- The limit is not mentioned." in said
    asked = seen(tool_model)
    assert "Use the limit" in asked and "PROMISED TO THE NEXT STEP" in asked
    assert w("GET", f"/tickets/{ids['plan']}")["state"] == "running"
    assert "is now 'done'" in me(
        "done", "--summary", "planned"
    )  # the model has no answer left, and is not asked
    log = [e["data"]["text"] for e in w("GET", f"/cases/{c['id']}/events") if e["type"] == "ticket.checked"]
    assert log == ["The limit is not mentioned."]


def test_a_step_that_nobody_continues_is_not_checked(case, tool_model, batonlane, monkeypatch):  # noqa: F811
    w, _, _ = case([step("only")])
    me = batonlane(w)
    me("next")
    me("done", "--summary", "ok")
    w, _, _ = case([step("a"), step("b", "a")])
    me = batonlane(w)
    monkeypatch.setattr(config, "CHECK_HANDOFFS", False)
    me("next")
    me("done", "--summary", "ok")
    assert tool_model.asked == []


def test_the_relay_goes_on_when_the_model_does_not(case, tool_model, batonlane, monkeypatch):  # noqa: F811
    w, _, ids = case([step("a"), step("b", "a"), step("c", "b"), step("d", "c")])
    me = batonlane(w)
    me("next")
    tool_model.answers = [500]
    me("done", "--summary", "ok")
    me("next")
    tool_model.answers = [500]
    assert "No answer this time" in me("consult", "help", code=1)
    tool_model.answers = [(400, "tools is not supported")]
    me("done", "--summary", "ok")  # finds out that this model has no tools
    assert not agent.usable()
    me("next")
    assert "no language model that can call tools" in me("consult", "help", code=1)
    me("done", "--summary", "ok")
    monkeypatch.setattr(config, "LLM_URL", "")
    me("next")
    me("done", "--summary", "ok")
    assert w("GET", f"/tickets/{ids['d']}")["state"] == "done"


def test_only_the_holder_can_have_a_handoff_checked(case, tool_model, user):
    w, c, ids = case([step("a"), step("b", "a")])
    got = w("POST", "/claim", {})
    other = user(projects=[c["project"]])
    body = {"lease": got["lease"], "handoff": {"summary": "x"}}
    other("POST", f"/tickets/{ids['a']}/check", body, 403)
    body["lease"] = "00000000-0000-0000-0000-000000000000"
    w("POST", f"/tickets/{ids['a']}/check", body, 409)


def test_a_slow_answer_is_fetched_later_and_nobody_floods_the_model(tool_model, user):
    w = user()

    def slow(_):
        time.sleep(1.5)
        return advice("Here it is.")

    tool_model.answers = [slow] * 3
    first = [w("POST", "/consults", {"text": "x"}, 201)["id"] for _ in range(3)]
    w("POST", "/consults", {"text": "x"}, 409)
    assert w("GET", f"/consults/{first[0]}")["state"] == "thinking"
    for q in first:
        assert w("GET", f"/consults/{q}?wait=20")["result"]["answer"] == "Here it is."


def test_it_does_not_propose_a_step_that_is_for_others(case, tool_model):
    w, _, ids = case([step("a"), step("b", assignee="bob, eva")])
    tool_model.answers = [advice("Take it", ("take", ids["b"])), advice("Never mind")]
    assert answer(w, "What now?", ids["a"])["result"]["commands"] == []
    assert "assigned to bob or eva" in seen(tool_model)
