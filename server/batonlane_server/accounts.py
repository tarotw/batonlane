"""Who is signed in: browser sessions from the directory, and connecting the agents on someone's machine.

A browser session may approve. The token an agent gets only ever has the 'work' scope, so an agent
cannot approve its own work, even though it works under the name of the person who connected it.
"""

import re
import secrets

from . import config, db, directory
from .errors import Forbidden, Invalid, NotFound, TooMany
from .service import SCOPES, Actor, _event, _hash
from .workflow import SLUG

RESERVED = {"admin", "batonlane-scheduler"}  # names Batonlane uses itself in the history
TRIES, WINDOW = 5, "5 minutes"
CODE_LETTERS = "BCDFGHJKLMNPQRSTVWXZ"  # no vowels, so no words, and nothing that looks like a digit


def role(groups: set[str]) -> tuple[list[str], list[str]]:
    """Scopes and projects from BATONLANE_LDAP_ROLES. Every rule that fits adds to the result."""
    fits = [r for r in config.LDAP_ROLES if r["group"] == "*" or r["group"].lower() in groups]
    scopes = {s for r in fits for s in r.get("scopes", ["work"])}
    if not scopes <= SCOPES:
        raise Invalid(f"BATONLANE_LDAP_ROLES has unknown scopes: {', '.join(sorted(scopes - SCOPES))}")
    return sorted(scopes), sorted({p for r in fits for p in r.get("projects", ["*"])})


def sign_in(username: str, password: str) -> str:
    """Check the password with the directory and return the secret for a new browser session."""
    if not directory.enabled():
        raise NotFound("signing in with a company account is not set up")
    username = directory.account(username)
    with db.tx() as c:
        c.execute("DELETE FROM login_failures WHERE at < now() - interval '1 day'")
        n = c.execute(
            "SELECT count(*) AS n FROM login_failures WHERE username=%s AND at > now() - %s::interval",
            (username, WINDOW),
        ).fetchone()["n"]
    if n >= TRIES:  # stop before the directory locks the account
        raise TooMany("Too many wrong passwords. Wait five minutes and try again.")
    person = directory.sign_in(username, password)
    if not person:
        with db.tx() as c:
            c.execute("INSERT INTO login_failures(username) VALUES (%s)", (username,))
        raise Forbidden("The account or the password is wrong.")
    if not re.fullmatch(SLUG, person.username) or person.username in RESERVED:
        raise Forbidden(f"Batonlane cannot use the account name '{person.username}'.")
    scopes, projects = role(person.groups)
    if not scopes:
        raise Forbidden("Your account is fine, but you are not in a group that may use Batonlane.")
    secret = "batonlane_s_" + secrets.token_urlsafe(32)
    with db.tx() as c:
        c.execute("DELETE FROM login_failures WHERE username=%s", (username,))
        c.execute("DELETE FROM tokens WHERE kind='session' AND expires_at < now()")
        c.execute(
            """INSERT INTO tokens(token_hash, principal, label, scopes, projects, kind, expires_at)
               VALUES (%s,%s,%s,%s,%s,'session', now() + make_interval(secs => %s))""",
            (_hash(secret), person.username, person.name, scopes, projects, config.SESSION_HOURS * 3600),
        )
        _event(c, None, None, "person.signed_in", Actor(person.username, set(scopes)), {"scopes": scopes})
    return secret


def sign_out(secret: str) -> None:
    with db.tx() as c:
        c.execute("DELETE FROM tokens WHERE token_hash=%s AND kind='session'", (_hash(secret),))


def still(username: str) -> tuple[list[str], list[str]]:
    """Scopes and projects of someone who is not at the page just now. Empty when they may not use Batonlane any more."""
    if directory.enabled():
        person = directory.person(username)
        return role(person.groups) if person else ([], [])
    with db.tx() as c:
        rows = c.execute(
            """SELECT scopes, projects FROM tokens WHERE principal=%s AND kind='session' AND revoked_at IS NULL
                 AND (expires_at IS NULL OR expires_at > now())""",
            (username,),
        ).fetchall()
    return sorted({s for r in rows for s in r["scopes"]}), sorted({p for r in rows for p in r["projects"]})


