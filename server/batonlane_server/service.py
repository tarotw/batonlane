"""Every state change in Batonlane happens here.

Locking rules, which the correctness of the scheduler depends on:

* A change inside a case first locks the case row (`_lock_case`), so two tickets that finish at the
  same moment cannot both miss that they were the last thing a third ticket was waiting for.
* That lock is NO KEY UPDATE, so it does not block the foreign key check that a claim's event does.
* Claims are serialised by one advisory lock, so a resource's capacity is never exceeded.
* A running ticket is changed only by the holder of its current lease. A new claim makes a new lease,
  so a worker that comes back late gets a Conflict instead of overwriting newer work.
"""

import hashlib
import re
import secrets
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from urllib.parse import unquote
from zoneinfo import ZoneInfo

from croniter import croniter
from psycopg.types.json import Jsonb

from . import asks, config, db, workflow
from .asks import Ask
from .errors import Conflict, Forbidden, Invalid, NotFound
from .workflow import Step

SCOPES = {"work", "approve", "admin"}
FINISHED = ("done", "skipped")  # states that satisfy a dependency
CLOSED = ("done", "skipped", "superseded", "cancelled")
TICKET_COLUMNS = """id, case_id, key, title, instructions, state, requires, resources, priority, gate_before,
  gate_after, assignee, feedback, supersedes, attempts, max_attempts, not_before, lease_owner, lease_platform,
  lease_expires_at, handoff, worked_by, created_at, updated_at, skill, by, deliver, outputs,
  reviewer, approvers, reviewers, judged, candidates, results, result, only_if_step, only_if_results, unused, routes,
  skill_version, asks, answers"""
# Fields of a step that only a person can fill in, and that are still empty.
UNFILLED = """EXISTS (SELECT 1 FROM jsonb_array_elements(t.asks) a
  WHERE (a->>'required')::boolean AND NOT t.answers ? (a->>'name'))"""
# Whose workflow `w` is: whoever wrote its first version.
OWNER = """coalesce((SELECT owner FROM workflow_shelf o WHERE o.name=w.name),
  (SELECT created_by FROM workflows o WHERE o.name=w.name ORDER BY version LIMIT 1))"""
# Which versions `w` a person may read: those that are or were open, their own, and those that wait for a review.
READABLE = """(w.state <> 'draft' OR w.created_by=%(me)s OR EXISTS (SELECT 1 FROM workflow_reviews r
  WHERE r.workflow=w.name AND r.version=w.version AND r.closed_at IS NULL))"""
# Since when a ticket has been waiting for a person. A deferred one starts to wait when its time has come.
SINCE = "greatest(t.updated_at, t.not_before)"


@dataclass
class Actor:
    name: str
    scopes: set[str]
    projects: list[str] = field(default_factory=lambda: ["*"])
    platform: str | None = None
    human: bool = False  # signed in through a browser, so not an agent holding someone's token

    def need(self, scope: str) -> None:
        if scope not in self.scopes and "admin" not in self.scopes:
            raise Forbidden(f"this token does not have the '{scope}' scope")

    def sees(self, project: str, trial_of: str | None = None) -> bool:
        """A trial belongs to one person, whatever project it is in."""
        return ("*" in self.projects or project in self.projects) and (
            trial_of in (None, self.name) or self is SYSTEM
        )


SYSTEM = Actor("batonlane-scheduler", {"admin"})


# Which text of a skill this is. The client works out the same value for the copy on its own machine.
SKILL_VERSION = "left(encode(sha256(convert_to(body, 'UTF8')), 'hex'), 12)"


# --- tokens ---------------------------------------------------------------------------------------


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def authenticate(token: str, platform: str | None) -> Actor | None:
    if config.ADMIN_TOKEN and secrets.compare_digest(token.encode(), config.ADMIN_TOKEN.encode()):
        return Actor("admin", {"admin"}, platform=platform)
    with db.tx() as c:
        row = c.execute(
            """SELECT principal, scopes, projects, kind FROM tokens
               WHERE token_hash=%s AND revoked_at IS NULL AND (expires_at IS NULL OR expires_at > now())""",
            (_hash(token),),
        ).fetchone()
    if not row:
        return None
    human = row["kind"] == "session"
    return Actor(row["principal"], set(row["scopes"]), row["projects"], platform, human)


def create_token(actor: Actor, principal: str, scopes: list[str], projects: list[str], label: str) -> dict:
    actor.need("admin")
    if not scopes or not set(scopes) <= SCOPES:
        raise Invalid(f"scopes must be some of: {', '.join(sorted(SCOPES))}")
    token = "batonlane_" + secrets.token_urlsafe(32)
    with db.tx() as c:
        c.execute(
            "INSERT INTO tokens(token_hash, principal, label, scopes, projects) VALUES (%s,%s,%s,%s,%s)",
            (_hash(token), principal, label, scopes, projects),
        )
        _event(
            c, None, None, "token.created", actor, {"principal": principal, "scopes": scopes, "label": label}
        )
    return {"token": token, "principal": principal, "scopes": scopes, "projects": projects}


def revoke_tokens(actor: Actor, principal: str) -> int:
    actor.need("admin")
    with db.tx() as c:
        n = c.execute(
            "UPDATE tokens SET revoked_at=now() WHERE principal=%s AND revoked_at IS NULL", (principal,)
        ).rowcount
        _event(c, None, None, "token.revoked", actor, {"principal": principal, "count": n})
    return n


# --- helpers --------------------------------------------------------------------------------------


def _event(c, case_id, ticket_id, type_: str, actor: Actor, data: dict | None = None) -> None:
    c.execute(
        "INSERT INTO events(case_id, ticket_id, type, actor, platform, data) VALUES (%s,%s,%s,%s,%s,%s)",
        (case_id, ticket_id, type_, actor.name, actor.platform, Jsonb(data or {})),
    )


def _notify(c, kind: str, t: dict, text: str) -> None:
    """Queue a message for people. Only when a webhook is set, so the table cannot grow unread."""
    if config.WEBHOOK_URL:
        link = f"{config.PUBLIC_URL}/#/cases/{t['case_id']}" if config.PUBLIC_URL else None
        at_gate = kind in ("approval", "review") or t.get("state") in ("approval", "review")
        body = {
            "kind": kind,
            "case": t["case_id"],
            "ticket": t["id"],
            "title": t["title"],
            "text": text,
            "to": _account(t.get("reviewer")) if at_gate else t.get("assignee"),
            "url": link,
        }
        c.execute("INSERT INTO outbox(payload) VALUES (%s)", (Jsonb(body),))


def _account(who: str | None) -> str | None:
    return None if who == workflow.OTHER else who


def _lock_case(c, actor: Actor, case_id: str) -> dict:
    case = c.execute("SELECT * FROM cases WHERE id=%s FOR NO KEY UPDATE", (case_id,)).fetchone()
    if not case or not actor.sees(case["project"], case["trial_of"]):
        raise NotFound(f"no case {case_id}")
    return case


def _lock_ticket(c, actor: Actor, ticket_id: str) -> tuple[dict, dict]:
    row = c.execute("SELECT case_id FROM tickets WHERE id=%s", (ticket_id,)).fetchone()
    if not row:
        raise NotFound(f"no ticket {ticket_id}")
    case = _lock_case(c, actor, row["case_id"])
    return case, c.execute("SELECT * FROM tickets WHERE id=%s FOR UPDATE", (ticket_id,)).fetchone()


def _held(c, actor: Actor, ticket_id: str, lease: str) -> dict:
    """The locked ticket, if `lease` is its current lease. Any call that gets here also renews it."""
    _, t = _lock_ticket(c, actor, ticket_id)
    if t["state"] != "running" or str(t["lease_id"]) != lease:
        raise Conflict(
            f"you no longer hold {ticket_id} (it is '{t['state']}'"
            + (f", held by {t['lease_owner']}" if t["lease_owner"] else "")
            + "). Stop working on it; nothing was changed."
        )
    if t["lease_owner"] != actor.name:
        raise Forbidden("this lease belongs to someone else")
    c.execute(
        "UPDATE tickets SET lease_expires_at = now() + make_interval(secs => lease_ttl) WHERE id=%s",
        (ticket_id,),
    )
    return t


def _leave(c, ticket_id: str, state: str, *, refund=False, delay=0, **cols) -> None:
    """Take a ticket out of 'running'. `refund` gives back the attempt, for exits that are not failures."""
    sets = "".join(f", {k}=%({k})s" for k in cols)
    c.execute(
        f"""UPDATE tickets SET state=%(state)s, last_lease_id=lease_id, worked_by=coalesce(lease_owner, worked_by),
              lease_id=NULL, lease_owner=NULL, lease_platform=NULL, lease_ttl=NULL, lease_expires_at=NULL,
              attempts=greatest(attempts-%(refund)s, 0), not_before=now()+make_interval(secs => %(delay)s),
              updated_at=now() {sets} WHERE id=%(id)s""",
        {"state": state, "refund": int(refund), "delay": delay, "id": ticket_id, **cols},
    )


