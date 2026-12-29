"""The queue of work for the model, kept in the database, so that it outlives a server and any server can take it.

A job names a row (an interview, a question) and says nothing else: whoever takes it reads that row again. Taking a job
gives a ticket, `claim`. A server says every few seconds that it is still alive. When it stops saying so, another server
takes the job under a new claim, and `finish` refuses whatever the first one still brings.

A person gets a limited number of places at the same time. Whoever has none of theirs in use goes first. Places are
counted per lane, so that long steps on the web page do not hold up short questions.
"""

import logging
import threading
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from . import config, db

log = logging.getLogger("batonlane")
LOCK_WORK = 710_004
MAX_TRIES = 3  # a job that was alone with three servers when they died is not given to a fourth


@dataclass
class Job:
    id: int
    kind: str
    ref: str
    owner: str
    claim: str


# kind: (what does the work, what says that it will not be done, its lane). Filled in by the modules that use the queue.
_kinds: dict[str, tuple[Callable[[Job], None], Callable[[object, Job], None], str]] = {}
_wake = threading.Event()
_guard = threading.Lock()
_mine: dict[str, str] = {}  # the claims this server works on, and their lanes
_closing = False


def kind(
    name: str, do: Callable[[Job], None], give_up: Callable[[object, Job], None], lane: str = "talk"
) -> None:
    """`do(job)` works, and ends with `finish`. `give_up(c, job)` leaves a message for the person instead."""
    _kinds[name] = do, give_up, lane


def _places() -> dict[str, int]:
    """Lane: how many jobs of it one server does at the same time."""
    return {"talk": config.LLM_CONCURRENCY, "run": config.RUN_CONCURRENCY, "follow": 8}


def _lane(name: str) -> list[str]:
    return [k for k, v in _kinds.items() if v[2] == name]


def add(c, kind: str, ref: str, owner: str, within: float | None = None) -> None:
    """Queue a job in the transaction that made it necessary. `within`: seconds after which nobody needs it any more."""
    c.execute(
        """INSERT INTO jobs(kind, ref, owner, start_before)
           VALUES (%s,%s,%s, now() + make_interval(secs => %s::float))""",
        (kind, ref, owner, within),
    )


def wake() -> None:
    """Call it after the transaction with `add`, so that this server looks at once."""
    _wake.set()


def finish(c, job: Job) -> bool:
    """End a job in the transaction that saves its result. False: it is someone else's by now, so save nothing."""
    return bool(c.execute("DELETE FROM jobs WHERE id=%s AND claim=%s", (job.id, job.claim)).rowcount)


def mine(c, job: Job) -> bool:
    """Whether the job is still this server's. If so, it stays so until the end of the transaction."""
    sql = "SELECT 1 FROM jobs WHERE id=%s AND claim=%s FOR UPDATE"
    return bool(c.execute(sql, (job.id, job.claim)).fetchone())


def drop(c, kind: str, ref: str) -> None:
    """Forget the job of a row that is gone."""
    c.execute("DELETE FROM jobs WHERE kind=%s AND ref=%s", (kind, ref))


def ahead(c, kind: str, ref: str) -> int | None:
    """How many jobs wait in front of this one. None if it is being worked on, or does not exist."""
    row = c.execute(
        """SELECT (SELECT count(*) FROM jobs x WHERE x.claim IS NULL AND x.id < j.id AND x.kind = ANY(%s))::int AS n
           FROM jobs j WHERE kind=%s AND ref=%s AND claim IS NULL""",
        (_lane(_kinds[kind][2]), kind, ref),
    ).fetchone()
    return row and row["n"]


# --- the server's side ---