def need_person(actor: Actor) -> None:
    if not actor.human:
        raise Forbidden("only a person who is signed in on the web page can do this")


def device_start(label: str) -> dict:
    """An agent's machine asks to be connected. Its owner confirms the short code in the browser."""
    device = secrets.token_urlsafe(32)
    code = "".join(secrets.choice(CODE_LETTERS) for _ in range(8))
    code = f"{code[:4]}-{code[4:]}"
    with db.tx() as c:
        c.execute("DELETE FROM device_logins WHERE expires_at < now()")
        c.execute(
            "INSERT INTO device_logins VALUES (%s,%s,%s,NULL,NULL, now() + interval '15 minutes')",
            (_hash(device), code, label),
        )
    return {"device_code": device, "user_code": code}


def device_show(actor: Actor, code: str) -> dict:
    need_person(actor)
    with db.tx() as c:
        row = c.execute(
            "SELECT user_code, label, principal FROM device_logins WHERE user_code=%s AND expires_at > now()",
            (code.upper(),),
        ).fetchone()
    if not row:
        raise NotFound("this code does not exist or is too old")
    return {"code": row["user_code"], "label": row["label"], "connected": bool(row["principal"])}


def device_confirm(actor: Actor, code: str) -> None:
    need_person(actor)
    actor.need("work")
    with db.tx() as c:
        if not c.execute(
            """UPDATE device_logins SET principal=%s, projects=%s
               WHERE user_code=%s AND principal IS NULL AND expires_at > now()""",
            (actor.name, actor.projects, code.upper()),
        ).rowcount:
            raise NotFound("this code does not exist, was used, or is too old")


def device_finish(device: str) -> str | None:
    """The agent's token, once. None while its owner has not confirmed yet."""
    with db.tx() as c:
        row = c.execute(
            "SELECT * FROM device_logins WHERE device_hash=%s AND expires_at > now() FOR UPDATE",
            (_hash(device),),
        ).fetchone()
        if not row:
            raise NotFound("this login does not exist or is too old. Start again")
        if not row["principal"]:
            return None
        c.execute("DELETE FROM device_logins WHERE device_hash=%s", (row["device_hash"],))
        token = "batonlane_" + secrets.token_urlsafe(32)
        c.execute(
            """INSERT INTO tokens(token_hash, principal, label, scopes, projects, kind, expires_at)
               VALUES (%s,%s,%s,'{work}',%s,'agent', now() + make_interval(secs => %s))""",
            (_hash(token), row["principal"], row["label"], row["projects"], config.AGENT_TOKEN_DAYS * 86400),
        )
        who = Actor(row["principal"], {"work"})
        _event(c, None, None, "agent.connected", who, {"label": row["label"]})
        return token


def agents(actor: Actor) -> list[dict]:
    with db.tx() as c:
        return c.execute(
            """SELECT id, label, created_at, expires_at FROM tokens
               WHERE principal=%s AND kind='agent' AND revoked_at IS NULL AND expires_at > now() ORDER BY id DESC""",
            (actor.name,),
        ).fetchall()


def disconnect(actor: Actor, agent_id: int) -> None:
    need_person(actor)
    with db.tx() as c:
        if not c.execute(
            "UPDATE tokens SET revoked_at=now() WHERE id=%s AND principal=%s AND kind='agent' AND revoked_at IS NULL",
            (agent_id, actor.name),
        ).rowcount:
            raise NotFound("no such connection")
        _event(c, None, None, "agent.disconnected", actor, {"id": agent_id})


def people(actor: Actor, text: str) -> list[dict]:
    actor.need("work")
    text = text.strip()
    if len(text) < 2:
        return []
    if directory.enabled():
        return [p for p in directory.search(text) if re.fullmatch(SLUG, p["username"])]
    with db.tx() as c:
        rows = c.execute(
            """SELECT DISTINCT principal FROM tokens WHERE revoked_at IS NULL AND position(lower(%s) in principal) > 0
               ORDER BY 1 LIMIT 8""",
            (text,),
        ).fetchall()
    return [{"username": r["principal"], "name": ""} for r in rows]