def _advance(c, case_id: str, actor: Actor) -> None:
    """Release tickets whose needs are met, then close or reopen the case to match its tickets."""
    # First what is left out: its condition did not come true, or every way to it was left out. That can leave out more.
    while unused := c.execute(
        """UPDATE tickets t SET state='skipped', unused=true, updated_at=now()
           WHERE case_id=%(case)s AND state='blocked' AND EXISTS (SELECT 1 FROM ticket_deps WHERE ticket_id=t.id)
             AND NOT EXISTS (SELECT 1 FROM ticket_deps d JOIN tickets n ON n.id=d.needs_id
                             WHERE d.ticket_id=t.id AND n.state <> ALL(%(finished)s))
             AND (NOT EXISTS (SELECT 1 FROM ticket_deps d JOIN tickets n ON n.id=d.needs_id
                              WHERE d.ticket_id=t.id AND NOT n.unused)
               OR (only_if_step IS NOT NULL AND NOT EXISTS (
                     SELECT 1 FROM ticket_deps d JOIN tickets n ON n.id=d.needs_id
                     WHERE d.ticket_id=t.id AND n.key=t.only_if_step AND n.state='done' AND n.result = ANY(t.only_if_results))))
           RETURNING id""",
        {"case": case_id, "finished": list(FINISHED)},
    ).fetchall():
        for t in unused:
            _event(c, case_id, t["id"], "ticket.unused", actor)
    freed = c.execute(
        """UPDATE tickets t SET state = CASE WHEN gate_before THEN 'approval' ELSE 'ready' END, updated_at=now()
           WHERE case_id=%s AND state='blocked' AND NOT EXISTS (
             SELECT 1 FROM ticket_deps d JOIN tickets n ON n.id=d.needs_id
             WHERE d.ticket_id=t.id AND n.state <> ALL(%s))
           RETURNING id, case_id, title, state, assignee, reviewer""",
        (case_id, list(FINISHED)),
    ).fetchall()
    for t in freed:
        _event(c, case_id, t["id"], f"ticket.{t['state']}", actor)
        if t["state"] == "approval":
            _notify(c, "approval", t, "needs approval before work starts")
        elif t["assignee"] and t["assignee"] != actor.name:
            _notify(c, "handoff", t, f"is ready for {t['assignee']}")
    open_left = c.execute(
        "SELECT count(*) AS n FROM tickets WHERE case_id=%s AND state <> ALL(%s)", (case_id, list(CLOSED))
    ).fetchone()["n"]
    want = "open" if open_left else "done"
    changed = c.execute(
        """UPDATE cases SET state=%(w)s, closed_at=CASE WHEN %(w)s='done' THEN now() END
           WHERE id=%(id)s AND state IN ('open','done') AND state <> %(w)s""",
        {"w": want, "id": case_id},
    ).rowcount
    if changed:
        _event(c, case_id, None, "case.done" if want == "done" else "case.reopened", actor)


def _who(step: Step, starter: Actor) -> tuple[str | None, list[str]]:
    """The one person who gets a step, or the few of whom one may take it. Neither: anyone."""
    if step.assignee == workflow.STARTER:
        return (
            None if starter is SYSTEM else starter.name
        ), []  # a schedule is nobody, so anyone may take it
    if step.assignee in (None, workflow.ANYONE):
        return None, []
    named = workflow.accounts(step.assignee)
    return (named[0], []) if len(named) == 1 else (None, named)


def _first_judge(before: bool, approvers: list[str], reviewers: list[str]) -> str | None:
    """Whose word a step waits for first. None is anyone who may approve."""
    return next(iter(approvers if before else reviewers), None)


def _insert_tickets(
    c, actor: Actor, case_id: str, steps: list[Step], existing: dict[str, str]
) -> dict[str, str]:
    """Insert steps in order. `needs` may name another step's key or an id in `existing`."""
    known = {r["name"] for r in c.execute("SELECT name FROM resources").fetchall()}
    ids = dict(existing)
    made = {}
    for s in steps:
        if unknown := set(s.resources) - known:
            raise Invalid(f"step '{s.key}' uses unregistered resource(s): {', '.join(sorted(unknown))}")
        tid = c.execute(
            """INSERT INTO tickets(case_id, key, title, instructions, state, requires, resources, priority,
                 gate_before, gate_after, assignee, candidates, max_attempts, skill, by, deliver, outputs,
                 reviewer, approvers, reviewers, results, only_if_step, only_if_results, routes, asks)
               VALUES (%s,%s,%s,%s,'blocked',%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
            (case_id, s.key, s.title, s.instructions, s.requires, s.resources, s.priority,
             s.gate.before, s.gate.after, *_who(s, actor), s.max_attempts, s.skill, s.by, s.deliver, s.outputs,
             _first_judge(s.gate.before, s.approvers, s.reviewers), s.approvers, s.reviewers, s.results,
             s.only_if.step if s.only_if else None, s.only_if.results if s.only_if else [],
             Jsonb([x.model_dump() for x in s.rework]), Jsonb([dict(a) for a in s.asks])),
        ).fetchone()["id"]  # fmt: skip
        for n in dict.fromkeys(s.needs):
            if n not in ids:
                raise Invalid(f"'{s.key}' needs '{n}', which is not in this case")
            c.execute("INSERT INTO ticket_deps VALUES (%s,%s)", (tid, ids[n]))
        ids[s.key] = made[s.key] = tid
        _event(c, case_id, tid, "ticket.created", actor, {"key": s.key, "title": s.title})
    return made


# --- cases and workflows --------------------------------------------------------------------------


def create_case(
    actor: Actor, *, project: str, title: str, goal: str = "", workflow_name: str | None = None,
    inputs: dict | None = None, steps: list[Step] | None = None, external_ref: str | None = None,
    trial: int | None = None,
) -> str:  # fmt: skip
    """Start work. `trial` is a version to try, open or not: the whole case is the starter's, and nobody else sees it."""
    actor.need("work")
    if not actor.sees(project):
        raise Forbidden(f"this token cannot use project '{project}'")
    if bool(workflow_name) == bool(steps):
        raise Invalid("give either a workflow or steps")
    if trial is not None and not workflow_name:
        raise Invalid("only a workflow can be tried")
    inputs = inputs or {}
    with db.tx() as c:
        label = None
        if workflow_name:
            in_use(c, workflow_name)
            row = c.execute(
                f"""SELECT source, version FROM workflows w
                   WHERE name=%(name)s AND CASE WHEN %(trial)s::int IS NULL THEN state='active'
                     ELSE version=%(trial)s AND {READABLE} END""",
                {"name": workflow_name, "trial": trial, "me": actor.name},
            ).fetchone()
            if not row:
                raise NotFound(
                    f"no active workflow '{workflow_name}'"
                    if trial is None
                    else f"no workflow {workflow_name}@{trial}"
                )
            wf = workflow.parse(row["source"])
            inputs = asks.check_all(wf.inputs, inputs, old_way=True)
            label = f"{workflow_name}@{row['version']}"
        row = c.execute(
            """INSERT INTO cases(project, title, goal, workflow, inputs, external_ref, created_by, trial_of)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (external_ref) DO NOTHING RETURNING id""",
            (
                project,
                title,
                goal,
                label,
                Jsonb(inputs),
                external_ref,
                actor.name,
                None if trial is None else actor.name,
            ),
        ).fetchone()
        if not row:  # the same external_ref again: return the case it already made
            old = c.execute(
                "SELECT id, project, trial_of FROM cases WHERE external_ref=%s", (external_ref,)
            ).fetchone()
            if not actor.sees(old["project"], old["trial_of"]):
                raise Conflict("external_ref is already used")
            return old["id"]
        if workflow_name:
            inputs = _take_files(c, actor, row["id"], None, wf.inputs, inputs)
            c.execute("UPDATE cases SET inputs=%s WHERE id=%s", (Jsonb(inputs), row["id"]))
            steps = workflow.render(wf, inputs)
            if trial is not None:
                alone = {
                    "assignee": workflow.STARTER,
                    "gate": workflow.Gate(),
                    "approvers": [],
                    "reviewers": [],
                }
                steps = [s.model_copy(update=alone) for s in steps]
        _event(c, row["id"], None, "case.created", actor, {"title": title, "workflow": label})
        _insert_tickets(c, actor, row["id"], steps, {})
        _advance(c, row["id"], actor)
        return row["id"]


def add_ticket(actor: Actor, case_id: str, step: Step) -> str:
    """Add work that turned up along the way. `needs` takes ticket ids of the same case."""
    actor.need("work")
    with db.tx() as c:
        if _lock_case(c, actor, case_id)["state"] == "cancelled":
            raise Conflict(f"{case_id} is cancelled")
        rows = c.execute("SELECT id FROM tickets WHERE case_id=%s", (case_id,)).fetchall()
        made = _insert_tickets(c, actor, case_id, [step], {r["id"]: r["id"] for r in rows})
        _advance(c, case_id, actor)
        return made[step.key]


def cancel_case(actor: Actor, case_id: str, reason: str) -> None:
    with db.tx() as c:
        case = _lock_case(c, actor, case_id)
        actor.need("work" if case["trial_of"] else "approve")
        if case["state"] != "open":
            raise Conflict(f"{case_id} is not open")
        rows = c.execute(
            "SELECT id FROM tickets WHERE case_id=%s AND state <> ALL(%s) FOR UPDATE", (case_id, list(CLOSED))
        ).fetchall()
        for r in rows:
            _leave(c, r["id"], "cancelled")
        c.execute("UPDATE cases SET state='cancelled', closed_at=now() WHERE id=%s", (case_id,))
        _event(c, case_id, None, "case.cancelled", actor, {"reason": reason})


def save_workflow(actor: Actor, source: str) -> dict:
    """Store a new version as a draft. Only trials can use it until a person opens it to everyone."""
    actor.need("work")
    wf = workflow.parse(source)
    with db.tx() as c:
        _lock_workflow(c, wf.name)
        in_use(c, wf.name)
        v = c.execute(
            """SELECT 1 + greatest((SELECT max(version) FROM workflows WHERE name=%(n)s),
                 (SELECT last_version FROM workflow_shelf WHERE name=%(n)s), 0) AS v""",
            {"n": wf.name},
        ).fetchone()["v"]
        c.execute(
            "INSERT INTO workflows(name, version, state, source, created_by) VALUES (%s,%s,'draft',%s,%s)",
            (wf.name, v, source, actor.name),
        )
        _event(c, None, None, "workflow.drafted", actor, {"name": wf.name, "version": v})
    return {"name": wf.name, "version": v, "state": "draft"}


def workflow_owner(c, name: str) -> str | None:
    row = c.execute(f"SELECT {OWNER} AS owner FROM workflows w WHERE name=%s LIMIT 1", (name,)).fetchone()
    return row and row["owner"]


def _lock_workflow(c, name: str) -> None:
    c.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ("workflow:" + name,))


