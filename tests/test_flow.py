import json
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from batonlane_server import db, service

DONE = {"summary": "ok"}


def step(key, *needs, **kw):
    return {"key": key, "title": key, "needs": list(needs), **kw}


def finish(w, got, status=200):
    return w("POST", f"/tickets/{got['ticket']['id']}/done", {"lease": got["lease"], "handoff": DONE}, status)


def states(w, cid):
    return {t["key"]: t["state"] for t in w("GET", f"/cases/{cid}")["tickets"] if t["state"] != "superseded"}


def test_relay_carries_handoff_and_closes_case(case):
    w, c, ids = case([step("a"), step("b", "a")])
    assert states(w, c["id"]) == {"a": "ready", "b": "blocked"}
    got = w("POST", "/claim", {})
    w("POST", f"/tickets/{ids['a']}/done", {"lease": got["lease"], "handoff": {"summary": "made 42 tests"}})
    got = w("POST", "/claim", {})
    assert got["ticket"]["id"] == ids["b"]
    assert got["context"]["tickets"][0]["handoff"]["summary"] == "made 42 tests"
    finish(w, got)
    assert w("GET", f"/cases/{c['id']}")["state"] == "done"
    assert w("POST", "/claim", {}, 204) is None


def test_parallel_claims_never_share_a_ticket(case):
    w, _, ids = case([step(f"s{i}") for i in range(30)])
    with ThreadPoolExecutor(20) as ex:
        got = list(ex.map(lambda _: w.api.post("/v1/claim", json={}, headers=w.headers), range(50)))
    taken = [r.json()["ticket"]["id"] for r in got if r.status_code == 200]
    assert sorted(taken) == sorted(ids.values())


def test_parallel_finish_unblocks_join(case):
    for _ in range(15):
        w, c, _ = case([step("a"), step("b"), step("c", "a", "b")])
        got = [w("POST", "/claim", {}) for _ in range(2)]
        gate = threading.Barrier(2)

        def go(g, w=w, gate=gate):
            gate.wait()
            finish(w, g)

        with ThreadPoolExecutor(2) as ex:
            list(ex.map(go, got))
        assert states(w, c["id"])["c"] == "ready"


def test_resource_capacity_holds_under_load(case, admin):
    admin("PUT", "/resources/bench?capacity=2")
    w, _, _ = case([step(f"s{i}", resources=["bench"]) for i in range(10)])
    with ThreadPoolExecutor(10) as ex:
        got = list(ex.map(lambda _: w.api.post("/v1/claim", json={}, headers=w.headers), range(10)))
    held = [r.json() for r in got if r.status_code == 200]
    assert len(held) == 2
    finish(w, held[0])
    assert w("POST", "/claim", {})["ticket"]["resources"] == ["bench"]


def expire(tid):
    with db.tx() as c:
        c.execute(
            "UPDATE tickets SET lease_expires_at=now()-interval '1s', max_attempts=2 WHERE id=%s", (tid,)
        )
    service.expire_leases()
    with db.tx() as c:
        c.execute("UPDATE tickets SET not_before=now() WHERE id=%s", (tid,))


def test_expired_lease_requeues_and_fences_the_old_worker(case):
    w, c, ids = case([step("a")])
    old = w("POST", "/claim", {})
    expire(ids["a"])
    new = w("POST", "/claim", {})
    assert "no longer hold" in finish(w, old, 409)["detail"]
    expire(ids["a"])
    assert states(w, c["id"]) == {"a": "failed"}  # second of two attempts
    finish(w, new, 409)


def test_done_can_be_repeated_after_a_lost_answer(case):
    w, _, _ = case([step("a")])
    got = w("POST", "/claim", {})
    assert finish(w, got) == finish(w, got) == {"state": "done"}


def test_gates_need_the_approve_scope(case, user):
    w, c, ids = case([step("a", gate={"before": True, "after": True})])
    boss = user(scopes=["approve"])
    path = f"/tickets/{ids['a']}/decision"
    w("POST", "/claim", {}, 204)
    w("POST", path, {"approve": True}, 403)
    boss("POST", path, {"approve": True})
    assert finish(w, w("POST", "/claim", {})) == {"state": "review"}
    boss("POST", path, {"approve": False, "comment": "add logs"})
    got = w("POST", "/claim", {})
    assert got["ticket"]["feedback"] == "add logs"
    finish(w, got)
    boss("POST", path, {"approve": True})
    assert w("GET", f"/cases/{c['id']}")["state"] == "done"


def test_question_parks_and_answer_resumes(case, user):
    w, _, ids = case([step("a")])
    got = w("POST", "/claim", {})
    w("POST", f"/tickets/{ids['a']}/ask", {"lease": got["lease"], "text": "which build?"})
    w("POST", "/claim", {}, 204)
    user(scopes=["approve"])("POST", f"/tickets/{ids['a']}/answer", {"text": "B7"})
    got = w("POST", "/claim", {})
    assert got["ticket"]["questions"][0]["answer"] == "B7" and got["ticket"]["attempts"] == 1


