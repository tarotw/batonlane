"""Workflows that someone is still building: the conversation, the draft next to it, and publishing it.

A model can take minutes, so a turn waits in the queue (`work`) and the page asks for the result. The model's
changes are applied to the draft as it is when the answer arrives, so editing meanwhile loses nothing.
"""

import logging
from pathlib import Path

import yaml
from psycopg.types.json import Jsonb
from pydantic import ValidationError

from . import catalog, config, db, directory, grill, interviewer, llm, work, workflow
from .errors import Conflict, Invalid, NotFound, Unavailable
from .service import READABLE, Actor, _event, in_use, save_workflow, suggestions, workflow_owner
from .workflow import Draft

log = logging.getLogger("batonlane")
MAX_MESSAGES = 400
THINKING = "EXISTS (SELECT 1 FROM jobs WHERE kind='interview' AND ref=designs.id) AS thinking"


class Library:
    """What the interviewer may look up. Everyone who can sign in may read these, so it needs no actor."""

    def __init__(self, design_id: str, turn: int):
        self.design_id, self.turn = design_id, turn

    def looking(self, what: str) -> None:
        """Tell the page what the interviewer reads right now."""
        with db.tx() as c:
            c.execute(
                "UPDATE designs SET doing=%s WHERE id=%s AND turn=%s", (what, self.design_id, self.turn)
            )

    def equipment(self) -> list[dict]:
        """The equipment in the administrator's file. To ask a live system instead, change only this method."""
        if not config.EQUIPMENT_FILE:
            return []
        try:
            rows = yaml.safe_load(Path(config.EQUIPMENT_FILE).read_text(encoding="utf-8")) or []
            return [{"name": str(r["name"]), "description": str(r["description"])} for r in rows]
        except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError) as e:
            log.warning("the equipment file cannot be used: %s", e)  # the interview goes on without it
            return []

    def people(self, words: str) -> list[dict] | None:
        if not config.LDAP_URL:
            return None
        try:
            return directory.search(words.strip()) if words.strip() else []
        except Unavailable:
            return []

    def skill(self, name: str) -> str:
        return catalog.get(name)["body"]

    def workflows(self) -> list[dict]:
        with db.tx() as c:
            rows = c.execute("SELECT source FROM workflows WHERE state='active' ORDER BY name").fetchall()
        return [workflow.parse(r["source"]).model_dump(exclude_defaults=True) for r in rows]


def _row(c, actor: Actor, design_id: str, lock: bool = False) -> dict:
    if lock:  # first, because a statement that waited for the lock would still show the queue from before
        c.execute("SELECT 1 FROM designs WHERE id=%s FOR UPDATE", (design_id,))
    sql = f"SELECT *, {THINKING} FROM designs WHERE id=%s AND owner=%s"
    row = c.execute(sql, (design_id, actor.name)).fetchone()
    if not row:
        raise NotFound(f"no draft {design_id}")
    row["ahead"] = work.ahead(c, "interview", design_id) if row["thinking"] else None
    return row


def _show(row: dict) -> dict:
    draft = Draft.model_validate(row["draft"])
    left = grill.open_points(draft, set(row["settled"]))
    topics = {p["kind"] for p in left}
    keep = ("id", "base", "lang", "mode", "messages", "rev", "thinking", "doing", "updated_at")
    return {
        **{k: row[k] for k in keep},
        "draft": draft.model_dump(),
        "open": left,
        "settled": row["settled"],
        "proposed": {k: v for k, v in row["proposed"].items() if k in topics},  # for the person to confirm
        "ahead": row.get("ahead"),  # how many wait in front. None once someone works on it
        "model": llm.configured(),
    }


def get(actor: Actor, design_id: str) -> dict:
    with db.tx() as c:
        return _show(_row(c, actor, design_id))


def mine(actor: Actor) -> list[dict]:
    with db.tx() as c:
        return c.execute(
            """SELECT id, base, draft->>'name' AS name, draft->>'title' AS title, draft->>'description' AS description,
                 jsonb_array_length(draft->'steps') AS steps, updated_at
               FROM designs WHERE owner=%s ORDER BY updated_at DESC LIMIT 100""",
            (actor.name,),
        ).fetchall()