def _archived(c, name: str) -> dict | None:
    return c.execute(
        "SELECT * FROM workflow_shelf WHERE name=%s AND archived_at IS NOT NULL", (name,)
    ).fetchone()


def in_use(c, name: str) -> None:
    """Raises if the workflow is archived: nothing about it changes until someone restores it."""
    if _archived(c, name):
        raise Conflict(f"the workflow '{name}' is archived. Restore it first")


def _person(actor: Actor) -> bool:
    """Someone who can answer for a decision, and not an agent on its own."""
    return "approve" in actor.scopes or (actor.human and "work" in actor.scopes)


def _may_open(c, actor: Actor, w: dict) -> str:
    """Why this person may not open this version to everyone. Empty if they may.

    Whoever wrote a version never opens it, or a mistake would reach everybody unseen. The owner of the workflow
    decides about other people's changes, so that nobody finds their own work changed. An administrator may do
    both, for a first setup and for the day when an owner has left.
    """
    if "admin" in actor.scopes:
        return ""
    owner = workflow_owner(c, w["name"])
    person = _person(actor)
    if w["activated_by"]:  # back to a version that was reviewed before
        return (
            ""
            if owner == actor.name and person
            else f"this workflow belongs to {owner}, who has to agree to changes"
        )
    if w["created_by"] == actor.name:
        return "you wrote this version, so someone else has to review it"
    if owner != w["created_by"]:
        if owner == actor.name:
            return "" if person else "a person has to decide this, on the web page"
        return f"this workflow belongs to {owner}, who has to agree to changes"
    ask = c.execute(
        "SELECT reviewer FROM workflow_reviews WHERE workflow=%s AND version=%s AND closed_at IS NULL",
        (w["name"], w["version"]),
    ).fetchone()
    if ask and ask["reviewer"] not in (None, actor.name):
        return f"{ask['reviewer']} was asked to review this"
    if ask and ask["reviewer"]:
        return "" if person else "a person has to decide this, on the web page"
    return "" if "approve" in actor.scopes else "this token does not have the 'approve' scope"


def _version(c, name: str, version: int) -> dict:
    _lock_workflow(c, name)
    row = c.execute("SELECT * FROM workflows WHERE name=%s AND version=%s", (name, version)).fetchone()
    if not row:
        raise NotFound(f"no workflow {name}@{version}")
    return row


def _active(c, name: str) -> int | None:
    row = c.execute("SELECT version FROM workflows WHERE name=%s AND state='active'", (name,)).fetchone()
    return row and row["version"]


def _tell(c, kind: str, name: str, version: int | None, to: str | None, text: str) -> None:
    if config.WEBHOOK_URL:
        link = f"{config.PUBLIC_URL}/#/review/{name}/{version}" if config.PUBLIC_URL and version else None
        body = {"kind": kind, "workflow": name, "version": version, "title": name, "text": text, "to": to, "url": link}  # fmt: skip
        c.execute("INSERT INTO outbox(payload) VALUES (%s)", (Jsonb(body),))


def _open_version(c, actor: Actor, name: str, version: int) -> None:
    c.execute("UPDATE workflows SET state='retired' WHERE name=%s AND state='active'", (name,))
    c.execute(
        "UPDATE workflows SET state='active', activated_by=%s WHERE name=%s AND version=%s",
        (actor.name, name, version),
    )
    c.execute(
        """UPDATE workflow_reviews SET approved=true, decided_by=%s, closed_at=now()
           WHERE workflow=%s AND version=%s AND closed_at IS NULL""",
        (actor.name, name, version),
    )
    _event(c, None, None, "workflow.activated", actor, {"name": name, "version": version})


def activate_workflow(actor: Actor, name: str, version: int) -> None:
    """Everyone uses this version from now on. For a version that was never open, this is the review."""
    with db.tx() as c:
        if no := _may_open(c, actor, _version(c, name, version)):
            raise Forbidden(no)
        in_use(c, name)
        _open_version(c, actor, name, version)


def ask_review(actor: Actor, name: str, version: int, reviewer: str | None, note: str) -> None:
    """The author wants everyone to use this version. A change to someone's workflow goes to its owner."""
    actor.need("work")
    with db.tx() as c:
        w = _version(c, name, version)
        if w["created_by"] != actor.name:
            raise Forbidden("only its author can ask for a review")
        if w["state"] != "draft":
            raise Conflict(f"{name}@{version} was open already")
        in_use(c, name)
        owner = workflow_owner(c, name)
        reviewer = reviewer if owner == actor.name else owner
        if reviewer == actor.name:
            raise Invalid("name someone else as the reviewer")
        c.execute(  # a newer version replaces what was asked before
            "UPDATE workflow_reviews SET closed_at=now() WHERE workflow=%s AND asked_by=%s AND closed_at IS NULL",
            (name, actor.name),
        )
        c.execute(
            """INSERT INTO workflow_reviews(workflow, version, base, reviewer, note, asked_by)
               VALUES (%s,%s,%s,%s,%s,%s)""",
            (name, version, _active(c, name), reviewer, note, actor.name),
        )
        _event(c, None, None, "workflow.review-asked", actor, {"name": name, "version": version})
        _tell(c, "workflow-review", name, version, reviewer, f"{actor.name} asks for a review")


def withdraw_review(actor: Actor, name: str, version: int) -> None:
    with db.tx() as c:
        if not c.execute(
            """UPDATE workflow_reviews SET closed_at=now()
               WHERE workflow=%s AND version=%s AND asked_by=%s AND closed_at IS NULL""",
            (name, version, actor.name),
        ).rowcount:
            raise NotFound(f"you have not asked for a review of {name}@{version}")


def decide_review(actor: Actor, name: str, version: int, approve: bool, comment: str) -> None:
    if not approve and not comment.strip():
        raise Invalid("say what has to change")
    with db.tx() as c:
        w = _version(c, name, version)
        ask = c.execute(
            "SELECT * FROM workflow_reviews WHERE workflow=%s AND version=%s AND closed_at IS NULL FOR UPDATE",
            (name, version),
        ).fetchone()
        if not ask:
            raise Conflict(f"nobody is waiting for a review of {name}@{version} any more")
        if no := _may_open(c, actor, w):
            raise Forbidden(no)
        if approve and ask["base"] != _active(c, name):
            raise Conflict("the workflow was changed since this was asked. Send it back, so that the author starts from the new version")  # fmt: skip
        c.execute("UPDATE workflow_reviews SET comment=%s WHERE id=%s", (comment, ask["id"]))
        if approve:
            _open_version(c, actor, name, version)
        else:
            c.execute(
                "UPDATE workflow_reviews SET approved=false, decided_by=%s, closed_at=now() WHERE id=%s",
                (actor.name, ask["id"]),
            )
            _event(c, None, None, "workflow.sent-back", actor, {"name": name, "version": version, "comment": comment})  # fmt: skip
        verdict = "opened to everyone" if approve else f"sent back: {comment}"
        _tell(c, "workflow-decided", name, version, ask["asked_by"], verdict)


def reviews(actor: Actor) -> list[dict]:
    """The last review of each version that was not taken back: `may` this person decide it, are they the author."""
    with db.tx() as c:
        rows = c.execute(
            """SELECT DISTINCT ON (r.workflow, r.version) r.*, w.name, w.state, w.source, w.created_by, w.activated_by,
                 (SELECT source FROM workflows a WHERE a.name=r.workflow AND a.version=r.base) AS base_source,
                 (SELECT max(version) FROM workflows a WHERE a.name=r.workflow AND a.created_by=w.created_by) AS newest
               FROM workflow_reviews r JOIN workflows w ON w.name=r.workflow AND w.version=r.version
               WHERE (r.closed_at IS NULL OR r.approved IS NOT NULL)
                 AND NOT EXISTS (SELECT 1 FROM workflow_shelf s WHERE s.name=r.workflow AND s.archived_at IS NOT NULL)
               ORDER BY r.workflow, r.version, r.id DESC"""
        ).fetchall()
        for r in rows:
            r["may"] = r["closed_at"] is None and not _may_open(c, actor, r)
            r["owner"] = workflow_owner(c, r["name"])
    rows = [r for r in rows if not r["closed_at"] or actor.name in (r["created_by"], r["decided_by"])]
    return sorted(rows, key=lambda r: r["asked_at"], reverse=True)[:200]


# --- putting workflows away -----------------------------------------------------------------------
#
# Runs keep a copy of every step, so none of this touches a run, open or finished.


def _own_workflow(c, actor: Actor, name: str) -> None:
    """The workflow, locked, if this person may put it away: its owner, or an administrator."""
    _lock_workflow(c, name)
    seen = c.execute(
        f"SELECT 1 FROM workflows w WHERE name=%(n)s AND ({READABLE} OR %(admin)s) LIMIT 1",
        {"n": name, "me": actor.name, "admin": "admin" in actor.scopes},
    ).fetchone()
    if not seen:
        raise NotFound(f"no workflow '{name}'")
    if "admin" in actor.scopes:
        return
    if (owner := workflow_owner(c, name)) != actor.name:
        raise Forbidden(f"this workflow belongs to {owner}, who has to agree to changes")
    if not _person(actor):
        raise Forbidden("a person has to decide this, on the web page")


def archive_workflow(actor: Actor, name: str) -> None:
    """Nobody can start or change it any more. Its versions stay, so that it can come back as it was."""
    with db.tx() as c:
        _own_workflow(c, actor, name)
        in_use(c, name)
        version = _active(c, name)
        if version is None:
            raise Conflict(f"'{name}' was never open to others. Delete it instead")
        # Everything that lists workflows to start, old copies of the skill included, looks for the active version.
        c.execute("UPDATE workflows SET state='retired' WHERE name=%s AND version=%s", (name, version))
        c.execute(
            """INSERT INTO workflow_shelf(name, archived_version, archived_by, archived_at) VALUES (%s,%s,%s,now())
               ON CONFLICT (name) DO UPDATE SET archived_version=excluded.archived_version,
                 archived_by=excluded.archived_by, archived_at=excluded.archived_at""",
            (name, version, actor.name),
        )
        for r in c.execute(  # like a review that its author took back: they can ask again after a restore
            "UPDATE workflow_reviews SET closed_at=now() WHERE workflow=%s AND closed_at IS NULL RETURNING version, asked_by",
            (name,),
        ).fetchall():
            if r["asked_by"] != actor.name:
                _tell(c, "workflow-archived", name, r["version"], r["asked_by"], f"archived by {actor.name}, so your change is not reviewed")  # fmt: skip
        _event(c, None, None, "workflow.archived", actor, {"name": name, "version": version})