def test_rework_copies_path_and_repoints_later_work(case):
    w, c, ids = case([step("plan"), step("side", "plan"), step("cases", "plan"), step("run", "cases"),
                      step("report", "run", "side")])  # fmt: skip
    for _ in range(3):
        finish(w, w("POST", "/claim", {}))
    got = w("POST", "/claim", {})
    assert got["ticket"]["id"] == ids["run"]
    r = w(
        "POST",
        f"/tickets/{ids['run']}/rework",
        {"lease": got["lease"], "target": ids["cases"], "text": "bad"},
    )
    assert len(r["new_tickets"]) == 2
    assert states(w, c["id"]) == {
        "plan": "done",
        "side": "done",
        "cases": "ready",
        "run": "blocked",
        "report": "blocked",
    }
    for key in ("cases", "run", "report"):
        got = w("POST", "/claim", {})
        assert got["ticket"]["key"] == key
        if key == "cases":
            assert (
                got["ticket"]["previous"]["handoff"]["summary"] == "ok" and "bad" in got["ticket"]["feedback"]
            )
        finish(w, got)
    assert w("GET", f"/cases/{c['id']}")["state"] == "done"


def test_release_to_person_and_capabilities(case, user):
    w, c, ids = case([step("a", requires=["lab"])])
    bob = user(projects=[c["project"]])
    w("POST", "/claim", {}, 204)
    got = w("POST", "/claim", {"capabilities": ["lab", "x"]})
    w("POST", f"/tickets/{ids['a']}/release", {"lease": got["lease"], "text": "yours", "to": bob.name})
    assert "assigned to" in w("POST", f"/tickets/{ids['a']}/claim", {}, 409)["detail"]
    assert bob("POST", f"/tickets/{ids['a']}/claim", {})["ticket"]["notes"][0]["text"] == "yours"


def test_takeover_moves_only_your_own_lease(case, user):
    w, c, ids = case([step("a")])
    old = w("POST", "/claim", {})
    path = f"/tickets/{ids['a']}/claim"
    user(projects=[c["project"]])("POST", path, {"takeover": True}, 409)
    w("POST", path, {}, 409)
    new = w("POST", path, {"takeover": True})
    assert new["ticket"]["attempts"] == 1
    finish(w, old, 409)
    finish(w, new)


def test_projects_are_hidden_from_other_tokens(case, user):
    _, c, ids = case([step("a")])
    other = user(projects=["elsewhere"])
    other("GET", f"/cases/{c['id']}", status=404)
    other("POST", f"/tickets/{ids['a']}/claim", {}, 404)
    other("POST", "/claim", {}, 204)


def test_schedule_fires_once(user, api, admin):
    boss = user(scopes=["work", "approve"], projects=["nightly"])
    src = "name: nightly\nsteps:\n  - {key: a, title: 'Run {{build}}'}\n"
    r = api.post("/v1/workflows", content=src, headers=boss.headers).json()
    admin("POST", f"/workflows/nightly/{r['version']}/activate")
    boss("PUT", "/schedules/n1", {"cron": "0 2 * * *", "timezone": "Asia/Taipei", "workflow": "nightly",
                                  "project": "nightly", "title": "Nightly", "inputs": {"build": "B7"}})  # fmt: skip
    with db.tx() as c:
        c.execute("UPDATE schedules SET next_run_at='2020-01-01Z'")
    with ThreadPoolExecutor(4) as ex:  # like four replicas ticking at once
        list(ex.map(lambda _: service.run_schedules(), range(4)))
    cases = boss("GET", "/cases")
    assert len(cases) == 1
    assert boss("GET", f"/cases/{cases[0]['id']}")["tickets"][0]["title"] == "Run B7"


def test_bad_steps_and_event_log(case, admin):
    w, c, _ = case([step("a")])
    bad = {"project": c["project"], "title": "t", "steps": [step("a", "b"), step("b", "a")]}
    assert "cycle" in w("POST", "/cases", bad, 422)["detail"]
    with pytest.raises(Exception, match="append-only"), db.tx() as cx:
        cx.execute("DELETE FROM events")


def test_throughput(case):
    """Not a benchmark, only a guard against the claim lock becoming slow."""
    import time

    w, _, _ = case([step(f"s{i}") for i in range(200)])
    me = service.Actor(w.name, {"work"}, ["*"])
    t = time.time()
    with ThreadPoolExecutor(16) as ex:
        list(ex.map(lambda _: service.claim(me, capabilities=[], ttl=60), range(200)))
    print("claims/s", 200 / (time.time() - t))


def test_what_cannot_be_stored_is_refused_in_words(case, admin, api):
    """Logs from devices contain NULs. The sender has to hear why, and not get an error of the server."""
    w, c, ids = case([step("a")])
    got = w("POST", "/claim", {"case": c["id"]})
    for text in ("a\x00b", "half a character: \ud83d"):
        body = json.dumps({"lease": got["lease"], "text": text})
        r = api.post(f"/v1/tickets/{ids['a']}/note", content=body, headers=w.headers)
        assert r.status_code == 422 and "detail" in r.json(), r.text
    assert api.get("/v1/tickets/%00", headers=w.headers).status_code == 422
    admin("POST", "/workflows/x/99999999999999999999/activate", status=404)
    for source in ("name: 2026-13-45", "[" * 5000):
        r = api.post("/v1/workflows", content=source, headers=w.headers)
        assert r.status_code == 422, r.text
    w("POST", f"/tickets/{ids['a']}/note", {"lease": got["lease"], "text": "still held"})