def create(actor: Actor, lang: str, base: str | None, version: int | None = None) -> dict:
    """Start with a question, or with an existing workflow to change. Without a version, that is the open one."""
    actor.need("work")
    draft, settled = Draft(), []
    heard = suggestions(actor, base)[-20:] if base else []
    with db.tx() as c:
        if base:
            in_use(c, base)
            row = c.execute(
                f"""SELECT source FROM workflows w WHERE name=%(base)s AND (%(v)s::int IS NULL OR version=%(v)s)
                     AND ({READABLE} OR %(admin)s) ORDER BY (state='active') DESC, version DESC LIMIT 1""",
                {"base": base, "v": version, "me": actor.name, "admin": "admin" in actor.scopes},
            ).fetchone()
            if not row:
                raise NotFound(f"no workflow '{base}'")
            draft = Draft.model_validate(workflow.parse(row["source"]).model_dump())
            settled = list(grill.TOPICS)
        kind = "change" if base else "goal"
        text = grill.SAY[lang][kind]
        if heard:
            lines = [f"• {s['step_title']}: {s['text'][:500]} ({s['created_by']})" for s in heard]
            text = "\n".join([grill.SAY[lang]["heard"], *lines, "", text])
        first = [{"who": "batonlane", "text": text, "options": [], "asked": "" if base else kind}]
        row = c.execute(
            """INSERT INTO designs(owner, lang, mode, base, draft, settled, messages) VALUES (%s,%s,%s,%s,%s,%s,%s)
               RETURNING *, false AS thinking""",
            (
                actor.name,
                lang,
                "llm" if llm.configured() else "guided",
                base,
                Jsonb(draft.model_dump()),
                settled,
                Jsonb(first),
            ),
        ).fetchone()
    return _show(row)


def delete(actor: Actor, design_id: str) -> None:
    with db.tx() as c:
        _row(c, actor, design_id)
        work.drop(c, "interview", design_id)  # first the job, then the draft, like `_turn`
        c.execute("DELETE FROM designs WHERE id=%s", (design_id,))


def edit(actor: Actor, design_id: str, rev: int, draft: dict, settled: list[str]) -> dict:
    """Save what the person changed on the page. `rev` is the version they were looking at."""
    actor.need("work")
    try:
        new = Draft.model_validate(draft)
    except ValidationError as e:
        raise Invalid(workflow.problems(e)) from None
    with db.tx() as c:
        if _row(c, actor, design_id, lock=True)["rev"] != rev:
            raise Conflict("the draft changed in the meantime")
        row = c.execute(
            f"""UPDATE designs SET draft=%s, settled=%s, rev=rev+1, updated_at=now() WHERE id=%s
               RETURNING *, {THINKING}""",
            (Jsonb(new.model_dump()), sorted(set(settled) & set(grill.TOPICS)), design_id),
        ).fetchone()
    return _show(row)


def say(actor: Actor, design_id: str, text: str | None, mode: str | None = None) -> dict:
    """Answer the last question. Without `text`, try the last answer again, for example after an error."""
    actor.need("work")
    with db.tx() as c:
        row = _row(c, actor, design_id, lock=True)
        if row["thinking"]:
            raise Conflict("Batonlane is still working on your last answer")
        mode = mode or row["mode"]
        if mode == "llm" and not llm.configured():
            mode = "guided"
        messages = row["messages"]
        if text:
            messages = [*messages, {"who": "person", "text": text}]
        else:
            while messages and messages[-1].get("error"):
                messages = messages[:-1]
        if len(messages) > MAX_MESSAGES:
            raise Conflict(
                "this conversation is too long. Publish the workflow, or go on editing it on the page"
            )
        row = c.execute(
            """UPDATE designs SET messages=%s, mode=%s, turn=turn+1, doing=NULL, updated_at=now()
               WHERE id=%s RETURNING *""",
            (Jsonb(messages), mode, design_id),
        ).fetchone()
        if mode == "llm":
            work.add(c, "interview", design_id, actor.name)
    if mode == "guided":
        _turn(row)  # immediate, so the answer to this request already has the next question
    else:
        work.wake()
    return get(actor, design_id)


def _think(job: work.Job) -> None:
    with db.tx() as c:
        row = c.execute("SELECT * FROM designs WHERE id=%s", (job.ref,)).fetchone()
    if row:
        _turn(row, job)