def restore_workflow(actor: Actor, name: str) -> None:
    with db.tx() as c:
        _own_workflow(c, actor, name)
        shelf = _archived(c, name)
        if not shelf:
            raise Conflict(f"the workflow '{name}' is not archived")
        c.execute(
            "UPDATE workflows SET state='active' WHERE name=%s AND version=%s",
            (name, shelf["archived_version"]),
        )
        c.execute(
            "UPDATE workflow_shelf SET archived_version=NULL, archived_by=NULL, archived_at=NULL WHERE name=%s",
            (name,),
        )
        _event(c, None, None, "workflow.restored", actor, {"name": name, "version": shelf["archived_version"]})  # fmt: skip


def _delete_versions(c, name: str, versions: list[int]) -> None:
    c.execute(
        """INSERT INTO workflow_shelf(name, last_version) VALUES (%s,%s)
           ON CONFLICT (name) DO UPDATE SET last_version=greatest(workflow_shelf.last_version, excluded.last_version)""",
        (name, max(versions)),
    )
    c.execute("DELETE FROM workflow_reviews WHERE workflow=%s AND version = ANY(%s)", (name, versions))
    c.execute("DELETE FROM workflows WHERE name=%s AND version = ANY(%s)", (name, versions))


def delete_workflow(actor: Actor, name: str) -> None:
    """Every version, for good. It has to be archived first, so that one wrong click never destroys anything."""
    with db.tx() as c:
        _own_workflow(c, actor, name)
        if not _archived(c, name):
            raise Conflict(f"archive the workflow '{name}' before you delete it")
        rows = c.execute("SELECT version, state, created_by FROM workflows WHERE name=%s", (name,)).fetchall()
        for who in {r["created_by"] for r in rows if r["state"] == "draft"} - {actor.name}:
            _tell(
                c, "workflow-deleted", name, None, who, f"deleted by {actor.name}, with your versions of it"
            )
        _delete_versions(c, name, [r["version"] for r in rows])
        # Whoever takes the name next starts something new: it has another owner, and nothing comes along.
        c.execute(
            """UPDATE workflow_shelf SET owner=NULL, archived_version=NULL, archived_by=NULL, archived_at=NULL
               WHERE name=%s""",
            (name,),
        )
        c.execute(
            "UPDATE suggestions SET closed_by=%s, closed_at=now() WHERE workflow=%s AND closed_at IS NULL",
            (actor.name, name),
        )
        c.execute(
            "UPDATE schedules SET enabled=false, last_error=%s WHERE workflow=%s",
            (f"the workflow '{name}' was deleted", name),
        )
        _event(c, None, None, "workflow.deleted", actor, {"name": name, "versions": [r["version"] for r in rows]})  # fmt: skip


def delete_drafts(actor: Actor, name: str) -> None:
    """All versions that this person wrote and that were never open. What others use stays as it is."""
    with db.tx() as c:
        _lock_workflow(c, name)
        rows = c.execute(
            "SELECT version FROM workflows WHERE name=%s AND created_by=%s AND state='draft'",
            (name, actor.name),
        ).fetchall()
        if not rows:
            raise NotFound(f"you have no version of '{name}' that was never open")
        if not (_person(actor) or "admin" in actor.scopes):
            raise Forbidden("a person has to decide this, on the web page")
        owner, versions = workflow_owner(c, name), [r["version"] for r in rows]
        _delete_versions(c, name, versions)
        # A workflow that others use keeps its owner, also when the first version was one of these.
        c.execute(
            """UPDATE workflow_shelf SET owner = CASE WHEN EXISTS (
                 SELECT 1 FROM workflows WHERE name=%(n)s AND state <> 'draft') THEN %(owner)s END WHERE name=%(n)s""",
            {"n": name, "owner": owner},
        )
        _event(c, None, None, "workflow.drafts-deleted", actor, {"name": name, "versions": versions})


# --- claiming and working -------------------------------------------------------------------------

_BUSY = """SELECT r.name FROM resources r WHERE r.name = ANY(t.resources)
  AND r.capacity <= (SELECT count(*) FROM tickets x WHERE x.state='running' AND r.name = ANY(x.resources))"""


# Told about a ticket that its holder moves somewhere else: (transaction, ticket, the lease that ends).
on_takeover: list[Callable[[object, dict, object], None]] = []


def claim(
    actor: Actor, *, capabilities: list[str], ttl: int, ticket_id: str | None = None, case_id: str | None = None,
    takeover: bool = False,
) -> dict | None:  # fmt: skip
    """Hand out one ticket. With `ticket_id` the caller picked it, so `requires` is not checked.

    `takeover` lets people move their own running ticket to another machine or tool. The new lease
    replaces the old one, so the session left behind can no longer write.
    """
    actor.need("work")
    ttl = max(30, min(ttl, config.MAX_LEASE_SECONDS))
    with db.tx() as c:
        c.execute("SELECT pg_advisory_xact_lock(%s)", (db.LOCK_CLAIM,))
        t = c.execute(
            f"""SELECT t.id, t.case_id FROM tickets t JOIN cases s ON s.id=t.case_id
                WHERE t.state='ready' AND s.state='open' AND t.not_before <= now()
                  AND (t.assignee=%(me)s OR t.assignee IS NULL AND (cardinality(t.candidates)=0 OR %(me)s = ANY(t.candidates)))
                  AND ('*' = ANY(%(projects)s) OR s.project = ANY(%(projects)s))
                  AND (s.trial_of IS NULL OR s.trial_of=%(me)s)
                  AND (%(case)s::text IS NULL OR t.case_id=%(case)s)
                  AND CASE WHEN %(id)s::text IS NULL THEN t.requires <@ %(caps)s::text[] ELSE t.id=%(id)s END
                  AND NOT (%(alone)s AND (t.by IS NOT DISTINCT FROM 'person' OR {UNFILLED}))
                  AND NOT EXISTS ({_BUSY})
                ORDER BY t.priority, (t.assignee IS NULL), t.seq
                LIMIT 1 FOR UPDATE OF t SKIP LOCKED""",
            {
                "me": actor.name,
                "projects": actor.projects,
                "case": case_id,
                "id": ticket_id,
                "caps": capabilities,
                "alone": (actor.platform or "").endswith("-runner"),
            },
        ).fetchone()
        if not t and takeover and ticket_id:
            t = c.execute(
                """SELECT id, case_id, lease_id FROM tickets WHERE id=%s AND state='running' AND lease_owner=%s FOR UPDATE""",
                (ticket_id, actor.name),
            ).fetchone()
            if t:
                c.execute("UPDATE tickets SET attempts=attempts-1 WHERE id=%s", (t["id"],))
                for tell in on_takeover:
                    tell(c, t, t["lease_id"])
        if not t:
            if ticket_id:
                raise Conflict(_why_not(c, actor, ticket_id))
            return None
        lease = c.execute(
            """UPDATE tickets SET state='running', attempts=attempts+1, lease_id=gen_random_uuid(), lease_owner=%s,
                 lease_platform=%s, lease_ttl=%s, lease_expires_at=now()+make_interval(secs => %s), updated_at=now()
               WHERE id=%s RETURNING lease_id, attempts""",
            (actor.name, actor.platform, ttl, ttl, t["id"]),
        ).fetchone()
        _event(c, t["case_id"], t["id"], "ticket.claimed", actor, {"attempt": lease["attempts"]})
    return {
        "lease": str(lease["lease_id"]),
        "ticket": get_ticket(actor, t["id"]),
        "context": context(actor, t["case_id"]),
    }


def _why_not(c, actor: Actor, ticket_id: str) -> str:
    t = c.execute(
        f"""SELECT t.state, t.assignee, t.candidates, t.by, t.lease_owner, t.not_before, t.not_before > now() AS early, s.project, s.trial_of,
              ARRAY({_BUSY}) AS busy, {UNFILLED} AS unfilled FROM tickets t JOIN cases s ON s.id=t.case_id WHERE t.id=%s""",
        (ticket_id,),
    ).fetchone()
    if not t or not actor.sees(t["project"], t["trial_of"]):
        raise NotFound(f"no ticket {ticket_id}")
    if t["state"] == "running":
        mine = " (you, use takeover to move it here)" if t["lease_owner"] == actor.name else ""
        return f"{ticket_id} is already held by {t['lease_owner']}{mine}"
    if t["state"] != "ready":
        return f"{ticket_id} is '{t['state']}', not ready"
    if t["assignee"] and t["assignee"] != actor.name:
        return f"{ticket_id} is assigned to {t['assignee']}"
    if not t["assignee"] and t["candidates"] and actor.name not in t["candidates"]:
        return f"{ticket_id} is for one of: {', '.join(t['candidates'])}"
    if t["by"] == "person" and (actor.platform or "").endswith("-runner"):
        return f"{ticket_id} is done by hand, so an unattended worker cannot take it"
    if t["unfilled"] and (actor.platform or "").endswith("-runner"):
        return f"{ticket_id} asks for something that a person has to give, so an unattended worker cannot take it"
    if t["early"]:
        return f"{ticket_id} is deferred until {t['not_before'].isoformat()}"
    if t["busy"]:
        return f"{ticket_id} is waiting for a free slot on: {', '.join(t['busy'])}"
    return f"{ticket_id} cannot be claimed right now, try again"


def heartbeat(actor: Actor, ticket_id: str, lease: str) -> dict:
    with db.tx() as c:
        _held(c, actor, ticket_id, lease)
        return c.execute("SELECT lease_expires_at FROM tickets WHERE id=%s", (ticket_id,)).fetchone()