def _take(lane: str = "talk") -> Job | None:
    """The next job of a lane for this server, together with those that nobody can or should do any more."""
    claim = str(uuid.uuid4())
    with db.tx() as c:
        # Or two servers miscount a person's places.
        c.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_WORK,))
        late = c.execute(
            """DELETE FROM jobs WHERE (claim IS NULL AND start_before < now()) OR (alive_until < now() AND tries >= %s)
               RETURNING id, kind, ref, owner""",
            (MAX_TRIES,),
        ).fetchall()
        for j in late:
            if j["kind"] in _kinds:
                log.warning("%s %s was given up", j["kind"], j["ref"])
                _kinds[j["kind"]][1](c, Job(**j, claim=""))
        row = c.execute(
            """WITH busy AS (SELECT owner, count(*) AS n FROM jobs WHERE alive_until >= now() AND kind = ANY(%(kinds)s)
                              GROUP BY owner)
               UPDATE jobs SET claim=%(claim)s, tries=tries+1, alive_until=now()+make_interval(secs => %(alive)s) WHERE id = (
                 SELECT j.id FROM jobs j LEFT JOIN busy USING (owner)
                 WHERE (j.claim IS NULL OR j.alive_until < now()) AND coalesce(busy.n, 0) < %(most)s
                   AND j.kind = ANY(%(kinds)s)
                 ORDER BY coalesce(busy.n, 0), j.id LIMIT 1)
               RETURNING id, kind, ref, owner, claim::text""",
            {
                "claim": claim,
                "alive": config.ALIVE_SECONDS,
                "most": config.LLM_PER_PERSON,
                "kinds": _lane(lane),
            },
        ).fetchone()
    return Job(**row) if row else None


def _do(job: Job) -> None:
    try:
        _kinds[job.kind][0](job)
    except Exception:
        # The job stays, and is taken again when its time is over. That is right when the database was away, and
        # MAX_TRIES ends it otherwise.
        log.exception("%s %s did not end", job.kind, job.ref)
    finally:
        with _guard:
            _mine.pop(job.claim, None)
        _wake.set()


def _free(lane: str) -> bool:
    with _guard:
        return list(_mine.values()).count(lane) < _places()[lane] and not _closing


def dispatch_forever(stop: threading.Event) -> None:
    global _closing
    _closing = False
    pool = ThreadPoolExecutor(sum(_places().values()), thread_name_prefix="model")
    while not stop.is_set():
        try:
            for lane in _places():
                while _free(lane) and (job := _take(lane)):
                    with _guard:
                        if _closing:  # too late for `close` to see it
                            break
                        _mine[job.claim] = lane
                    pool.submit(_do, job)
        except Exception:
            log.exception("taking work from the queue failed")
        _wake.wait(config.QUEUE_SECONDS)
        _wake.clear()
    pool.shutdown(wait=False, cancel_futures=True)


def stay_alive(stop: threading.Event) -> None:
    """On its own, because the others may wait for the model or for a lock."""
    while not stop.wait(config.ALIVE_SECONDS / 3):
        with _guard:
            mine = list(_mine)
        try:
            with db.tx() as c:
                c.execute(
                    "UPDATE jobs SET alive_until=now()+make_interval(secs => %s) WHERE claim = ANY(%s::uuid[])",
                    (config.ALIVE_SECONDS, mine),
                )
        except Exception:
            log.exception("could not say that this server is alive")


def close() -> None:
    """The server is about to stop: hand its jobs to the others now. What it still finishes is refused."""
    global _closing
    with _guard:
        _closing = True
        mine = list(_mine)
    _wake.set()
    with db.tx() as c:
        c.execute(
            "UPDATE jobs SET claim=NULL, alive_until=NULL, tries=tries-1 WHERE claim = ANY(%s::uuid[])",
            (mine,),
        )


def metrics() -> list[str]:
    with db.tx() as c:
        r = c.execute(
            """SELECT count(*) FILTER (WHERE claim IS NULL) AS waiting, count(*) FILTER (WHERE alive_until >= now()) AS working,
                 coalesce(extract(epoch FROM now() - min(created_at) FILTER (WHERE claim IS NULL)), 0)::float AS oldest FROM jobs"""
        ).fetchone()
    return [
        "# TYPE batonlane_model_jobs gauge",
        f'batonlane_model_jobs{{state="waiting"}} {r["waiting"]}',
        f'batonlane_model_jobs{{state="working"}} {r["working"]}',
        "# TYPE batonlane_oldest_model_job_seconds gauge",
        f"batonlane_oldest_model_job_seconds {r['oldest']}",
    ]