def _lost(c, job: work.Job) -> None:
    said = {"who": "batonlane", "text": "The answer was interrupted several times, so Batonlane stopped trying. The servers' logs may say why.", "options": [], "error": True}  # fmt: skip
    c.execute(
        "UPDATE designs SET messages=messages || %s, rev=rev+1, doing=NULL WHERE id=%s",
        (Jsonb([said]), job.ref),
    )


work.kind("interview", _think, _lost)


def _turn(row: dict, job: work.Job | None = None) -> None:
    """One turn, from the state in `row`. The result counts only if no newer turn has begun."""
    skills, draft = catalog.skills(), Draft.model_validate(row["draft"])
    iv = grill.Interview(draft, skills, set(row["settled"]), row["messages"], row["lang"], row["proposed"])
    turn = None
    try:
        turn = (
            interviewer.ask(iv, Library(row["id"], row["turn"])) if row["mode"] == "llm" else grill.guided(iv)
        )
        said = {
            "who": "batonlane",
            "text": turn.reply.message,
            "options": [o.model_dump() for o in turn.reply.options],
            "asked": turn.asked,
            **({"read": turn.read} if turn.read else {}),
        }
    except llm.ModelError as e:
        log.warning("interview %s: %s", row["id"], e)
        said = {"who": "batonlane", "text": str(e), "options": [], "error": True}
    except Exception:
        log.exception("interview %s failed", row["id"])
        said = {"who": "batonlane", "text": "Something went wrong inside Batonlane. The server's log has the details.", "options": [], "error": True}  # fmt: skip
    with db.tx() as c:
        if job and not work.finish(c, job):
            return
        now = c.execute(
            "SELECT * FROM designs WHERE id=%s AND turn=%s FOR UPDATE", (row["id"], row["turn"])
        ).fetchone()
        if not now:
            return
        draft, settled, proposed = Draft.model_validate(now["draft"]), set(now["settled"]), now["proposed"]
        if turn:
            try:
                draft, settled, proposed = grill.advance(draft, settled, proposed, turn, skills)
            except Invalid as e:  # the person edited the page meanwhile, and the changes no longer fit
                said = {"who": "batonlane", "text": f"Your own edits and my changes do not fit together: {e}", "options": [], "error": True}  # fmt: skip
        c.execute(
            """UPDATE designs SET draft=%s, settled=%s, proposed=%s, messages=%s, rev=rev+1, doing=NULL, updated_at=now()
               WHERE id=%s""",
            (
                Jsonb(draft.model_dump()),
                sorted(settled),
                Jsonb(proposed),
                Jsonb([*now["messages"], said]),
                row["id"],
            ),
        )


def strangers(draft: Draft) -> list[str]:
    """Accounts in the workflow that the company directory does not have. A step for them would never go on."""
    if not config.LDAP_URL:
        return []
    named = dict.fromkeys(
        a
        for s in draft.steps
        for who in (s.assignee, *s.approvers, *s.reviewers)
        for a in workflow.accounts(who)
    )
    try:
        return [a for a in named if not directory.person(a)]
    except Unavailable:  # that must not keep anyone from finishing
        return []


def publish(actor: Actor, design_id: str) -> dict:
    """Finish building: a version to try, and to ask a review for. All of it can be decided without a model."""
    actor.need("work")
    with db.tx() as c:
        row = _row(c, actor, design_id)
        if row["thinking"]:
            raise Conflict("Batonlane is still working on your last answer")
        draft = Draft.model_validate(row["draft"])
        if not draft.name or not draft.steps:
            raise Invalid("a workflow needs a name and at least one step")
        if left := grill.open_points(draft, set(row["settled"])):
            raise Invalid(
                "still open: "
                + ", ".join(p["kind"] + (f" of step '{p['step']}'" if p["step"] else "") for p in left)
            )
        owner = workflow_owner(c, draft.name)
    if unknown := strangers(draft):
        raise Invalid(f"there is no account called: {', '.join(unknown)}. A step for them would wait forever")
    if owner and row["base"] != draft.name:
        raise Conflict(f"there is already a workflow '{draft.name}', by {owner}. Choose another name")
    saved = save_workflow(actor, workflow.dump(draft))
    with db.tx() as c:
        c.execute("DELETE FROM designs WHERE id=%s", (design_id,))
        _event(c, None, None, "design.published", actor, {"design": design_id, "name": saved["name"]})
    return saved