def note(actor: Actor, ticket_id: str, lease: str, text: str) -> None:
    with db.tx() as c:
        t = _held(c, actor, ticket_id, lease)
        _event(c, t["case_id"], ticket_id, "ticket.note", actor, {"text": text})


def _missing(c, t: dict) -> list[str]:
    """The promised results that nobody attached. `*` in a name stands for anything."""
    names = [
        r["name"]
        for r in c.execute("SELECT name FROM artifacts WHERE ticket_id=%s AND NOT replaced", (t["id"],))
    ]

    def there(want: str) -> bool:
        pattern = ".*".join(map(re.escape, want.split("*")))
        return any(re.fullmatch(pattern, n, re.IGNORECASE | re.DOTALL) for n in names)

    return [o for o in t["outputs"] if not there(o)]


def fill(actor: Actor, ticket_id: str, lease: str, given: dict) -> dict:
    """What the person enters or uploads at a step. Can be done in parts, and again to correct it."""
    with db.tx() as c:
        t = _held(c, actor, ticket_id, lease)
        fields = [Ask.model_validate(a) for a in t["asks"]]
        if odd := set(given) - {a.name for a in fields}:
            raise Invalid(f"{ticket_id} does not ask for: {', '.join(sorted(odd))}")
        try:
            values = asks.check_all([a.model_copy(update={"required": False}) for a in fields], given)
        except Invalid as e:
            raise Invalid(f"{ticket_id}: {e}") from None
        values = _take_files(c, actor, t["case_id"], ticket_id, fields, values)
        answers = {**t["answers"], **values}
        # An empty answer takes back one that nobody has to give.
        for a in fields:
            if a.name in given and a.name not in values and not a.required:
                answers.pop(a.name, None)
                _replace_files(c, ticket_id, a.name)
        c.execute("UPDATE tickets SET answers=%s WHERE id=%s", (Jsonb(answers), ticket_id))
        if values:
            text = "\n".join(f"{a.called}: {values[a.name]}" for a in fields if a.name in values)
            _event(c, t["case_id"], ticket_id, "ticket.filled", actor, {"text": text})
        return answers


def unfilled(ticket: dict) -> list[str]:
    """What a step still has to get from a person before it can be finished."""
    return [a["name"] for a in ticket["asks"] if a["required"] and a["name"] not in ticket["answers"]]


def complete(
    actor: Actor, ticket_id: str, lease: str, handoff: dict, skill_version: str | None = None,
    result: str | None = None,
) -> str:  # fmt: skip
    """Finish a step. `result` is one of the step's `results`, if it has any: later steps depend on it."""
    with db.tx() as c:
        _, t = _lock_ticket(c, actor, ticket_id)
        if t["state"] in ("done", "review") and str(t["last_lease_id"]) == lease:
            return t["state"]  # a retry of a call whose answer was lost
        t = _held(c, actor, ticket_id, lease)
        if missing := _missing(c, t):
            raise Invalid(
                f"{ticket_id} is not finished: nothing is attached as {', '.join(missing)}. Attach each one under "
                "that name first. If it cannot be made, use ask or fail and say why"
            )
        if missing := unfilled(t):
            raise Invalid(
                f"{ticket_id} is not finished: a person still has to give {', '.join(missing)}. Ask the user, never make it "
                f"up. Then: batonlane fill {missing[0]}=... (a file: {missing[0]}=@path)"
            )
        if t["results"] and result not in t["results"]:
            raise Invalid(
                f"{ticket_id} is not finished: say how it turned out, because the next steps depend on it. "
                f"One of: {' | '.join(t['results'])}"
            )
        result = result if t["results"] else None
        state = "review" if t["gate_after"] else "done"
        judge = _first_judge(False, [], t["reviewers"])
        _leave(c, ticket_id, state, handoff=Jsonb(handoff), feedback=None, skill_version=skill_version,
               result=result, judged=[], reviewer=judge)  # fmt: skip
        t = {**t, "state": state, "reviewer": judge}
        used = {"skill": t["skill"], "skill_version": skill_version} if t["skill"] else {}
        _event(
            c,
            t["case_id"],
            ticket_id,
            f"ticket.{state}",
            actor,
            {"handoff": handoff, **({"result": result} if result else {}), **used},
        )
        if state == "review":
            _notify(c, "review", t, handoff["summary"])
        _advance(c, t["case_id"], actor)
        return state


def ask(actor: Actor, ticket_id: str, lease: str, question: str, options: list[str] | None = None) -> None:
    """Park the ticket until a person answers. The worker is free to stop."""
    with db.tx() as c:
        t = _held(c, actor, ticket_id, lease)
        _leave(c, ticket_id, "waiting", refund=True)
        c.execute(
            "INSERT INTO questions(case_id, ticket_id, question, options, asked_by) VALUES (%s,%s,%s,%s,%s)",
            (t["case_id"], ticket_id, question, options or [], actor.name),
        )
        _event(c, t["case_id"], ticket_id, "ticket.question", actor, {"question": question})
        _notify(c, "question", t, question)


def release(actor: Actor, ticket_id: str, lease: str, text: str, after: int, to: str | None) -> None:
    """Give the ticket back unfinished: for someone else, or for later (`after` seconds)."""
    with db.tx() as c:
        t = _held(c, actor, ticket_id, lease)
        _leave(c, ticket_id, "ready", refund=True, delay=after, assignee=to or t["assignee"])
        _event(c, t["case_id"], ticket_id, "ticket.released", actor, {"text": text, "after": after, "to": to})
        if to:
            _notify(c, "handoff", {**t, "assignee": to}, f"handed to {to}: {text}")


def fail(actor: Actor, ticket_id: str, lease: str, reason: str, retry: bool) -> str:
    with db.tx() as c:
        return _fail(c, actor, _held(c, actor, ticket_id, lease), reason, retry)


def _fail(c, actor: Actor, t: dict, reason: str, retry: bool) -> str:
    again = retry and t["attempts"] < t["max_attempts"]
    state = "ready" if again else "failed"
    delay = min(30 * 2 ** (t["attempts"] - 1), 3600) if again else 0
    _leave(c, t["id"], state, delay=delay)
    _event(c, t["case_id"], t["id"], "ticket.retry" if again else "ticket.failed", actor,
           {"reason": reason, "attempt": t["attempts"], "delay": delay})  # fmt: skip
    if not again:
        _notify(c, "failed", t, reason)
    return state


def rework(actor: Actor, ticket_id: str, lease: str, target_id: str, reason: str) -> list[str]:
    """Send the case back to an earlier ticket.

    Finished tickets are never reopened. The target, everything between it and this ticket, and this
    ticket are copied; the old ones become 'superseded' and later tickets wait for the copies.
    """
    with db.tx() as c:
        return _send_back(c, actor, _held(c, actor, ticket_id, lease), target_id, reason)


def _send_back(c, actor: Actor, t: dict, target_id: str, reason: str) -> list[str]:
    ticket_id = t["id"]
    path = c.execute(
        """WITH RECURSIVE up(id) AS (SELECT %(me)s::text UNION
               SELECT d.needs_id FROM ticket_deps d JOIN up ON d.ticket_id=up.id),
             down(id) AS (SELECT %(target)s::text UNION
               SELECT d.ticket_id FROM ticket_deps d JOIN down ON d.needs_id=down.id)
           SELECT t.id FROM tickets t JOIN up USING (id) JOIN down USING (id) ORDER BY t.seq FOR UPDATE OF t""",
        {"me": ticket_id, "target": target_id},
    ).fetchall()
    ids = [r["id"] for r in path]
    if target_id == ticket_id or target_id not in ids:
        raise Invalid(f"{target_id} is not an earlier step of {ticket_id}")
    copy: dict[str, str] = {}
    for old in ids:
        copy[old] = c.execute(
            """INSERT INTO tickets(case_id, key, title, instructions, state, requires, resources, priority,
                 gate_before, gate_after, assignee, candidates, max_attempts, skill, by, deliver, outputs,
                 reviewer, approvers, reviewers, results, only_if_step, only_if_results, routes, asks,
                 supersedes, feedback)
               SELECT case_id, key, title, instructions, 'blocked', requires, resources, priority,
                 gate_before, gate_after, assignee, candidates, max_attempts, skill, by, deliver, outputs,
                 CASE WHEN gate_before THEN approvers[1] ELSE reviewers[1] END, approvers, reviewers, results,
                 only_if_step, only_if_results, routes, asks, id, %s FROM tickets WHERE id=%s RETURNING id""",
            (f"Sent back from {ticket_id} by {actor.name}: {reason}", old),
        ).fetchone()["id"]
    for old, new in copy.items():
        for d in c.execute("SELECT needs_id FROM ticket_deps WHERE ticket_id=%s", (old,)).fetchall():
            c.execute("INSERT INTO ticket_deps VALUES (%s,%s)", (new, copy.get(d["needs_id"], d["needs_id"])))
        _event(c, t["case_id"], new, "ticket.created", actor, {"supersedes": old})
    _leave(c, ticket_id, "superseded")
    c.execute("UPDATE tickets SET state='superseded' WHERE id = ANY(%s)", (ids,))
    # What was left out after the target may be needed this time.
    c.execute(
        """WITH RECURSIVE down(id) AS (SELECT %(target)s::text UNION
               SELECT d.ticket_id FROM ticket_deps d JOIN down ON d.needs_id=down.id)
           UPDATE tickets t SET state='blocked', unused=false, updated_at=now()
           FROM down WHERE t.id=down.id AND t.state='skipped' AND t.unused""",
        {"target": target_id},
    )
    # Later tickets outside the path now depend on the new copies. One that is already running goes on.
    c.execute(
        """UPDATE ticket_deps d SET needs_id = m.new
           FROM unnest(%s::text[], %s::text[]) AS m(old, new), tickets w
           WHERE d.needs_id=m.old AND w.id=d.ticket_id AND w.state <> ALL(%s)""",
        (list(copy), list(copy.values()), list(CLOSED)),
    )
    c.execute(
        """UPDATE tickets t SET state='blocked' WHERE case_id=%s AND state IN ('approval','ready') AND EXISTS (
             SELECT 1 FROM ticket_deps d WHERE d.ticket_id=t.id AND d.needs_id = ANY(%s))""",
        (t["case_id"], list(copy.values())),
    )
    _event(
        c,
        t["case_id"],
        ticket_id,
        "ticket.rework",
        actor,
        {"back_to": target_id, "reason": reason, "new": copy},
    )
    _advance(c, t["case_id"], actor)
    return list(copy.values())


