"""Long work in other systems: ask from time to time how it goes, and wake the agent when it is over.

A test that runs for hours must not keep a model busy, nor the person at the page. The connection says which tool starts
such work and which one tells its state (`jobs`). The server asks, in the name of the person, and the model
hears about it only at the end. The step stays taken all the while, because equipment is counted by the steps that run.
"""

import asyncio
import logging

from psycopg.types.json import Jsonb

from . import accounts, config, connections, db, runs, service, work
from .errors import BatonlaneError
from .service import Actor

log = logging.getLogger("batonlane")
MISSES = 10  # questions in a row without an answer, before the agent is told
LONG = 8000  # characters of the last answer that the agent gets


def look() -> None:
    """Queue the questions that are due. Only for steps that are held from the page: others rest until it comes back."""
    with db.tx() as c:
        due = c.execute(
            """SELECT j.n, r.owner FROM run_jobs j JOIN runs r ON r.id=j.run_id JOIN tickets t ON t.id=r.ticket_id
               WHERE j.state='open' AND j.next_at < now() AND t.state='running' AND t.lease_id=r.lease_id
                 AND NOT EXISTS (SELECT 1 FROM jobs WHERE kind='follow' AND ref=j.n::text)
               ORDER BY j.next_at LIMIT 200 FOR UPDATE OF j SKIP LOCKED"""
        ).fetchall()
        for x in due:
            c.execute("UPDATE run_jobs SET next_at=now()+interval '1 minute' WHERE n=%s", (x["n"],))
            work.add(c, "follow", str(x["n"]), x["owner"])
    if due:
        work.wake()


async def _ask(x: dict, run: dict, how: connections.LongJob) -> str:
    known = connections.all_()[x["connection"]]
    async with connections.toolset(known, run["owner"], run["ticket_id"]) as there:
        answer = await there.direct_call_tool(how.status, {how.argument or how.id: x["job"]})
    return runs._text(answer).replace("\x00", "")


def _work(job: work.Job) -> None:
    with db.tx() as c:
        x = c.execute(
            "SELECT *, until < now() AS late FROM run_jobs WHERE n=%s AND state='open'", (job.ref,)
        ).fetchone()
        run = x and c.execute("SELECT * FROM runs WHERE id=%s", (x["run_id"],)).fetchone()
        if not run or not runs._still_here(c, run):
            work.finish(c, job)
            return
    status, over, every, misses = x["status"], None, 60, x["misses"]
    web = Actor(run["owner"], {"work"}, run["projects"], runs.PLATFORM)
    try:
        if "work" not in accounts.still(run["owner"])[0]:
            raise BatonlaneError("the account may not work at the moment")
        known = connections.all_().get(x["connection"])
        how = known and known.jobs.get(x["tool"])
        if not how:
            raise BatonlaneError("the connection no longer says how to follow this")
        every = how.every
        status = asyncio.run(asyncio.wait_for(_ask(x, run, how), min(config.CALL_SECONDS, 60)))
        misses = 0
        if runs.value(status, how.field) in how.done:
            over = "finished"
    except Exception as e:  # noqa: BLE001  the other system may be down for a while
        misses += 1
        log.warning("%s %s of run %s: %r", x["connection"], x["job"], run["id"], e)
    over = over or ("unreachable" if misses >= MISSES else "late" if x["late"] else None)
    with db.tx() as c:
        if not work.finish(c, job):
            return
        try:
            service._held(c, web, run["ticket_id"], str(run["lease_id"]))  # which also renews it
        except BatonlaneError:
            return
        c.execute(
            """UPDATE run_jobs SET state=%s, status=%s, misses=%s, asked_at=now(), next_at=now()+make_interval(secs => %s)
               WHERE n=%s""",
            (over or "open", status[: runs.MAX_RESULT], misses, every * min(2**misses, 30), x["n"]),
        )
        if over:
            _tell(c, run["id"], x, over, status)
    if over:
        work.wake()


def _tell(c, run_id: str, x: dict, over: str, status: str) -> None:
    """The agent goes on with the news, now or when it has the word again."""
    what = {
        "finished": "is over",
        "late": "is still not over, and Batonlane stops waiting for it",
        "unreachable": "cannot be followed any more, because its system does not answer",
    }[over]
    text = f"(From Batonlane, not from the person.) {x['connection']}: {x['job']}, started with {x['tool']}, {what}. "
    text += f"The last answer about it:\n{status[:LONG] or '(none)'}"
    said = runs._said(
        "",
        "batonlane",
        job={
            "id": x["job"],
            "connection": x["connection"],
            "system": connections.words(x["connection"], x["tool"])["system"],
            "over": over,
        },
    )
    run = c.execute("SELECT * FROM runs WHERE id=%s FOR UPDATE", (run_id,)).fetchone()
    if run["state"] == "asking":
        runs._think_on(
            c,
            run_id,
            run["owner"],
            [*runs._closed(c, run_id, runs._history(run)), runs._prompt(text)],
            [said],
        )
    else:  # it works, or the person has something to decide first
        c.execute(
            "UPDATE runs SET queued=queued || %s::text, messages=messages || %s, updated_at=now() WHERE id=%s",
            (text, Jsonb([said]), run_id),
        )


def _lost(c, job: work.Job) -> None:
    pass  # `look` asks again


work.kind("follow", _work, _lost, lane="follow")
