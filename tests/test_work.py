"""The queue of work for the model: limits per person, servers that die, and answers that come too late."""

import os
import signal
import subprocess
import sys
import threading
import time
import uuid

import httpx
import psycopg
import pytest
from batonlane_server import config, db, work

from .conftest import ADMIN_DSN, free_port
from .test_builder import finished, folder  # noqa: F401
from .test_interviewer import reply


@pytest.fixture
def quiet(api, monkeypatch):
    """The queue without this process's own dispatcher, and a kind of work that only this test knows."""
    monkeypatch.setattr(work, "_free", lambda _: False)
    time.sleep(0.1)  # a look at the queue that has already begun
    given_up = []
    monkeypatch.setattr(work, "_kinds", {"test": (None, lambda c, job: given_up.append(job.ref), "talk")})
    yield given_up
    with db.tx() as c:
        c.execute("DELETE FROM jobs WHERE kind='test'")


def add(owner, *refs, within=None):
    with db.tx() as c:
        for r in refs:
            work.add(c, "test", r, owner, within)


def sql(text, *args):
    with db.tx() as c:
        c.execute(text, args)


def finish(job):
    with db.tx() as c:
        return work.finish(c, job)


def test_a_person_with_much_work_does_not_hold_up_the_others(quiet):
    add("ann", "a1", "a2", "a3", "a4")
    add("bob", "b1")
    with db.tx() as c:
        assert [work.ahead(c, "test", r) for r in ("a1", "b1", "none")] == [0, 4, None]
    first, second, third = work._take(), work._take(), work._take()
    assert [first.ref, second.ref, third.ref] == ["a1", "b1", "a2"]
    assert work._take() is None  # Ann has her two places
    with db.tx() as c:
        assert work.ahead(c, "test", "a1") is None
    assert finish(first) and work._take().ref == "a3"


def test_two_servers_never_give_a_person_more_places(quiet):
    add("ann", *[f"a{i}" for i in range(10)])
    got = []
    threads = [threading.Thread(target=lambda: got.append(work._take())) for _ in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len({j.ref for j in got if j}) == len([j for j in got if j]) == config.LLM_PER_PERSON


def test_the_work_of_a_dead_server_goes_on_and_its_late_answer_is_refused(quiet):
    add("ann", "a")
    dead = work._take()
    assert work._take() is None
    sql("UPDATE jobs SET alive_until=now()-interval '1 second' WHERE ref='a'")
    again = work._take()
    assert again.ref == "a" and again.claim != dead.claim
    assert not finish(dead)
    assert finish(again) and not finish(again)


def test_work_that_nobody_survives_is_given_up(quiet):
    add("ann", "a")
    for _ in range(work.MAX_TRIES):
        assert work._take().ref == "a"
        sql("UPDATE jobs SET alive_until=now()-interval '1 second' WHERE ref='a'")
    assert work._take() is None and quiet == ["a"]


def test_work_that_nobody_needs_any_more_is_not_begun(quiet):
    add("ann", "a", within=300)
    sql("UPDATE jobs SET start_before=now()-interval '1 second' WHERE ref='a'")
    assert work._take() is None and quiet == ["a"]


def test_an_interview_and_a_question_say_when_they_are_given_up(folder, user, tool_model, monkeypatch):  # noqa: F811
    monkeypatch.setattr(work, "_free", lambda _: False)
    time.sleep(0.1)
    w = user()
    did = w("POST", "/designs", {}, 201)["id"]
    shown = w("POST", f"/designs/{did}/say", {"text": "hi"})
    assert shown["thinking"] and shown["ahead"] == 0
    w("POST", f"/designs/{did}/say", {"text": "again"}, 409)
    q = w("POST", "/consults", {"text": "x"}, 201)["id"]
    sql("UPDATE jobs SET start_before=now()-interval '1 second' WHERE owner=%s", w.name)
    work._take()
    shown = w("GET", f"/designs/{did}")
    assert not shown["thinking"] and shown["messages"][-1]["error"]
    r = w("GET", f"/consults/{q}")
    assert r["state"] == "failed" and "Ask again" in r["result"]["error"]
    monkeypatch.undo()
    # And a draft that is deleted takes its job along.
    did = w("POST", "/designs", {}, 201)["id"]
    with db.tx() as c:
        work.add(c, "interview", did, w.name)
    w("DELETE", f"/designs/{did}", status=200)
    with db.tx() as c:
        assert not c.execute("SELECT 1 FROM jobs WHERE ref=%s", (did,)).fetchone()


def test_the_queue_can_be_watched(api):
    text = api.get("/metrics").text
    assert 'batonlane_model_jobs{state="waiting"}' in text and "batonlane_oldest_model_job_seconds" in text


# --- real servers ---


@pytest.fixture
def servers(model):
    """start() gives a new server process on one common, fresh database."""
    name = "batonlane_test_" + uuid.uuid4().hex[:8]
    with psycopg.connect(ADMIN_DSN, autocommit=True) as c:
        c.execute(f"CREATE DATABASE {name}")
    running = []

    def start(**more):
        port = free_port()
        env = {
            **os.environ,
            "BATONLANE_DATABASE_URL": ADMIN_DSN.rsplit("/", 1)[0] + "/" + name,
            "BATONLANE_LLM_URL": config.LLM_URL,
            "BATONLANE_LLM_MODEL": "fake",
            "BATONLANE_ALIVE_SECONDS": "2",
            "NO_PROXY": "127.0.0.1",
            **more,
        }
        p = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "batonlane_server.main:app", "--port", str(port), "--log-level", "warning"],
            env=env,
        )  # fmt: skip
        running.append(p)
        web = httpx.Client(
            base_url=f"http://127.0.0.1:{port}",
            headers={"Authorization": "Bearer admin-token"},
            trust_env=False,
            timeout=30,
        )
        for _ in range(150):
            try:
                if web.get("/readyz").status_code == 200:
                    return p, web
            except httpx.HTTPError:
                pass
            assert p.poll() is None, "the server did not start"
            time.sleep(0.1)
        raise AssertionError("the server did not start")

    start.dsn = ADMIN_DSN.rsplit("/", 1)[0] + "/" + name
    yield start
    for p in running:
        p.kill()
        p.wait(10)
    with psycopg.connect(ADMIN_DSN, autocommit=True) as c:
        c.execute(f"DROP DATABASE {name} WITH (FORCE)")


@pytest.mark.parametrize("how", [signal.SIGKILL, signal.SIGTERM])
def test_an_interview_survives_the_server_that_worked_on_it(servers, model, how):
    asked, hold = threading.Event(), threading.Event()

    def never(_):
        asked.set()
        hold.wait(30)
        return 500

    model.answers = [never, reply("Still here.")]
    first, web = servers()
    token = web.post("/v1/tokens", json={"principal": "ann", "scopes": ["work"], "projects": ["*"]}).json()["token"]  # fmt: skip
    ann = {"Authorization": f"Bearer {token}"}
    did = web.post("/v1/designs", json={}, headers=ann).json()["id"]
    assert web.post(f"/v1/designs/{did}/say", json={"text": "hi"}, headers=ann).json()["thinking"]
    assert asked.wait(15)
    _, other = servers()
    first.send_signal(how)
    began = time.monotonic()
    while (shown := other.get(f"/v1/designs/{did}", headers=ann).json())["thinking"]:
        assert time.monotonic() - began < 15
        time.sleep(0.1)
    hold.set()
    assert shown["messages"][-1]["text"] == "Still here." and len(model.asked) == 2