# --- decisions by people --------------------------------------------------------------------------


def _may_judge(actor: Actor, case: dict, t: dict) -> None:
    """A step may name who looks at it. An administrator can stand in, for example during a holiday."""
    if not t["reviewer"] or "admin" in actor.scopes:
        return
    if t["reviewer"] != workflow.OTHER:
        if actor.name not in workflow.accounts(t["reviewer"]):
            raise Forbidden(f"{t['id']} is for {t['reviewer']} to decide")
        return
    if actor.name in t["judged"]:
        raise Forbidden(f"you already decided about {t['id']}. A second person has to agree")
    # Before anyone worked on it, the person behind the step is whoever will take it, or started the case.
    if actor.name == (t["worked_by"] or t["assignee"] or case["created_by"]):
        raise Forbidden(f"{t['id']} is your own work, so someone else has to decide")


def decide(actor: Actor, ticket_id: str, approve: bool, comment: str, back_to: str | None = None) -> str:
    """Yes or no at a gate. With several people named, each yes brings it to the next one.

    A no to a result sends the step back to whoever did it, or with `back_to` the work to an earlier step.
    """
    actor.need("approve")
    with db.tx() as c:
        case, t = _lock_ticket(c, actor, ticket_id)
        if t["state"] not in ("approval", "review"):
            raise Conflict(f"{ticket_id} is '{t['state']}' and has nothing to approve")
        _may_judge(actor, case, t)
        before = t["state"] == "approval"
        chain = t["approvers"] if before else t["reviewers"]
        judged = [*t["judged"], actor.name]
        said = {"gate": "before" if before else "after", "comment": comment}
        if approve and len(judged) < len(chain):
            judge = chain[len(judged)]
            c.execute(
                "UPDATE tickets SET judged=%s, reviewer=%s, updated_at=now() WHERE id=%s",
                (judged, judge, ticket_id),
            )
            _event(c, t["case_id"], ticket_id, "ticket.approved", actor, {**said, "next": judge})
            _notify(c, "approval" if before else "review", {**t, "reviewer": judge}, f"{actor.name} agreed, now it needs a second person")  # fmt: skip
            return t["state"]
        if back_to and (approve or before):
            raise Invalid("only a result can be sent back to an earlier step")
        _event(c, t["case_id"], ticket_id, "ticket.approved" if approve else "ticket.rejected", actor, said)
        if back_to:
            _send_back(c, actor, t, back_to, comment)
            return "superseded"
        state = ("ready" if approve else "failed") if before else ("done" if approve else "ready")
        judge = _first_judge(before and not approve, t["approvers"], t["reviewers"])
        c.execute(
            """UPDATE tickets SET state=%s, feedback=CASE WHEN %s THEN feedback ELSE %s END, judged='{}', reviewer=%s,
                 attempts=0, not_before=now(), updated_at=now() WHERE id=%s""",
            (state, approve, comment, judge, ticket_id),
        )
        _advance(c, t["case_id"], actor)
        return state


def answer(actor: Actor, ticket_id: str, text: str) -> None:
    actor.need("approve")
    with db.tx() as c:
        _, t = _lock_ticket(c, actor, ticket_id)
        if t["state"] != "waiting":
            raise Conflict(f"{ticket_id} is '{t['state']}' and has no open question")
        c.execute(
            "UPDATE questions SET answer=%s, answered_by=%s, answered_at=now() WHERE ticket_id=%s AND answer IS NULL",
            (text, actor.name, ticket_id),
        )
        c.execute(
            "UPDATE tickets SET state='ready', not_before=now(), updated_at=now() WHERE id=%s", (ticket_id,)
        )
        _event(c, t["case_id"], ticket_id, "ticket.answered", actor, {"answer": text})


def override(actor: Actor, ticket_id: str, action: str, reason: str) -> str:
    """A person un-sticks a ticket: retry a failed one, or skip one so that later work can go on."""
    actor.need("approve")
    with db.tx() as c:
        case, t = _lock_ticket(c, actor, ticket_id)
        if action == "retry" and t["state"] == "failed":
            state = "blocked"  # _advance decides whether that means ready or approval
        elif action == "skip" and t["state"] not in CLOSED:
            _may_judge(actor, case, t)  # or skipping would be a way around the review
            if t["results"]:
                raise Conflict(f"{ticket_id} cannot be skipped, because the next steps depend on its result")
            state = "skipped"
        else:
            raise Conflict(f"cannot {action} {ticket_id} while it is '{t['state']}'")
        _leave(c, ticket_id, state)
        c.execute("UPDATE tickets SET attempts=0 WHERE id=%s", (ticket_id,))
        _event(c, t["case_id"], ticket_id, f"ticket.{action}", actor, {"reason": reason})
        _advance(c, t["case_id"], actor)
        return state


# --- suggestions for the next version of a workflow ----------------------------------------------

MAX_SUGGESTIONS = 5  # from one person on one ticket, against an agent that cannot stop


def suggest(actor: Actor, ticket_id: str, text: str) -> None:
    """No lease needed: what should change is often clear only when the step is finished."""
    actor.need("work")
    with db.tx() as c:
        case, _ = _lock_ticket(c, actor, ticket_id)
        name, _, version = (case["workflow"] or "").rpartition("@")
        if not name:
            raise Invalid(f"{case['id']} was not started from a workflow, so there is nothing to improve")
        n = c.execute(
            "SELECT count(*) AS n FROM suggestions WHERE ticket_id=%s AND created_by=%s",
            (ticket_id, actor.name),
        ).fetchone()["n"]
        if n >= MAX_SUGGESTIONS:
            raise Conflict(f"you already made {n} suggestions on {ticket_id}. Leave it at that")
        c.execute(
            "INSERT INTO suggestions(workflow, version, ticket_id, text, created_by) VALUES (%s,%s,%s,%s,%s)",
            (name, int(version), ticket_id, text, actor.name),
        )
        _event(c, case["id"], ticket_id, "ticket.suggestion", actor, {"text": text})


def suggestions(actor: Actor, name: str | None = None) -> list[dict]:
    """The open ones, from projects the caller can see."""
    with db.tx() as c:
        return c.execute(
            """SELECT g.id, g.workflow, g.version, g.ticket_id, t.key AS step, t.title AS step_title, t.case_id,
                 g.text, g.created_by, g.created_at
               FROM suggestions g JOIN tickets t ON t.id=g.ticket_id JOIN cases s ON s.id=t.case_id
               WHERE g.closed_at IS NULL AND EXISTS (SELECT 1 FROM workflows w WHERE w.name=g.workflow AND w.version=g.version)
                 AND (%(name)s::text IS NULL OR g.workflow=%(name)s)
                 AND ('*' = ANY(%(p)s) OR s.project = ANY(%(p)s))
                 AND (s.trial_of IS NULL OR s.trial_of=%(me)s) ORDER BY g.id LIMIT 200""",
            {"name": name, "p": actor.projects, "me": actor.name},
        ).fetchall()


def close_suggestion(actor: Actor, suggestion_id: int) -> None:
    """Dealt with, or not wanted. For the owner of the workflow, or anyone who may approve."""
    open_ = {s["id"]: s for s in suggestions(actor)}
    if suggestion_id not in open_:
        raise NotFound(f"no open suggestion {suggestion_id}")
    s = open_[suggestion_id]
    with db.tx() as c:
        if not (actor.human and "work" in actor.scopes and workflow_owner(c, s["workflow"]) == actor.name):
            actor.need("approve")
        c.execute(
            "UPDATE suggestions SET closed_by=%s, closed_at=now() WHERE id=%s AND closed_at IS NULL",
            (actor.name, suggestion_id),
        )


# --- artifacts ------------------------------------------------------------------------------------


def add_upload(actor: Actor, name: str, content: bytes) -> dict:
    """Keep a file until a case or a step takes it. Only its owner can use it."""
    actor.need("work")
    if len(content) > config.MAX_ARTIFACT_BYTES:
        raise Invalid(f"files over {config.MAX_ARTIFACT_BYTES // 2**20} MiB must be given as a link")
    with db.tx() as c:
        n = c.execute("SELECT count(*) AS n FROM uploads WHERE owner=%s", (actor.name,)).fetchone()["n"]
        if n >= config.MAX_WAITING_UPLOADS:
            raise Conflict(f"{n} of your uploads are not used yet. They are deleted after a day")
        return c.execute(
            """INSERT INTO uploads(owner, name, content, size, sha256) VALUES (%s,%s,%s,%s,%s)
               RETURNING id, name, size""",
            (actor.name, name, content, len(content), hashlib.sha256(content).hexdigest()),
        ).fetchone()


def drop_uploads() -> int:
    """Delete what was uploaded and then not used."""
    with db.tx() as c:
        return c.execute("DELETE FROM uploads WHERE created_at < now() - interval '1 day'").rowcount


def _replace_files(c, ticket_id: str | None, field: str) -> None:
    if ticket_id:
        c.execute("UPDATE artifacts SET replaced=true WHERE ticket_id=%s AND input=%s", (ticket_id, field))


def _take_files(
    c, actor: Actor, case_id: str, ticket_id: str | None, fields: list[Ask], values: dict
) -> dict:
    """The values with every file attached to the case, or to the step, and written as `name (A-7)`.

    A file is an upload of this person, one that this case already has, or a link.
    """
    done = dict(values)
    for f in fields:
        if f.type != "file" or f.name not in values:
            continue
        _replace_files(c, ticket_id, f.name)
        said = []
        for ref in values[f.name]:
            into = "INSERT INTO artifacts(case_id, ticket_id, input, name, uri, content, size, sha256, created_by)"
            back = "RETURNING id, name, uri, size, sha256"
            at = (case_id, ticket_id, f.name)
            if ref.startswith("U-") and ref[2:].isdigit():
                row = c.execute(
                    f"""WITH u AS (DELETE FROM uploads WHERE id=%s AND owner=%s RETURNING *)
                        {into} SELECT %s,%s,%s, name, NULL, content, size, sha256, owner FROM u {back}""",
                    (ref, actor.name, *at),
                ).fetchone()
            elif ref.startswith("A-") and ref[2:].isdigit():
                row = c.execute(
                    f"""{into} SELECT %s,%s,%s, name, uri, content, size, sha256, %s FROM artifacts
                        WHERE id=%s AND case_id=%s {back}""",
                    (*at, actor.name, ref, case_id),
                ).fetchone()
            else:
                name = ref.split("?")[0].rstrip("/\\").replace("\\", "/").rpartition("/")[2] or ref
                row = c.execute(
                    f"{into} VALUES (%s,%s,%s,%s,%s,NULL,NULL,NULL,%s) {back}",
                    (*at, unquote(name)[:200], ref, actor.name),
                ).fetchone()
            if not row:
                raise Invalid(
                    f"'{f.name}': there is no uploaded file {ref}. It may be older than a day. Upload it again"
                )
            if f.accept and not row["uri"] and not row["name"].lower().endswith(tuple(f.accept)):
                raise Invalid(
                    f"'{f.name}' takes files that end with {', '.join(f.accept)}, not {row['name']}"
                )
            _event(c, case_id, ticket_id, "artifact.added", actor, {**row, "input": f.name})
            said.append(f"{row['uri'] or row['name']} ({row['id']})")
        done[f.name] = ", ".join(said)
    return done


def add_artifact(
    actor: Actor,
    ticket_id: str,
    lease: str,
    name: str,
    *,
    uri: str | None = None,
    content: bytes | None = None,
) -> dict:
    if content is not None and len(content) > config.MAX_ARTIFACT_BYTES:
        raise Invalid(f"files over {config.MAX_ARTIFACT_BYTES // 2**20} MiB must be attached as a link")
    with db.tx() as c:
        t = _held(c, actor, ticket_id, lease)
        row = c.execute(
            """INSERT INTO artifacts(case_id, ticket_id, name, uri, content, size, sha256, created_by)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id, name, uri, size, sha256""",
            (t["case_id"], ticket_id, name, uri, content, None if content is None else len(content),
             None if content is None else hashlib.sha256(content).hexdigest(), actor.name),
        ).fetchone()  # fmt: skip
        _event(c, t["case_id"], ticket_id, "artifact.added", actor, row)
        return row


def get_artifact(actor: Actor, artifact_id: str) -> dict:
    with db.tx() as c:
        a = c.execute(
            "SELECT a.*, s.project, s.trial_of FROM artifacts a JOIN cases s ON s.id=a.case_id WHERE a.id=%s",
            (artifact_id,),
        ).fetchone()
    if not a or not actor.sees(a["project"], a["trial_of"]):
        raise NotFound(f"no artifact {artifact_id}")
    return a


# --- reading --------------------------------------------------------------------------------------


def get_ticket(actor: Actor, ticket_id: str) -> dict:
    with db.tx() as c:
        t = c.execute(
            f"""SELECT {TICKET_COLUMNS}, (SELECT project FROM cases WHERE id=case_id) AS project,
                  (SELECT trial_of FROM cases WHERE id=case_id) AS trial_of,
                  ARRAY(SELECT needs_id FROM ticket_deps WHERE ticket_id=tickets.id ORDER BY 1) AS needs
                FROM tickets WHERE id=%s""",
            (ticket_id,),
        ).fetchone()
        if not t or not actor.sees(t["project"], t["trial_of"]):
            raise NotFound(f"no ticket {ticket_id}")
        t["questions"] = c.execute(
            "SELECT question, options, answer, answered_by FROM questions WHERE ticket_id=%s ORDER BY id",
            (ticket_id,),
        ).fetchall()
        t["back"] = _ways_back(c, ticket_id)
        t["skill_latest"] = None
        if t["skill"]:
            found = c.execute(
                f"SELECT {SKILL_VERSION} AS v FROM skills WHERE name=%s ORDER BY source LIMIT 1",
                (t["skill"],),
            ).fetchone()
            t["skill_latest"] = found and found["v"]
        t["notes"] = c.execute(
            """SELECT at, actor, coalesce(data->>'text', data->>'reason') AS text FROM events
               WHERE ticket_id=%s AND type IN ('ticket.note','ticket.released','ticket.retry','ticket.failed') ORDER BY id DESC LIMIT 20""",
            (ticket_id,),
        ).fetchall()[::-1]
        # A ticket that was sent back starts from what the earlier version produced.
        t["previous"] = t["supersedes"] and {
            **c.execute(
                "SELECT id, handoff, answers FROM tickets WHERE id=%s", (t["supersedes"],)
            ).fetchone(),
            "artifacts": c.execute(
                "SELECT id, name, uri, input FROM artifacts WHERE ticket_id=%s AND NOT replaced ORDER BY created_at, id",
                (t["supersedes"],),
            ).fetchall(),
        }
    return t


def _ways_back(c, ticket_id: str) -> list[dict]:
    """The earlier steps this one can send the work back to. `when`: the workflow foresees it, and says for what."""
    rows = c.execute(
        """WITH RECURSIVE up(id) AS (SELECT %(id)s::text UNION SELECT d.needs_id FROM ticket_deps d JOIN up ON d.ticket_id=up.id)
           SELECT t.id, t.key, t.title, coalesce(t.worked_by, t.assignee) AS who, (
             SELECT string_agg(r->>'when', '; ') FROM tickets me, jsonb_array_elements(me.routes) r
             WHERE me.id=%(id)s AND r->>'to'=t.key) AS when
           FROM tickets t JOIN up USING (id) WHERE t.id <> %(id)s AND t.state='done' ORDER BY t.seq""",
        {"id": ticket_id},
    ).fetchall()
    return sorted(rows, key=lambda x: not x["when"])


def list_tickets(actor: Actor, states: list[str], mine: bool) -> list[dict]:
    with db.tx() as c:
        return c.execute(
            f"""SELECT t.id, t.case_id, t.key, t.title, t.state, t.priority, t.requires, t.resources, t.assignee, t.skill, t.by,
                 t.reviewer, t.judged, t.candidates, t.results, t.worked_by, t.feedback, {SINCE} AS since,
                 t.lease_owner, t.lease_platform, t.lease_expires_at, t.updated_at, s.title AS case_title, s.project, s.workflow, s.trial_of,
                 s.created_by AS started_by,
                 (SELECT question FROM questions q WHERE q.ticket_id=t.id AND q.answer IS NULL LIMIT 1) AS question,
                 (SELECT options FROM questions q WHERE q.ticket_id=t.id AND q.answer IS NULL LIMIT 1) AS options,
                 CASE WHEN t.state='failed' THEN (
                   SELECT coalesce(data->>'reason', data->>'comment') FROM events e
                   WHERE e.case_id=t.case_id AND e.ticket_id=t.id AND e.type IN ('ticket.failed','ticket.rejected')
                   ORDER BY e.id DESC LIMIT 1) END AS failure
               FROM tickets t JOIN cases s ON s.id=t.case_id
               WHERE ('*' = ANY(%(p)s) OR s.project = ANY(%(p)s)) AND (s.trial_of IS NULL OR s.trial_of=%(me)s) AND t.state = ANY(%(states)s)
                 AND (NOT %(mine)s OR t.assignee=%(me)s OR t.lease_owner=%(me)s OR %(me)s = ANY(t.candidates) AND t.state='ready')
               ORDER BY t.priority, t.seq LIMIT 200""",
            {"p": actor.projects, "states": states, "mine": mine, "me": actor.name},
        ).fetchall()


def list_cases(actor: Actor, state: str | None) -> list[dict]:
    with db.tx() as c:
        return c.execute(
            """SELECT s.id, s.project, s.title, s.state, s.workflow, s.created_by, s.created_at, s.trial_of,
                 (SELECT jsonb_object_agg(state, n) FROM
                    (SELECT state, count(*) n FROM tickets WHERE case_id=s.id GROUP BY state) x) AS tickets,
                 (SELECT jsonb_agg(jsonb_build_object('title', title, 'state', state, 'assignee', assignee,
                    'candidates', candidates, 'lease_owner', lease_owner, 'reviewer', reviewer, 'worked_by', worked_by) ORDER BY seq) FROM tickets
                  WHERE case_id=s.id AND state IN ('ready','running','approval','review','waiting','failed')) AS now
               FROM cases s WHERE ('*' = ANY(%(p)s) OR s.project = ANY(%(p)s))
                 AND (s.trial_of IS NULL OR s.trial_of=%(me)s)
                 AND (%(state)s::text IS NULL OR s.state=%(state)s)
               ORDER BY s.created_at DESC LIMIT 200""",
            {"p": actor.projects, "state": state, "me": actor.name},
        ).fetchall()


def context(actor: Actor, case_id: str) -> dict:
    """What the next worker needs to know. Always built from stored state, never written by hand."""
    with db.tx() as c:
        case = c.execute(
            "SELECT id, project, title, goal, state, workflow, inputs, created_by, trial_of FROM cases WHERE id=%s",
            (case_id,),
        ).fetchone()
        if not case or not actor.sees(case["project"], case["trial_of"]):
            raise NotFound(f"no case {case_id}")
        tickets = c.execute(
            """SELECT id, key, title, state, assignee, gate_before, gate_after, lease_owner, lease_platform, handoff, worked_by, supersedes,
                 requires, resources, feedback, skill, by, deliver, outputs, reviewer, approvers, reviewers, judged,
                 candidates, results, result, only_if_step, only_if_results, unused, routes, skill_version, asks, answers,
                 ARRAY(SELECT needs_id FROM ticket_deps WHERE ticket_id=tickets.id ORDER BY 1) AS needs
               FROM tickets WHERE case_id=%s ORDER BY seq""",
            (case_id,),
        ).fetchall()
        case["artifacts"] = c.execute(
            """SELECT a.id, a.ticket_id, a.name, a.uri, a.size, a.input, a.replaced,
                 a.replaced OR coalesce(t.state='superseded', false) AS outdated
               FROM artifacts a LEFT JOIN tickets t ON t.id=a.ticket_id WHERE a.case_id=%s ORDER BY a.created_at, a.id""",
            (case_id,),
        ).fetchall()
        case["questions"] = c.execute(
            "SELECT ticket_id, question, options, asked_by, answer, answered_by FROM questions WHERE case_id=%s ORDER BY id",
            (case_id,),
        ).fetchall()
    case["tickets"] = tickets
    return case


def events(actor: Actor, case_id: str, after: int) -> list[dict]:
    context(actor, case_id)  # raises if the caller cannot see the case
    with db.tx() as c:
        return c.execute(
            "SELECT * FROM events WHERE case_id=%s AND id>%s ORDER BY id LIMIT 500", (case_id, after)
        ).fetchall()


# --- schedules and resources ----------------------------------------------------------------------


def _next_run(cron: str, tz: str) -> datetime:
    try:
        return croniter(cron, datetime.now(ZoneInfo(tz))).get_next(datetime).astimezone(UTC)
    except (ValueError, KeyError, OSError) as e:
        raise Invalid(f"bad cron or timezone: {e}") from None


def put_schedule(actor: Actor, s: dict) -> dict:
    actor.need("approve")
    if not actor.sees(s["project"]):
        raise Forbidden(f"this token cannot use project '{s['project']}'")
    s = {**s, "next": _next_run(s["cron"], s["timezone"]), "me": actor.name, "inputs": Jsonb(s["inputs"])}
    with db.tx() as c:
        old = c.execute("SELECT project FROM schedules WHERE name=%s FOR UPDATE", (s["name"],)).fetchone()
        if old and not actor.sees(old["project"]):
            raise Forbidden("this schedule belongs to another project")
        row = c.execute(
            """INSERT INTO schedules(name, cron, timezone, workflow, project, title, inputs, enabled, next_run_at, created_by)
               VALUES (%(name)s,%(cron)s,%(timezone)s,%(workflow)s,%(project)s,%(title)s,%(inputs)s,%(enabled)s,%(next)s,%(me)s)
               ON CONFLICT (name) DO UPDATE SET cron=excluded.cron, timezone=excluded.timezone,
                 workflow=excluded.workflow, project=excluded.project, title=excluded.title, inputs=excluded.inputs,
                 enabled=excluded.enabled, next_run_at=excluded.next_run_at, last_error=NULL
               RETURNING name, next_run_at, enabled""",
            s,
        ).fetchone()
        _event(c, None, None, "schedule.saved", actor, {"name": s["name"], "cron": s["cron"]})
        return row


def put_resource(actor: Actor, name: str, capacity: int) -> None:
    actor.need("admin")
    with db.tx() as c:
        c.execute(
            "INSERT INTO resources VALUES (%s,%s) ON CONFLICT (name) DO UPDATE SET capacity=excluded.capacity",
            (name, capacity),
        )
        _event(c, None, None, "resource.saved", actor, {"name": name, "capacity": capacity})


def table(actor: Actor, name: str) -> list[dict]:
    sql = {
        "workflows": f"""SELECT w.name, version, state, source, created_by, activated_by, created_at, {OWNER} AS owner,
                          archived_at, archived_by, archived_version
                        FROM workflows w LEFT JOIN workflow_shelf s ON s.name=w.name
                        WHERE {READABLE} OR %(admin)s ORDER BY w.name, version DESC""",
        "schedules": "SELECT * FROM schedules WHERE '*' = ANY(%(p)s) OR project = ANY(%(p)s) ORDER BY name",
        "resources": """SELECT name, capacity, (SELECT count(*) FROM tickets
                          WHERE state='running' AND r.name = ANY(resources)) AS in_use FROM resources r ORDER BY name""",
    }[name]
    with db.tx() as c:
        return c.execute(
            sql, {"p": actor.projects, "me": actor.name, "admin": "admin" in actor.scopes}
        ).fetchall()


# --- the periodic tick ----------------------------------------------------------------------------


def expire_leases() -> int:
    """Requeue tickets whose worker stopped renewing its lease."""
    with db.tx() as c:
        rows = c.execute(
            "SELECT id FROM tickets WHERE state='running' AND lease_expires_at < now()"
        ).fetchall()
    n = 0
    for r in rows:
        with db.tx() as c:
            _, t = _lock_ticket(c, SYSTEM, r["id"])
            still = c.execute(
                "SELECT lease_expires_at < now() AS x FROM tickets WHERE id=%s", (r["id"],)
            ).fetchone()
            if t["state"] == "running" and still["x"]:  # it may have been renewed since the first read
                _fail(c, SYSTEM, t, f"lease of {t['lease_owner']} expired", True)
                n += 1
    return n


def _waits_for(t: dict) -> str:
    """Whose move it is, in words."""
    if t["state"] == "ready":
        return f"{t['assignee'] or ' or '.join(t['candidates']) or 'anyone'} to take it"
    judge = {None: "anyone who may approve", workflow.OTHER: "someone other than its author"}
    who = judge.get(t["reviewer"], t["reviewer"])
    return {
        "approval": f"{who} to approve it",
        "review": f"{who} to review the result",
        "waiting": "an answer to its question",
        "failed": "someone to retry or skip it, because it failed",
    }[t["state"]]


def remind() -> int:
    """Say so when a step stands still because nobody made the next move.

    One wait is reported after REMIND_HOURS, then after twice as long, and so on, so that a forgotten step
    does not become noise. Any change to the ticket starts a new wait.
    """
    if not (config.WEBHOOK_URL and config.REMIND_HOURS):
        return 0
    due = f"""t.state IN ('ready','approval','review','waiting','failed') AND now() >= {SINCE} + make_interval(
      secs => %(h)s * 3600 * power(2, CASE WHEN t.reminded_since={SINCE} THEN t.reminders ELSE 0 END))"""
    with db.tx() as c:
        rows = c.execute(
            f"SELECT id FROM tickets t WHERE {due} LIMIT 100", {"h": config.REMIND_HOURS}
        ).fetchall()
    n = 0
    for r in rows:
        with db.tx() as c:
            _, t = _lock_ticket(c, SYSTEM, r["id"])
            late = c.execute(  # another server may have been first, or someone moved it
                f"""UPDATE tickets t SET reminded_since={SINCE},
                      reminders=1 + CASE WHEN reminded_since={SINCE} THEN reminders ELSE 0 END
                    WHERE id=%(id)s AND {due}
                    RETURNING extract(epoch FROM now()-{SINCE})::float / 3600 AS hours""",
                {"h": config.REMIND_HOURS, "id": r["id"]},
            ).fetchone()
            if late:
                h = late["hours"]
                age = f"{h / 24:.0f} days" if h >= 47.5 else f"{h:.0f} hours"
                _notify(c, "reminder", t, f"has waited {age} for {_waits_for(t)}")
                _event(
                    c,
                    t["case_id"],
                    t["id"],
                    "ticket.reminded",
                    SYSTEM,
                    {"text": f"waiting for {_waits_for(t)}"},
                )
                n += 1
    return n


def run_schedules() -> int:
    with db.tx() as c:
        due = c.execute("SELECT * FROM schedules WHERE enabled AND next_run_at <= now()").fetchall()
    for s in due:
        error = None
        try:
            # external_ref makes one firing create one case, even if two replicas or a crash repeat it.
            create_case(
                SYSTEM, project=s["project"], title=s["title"], workflow_name=s["workflow"], inputs=s["inputs"],
                external_ref=f"schedule:{s['name']}:{s['next_run_at'].isoformat()}",
            )  # fmt: skip
        except Exception as e:  # noqa: BLE001  one broken schedule must not stop the others
            error = str(e)
        with db.tx() as c:
            c.execute(
                "UPDATE schedules SET next_run_at=%s, last_error=%s WHERE name=%s AND next_run_at=%s",
                (_next_run(s["cron"], s["timezone"]), error, s["name"], s["next_run_at"]),
            )
    return len(due)


def send_outbox(post) -> None:
    """Deliver queued messages with `post(payload)`. A message may arrive twice, but is not lost."""
    while True:
        with db.tx() as c:
            m = c.execute(
                "SELECT * FROM outbox WHERE next_try_at <= now() ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED"
            ).fetchone()
            if not m:
                return
            try:
                post(m["payload"])
            except Exception:  # noqa: BLE001  whatever went wrong, keep the message and try later
                c.execute(
                    """UPDATE outbox SET attempts=attempts+1,
                         next_try_at=now()+make_interval(secs => least(10*power(2,attempts), 3600)) WHERE id=%s""",
                    (m["id"],),
                )
            else:
                c.execute("DELETE FROM outbox WHERE id=%s", (m["id"],))


def metrics() -> str:
    with db.tx() as c:
        rows = c.execute("SELECT state, count(*) AS n FROM tickets GROUP BY state ORDER BY state").fetchall()
        age = c.execute(
            """SELECT coalesce(extract(epoch FROM now()-min(greatest(updated_at, not_before))),0)::float AS s
               FROM tickets WHERE state='ready' AND not_before <= now()"""
        ).fetchone()["s"]
    lines = ["# TYPE batonlane_tickets gauge"] + [
        f'batonlane_tickets{{state="{r["state"]}"}} {r["n"]}' for r in rows
    ]
    return "\n".join(
        lines + ["# TYPE batonlane_oldest_ready_seconds gauge", f"batonlane_oldest_ready_seconds {age}"]
    )
