"""HTTP layer: parse the request, call the service, shape the answer."""

import asyncio
import io
import json
import logging
import tarfile
import threading
import urllib.request
from contextlib import asynccontextmanager
from importlib.resources import files
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import quote

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import (
    accounts,
    catalog,
    config,
    connections,
    db,
    designs,
    directory,
    following,
    helper,
    runs,
    service,
    work,
    workflow,
)
from .errors import BatonlaneError
from .service import Actor
from .workflow import SLUG, Step, Steps

log = logging.getLogger("batonlane")
SKILL_DIR = (
    Path(config.SKILL_DIR) if config.SKILL_DIR else Path(__file__).parents[2] / "skill" / "batonlane-tickets"
)


def _post_webhook(payload: dict) -> None:
    req = urllib.request.Request(
        config.WEBHOOK_URL, json.dumps(payload).encode(), {"Content-Type": "application/json"}
    )
    urllib.request.urlopen(req, timeout=5).close()


def _catalog_forever(stop: threading.Event) -> None:
    """On its own, because a slow git server must not hold up the tickets."""
    while True:
        try:
            catalog.sync()
        except Exception:
            log.exception("reading the shared skills failed")
        if stop.wait(config.CATALOG_SECONDS):
            return


def _tick_forever(stop: threading.Event) -> None:
    while not stop.wait(config.TICK_SECONDS):
        for job in (
            service.expire_leases,
            service.run_schedules,
            service.remind,
            service.drop_uploads,
            runs.tidy,
            following.look,
            lambda: service.send_outbox(_post_webhook),
        ):
            try:
                job()
            except Exception:
                log.exception("scheduler tick failed")


@asynccontextmanager
async def lifespan(_: FastAPI):
    await run_in_threadpool(db.open_pool)
    if config.LDAP_URL.startswith("ldap://") and not config.LDAP_STARTTLS:
        log.warning("BATONLANE_LDAP_URL is not encrypted: passwords cross the network in the clear")
    stop = threading.Event()
    threads = [
        threading.Thread(target=t, args=(stop,), daemon=True)
        for t in (_tick_forever, _catalog_forever, work.dispatch_forever, work.stay_alive)
    ]
    for t in threads:
        t.start()
    yield
    stop.set()
    try:
        await run_in_threadpool(work.close)
    except Exception:
        log.exception("could not hand over the work in progress")  # the others notice it by themselves
    for t in threads:
        await run_in_threadpool(t.join, 10)
    db.close_pool()


app = FastAPI(title="Batonlane", version="0.3.0", lifespan=lifespan)


@app.exception_handler(BatonlaneError)
def _batonlane_error(_: Request, e: BatonlaneError):
    return JSONResponse({"detail": str(e)}, e.status)


@app.exception_handler(psycopg.DataError)
@app.exception_handler(UnicodeEncodeError)
def _not_storable(request: Request, e: Exception):
    """A NUL, which logs from devices contain, half a character, or a number that is far too large."""
    log.warning("%s %s was refused: %s", request.method, request.url.path, e)
    return JSONResponse(
        {"detail": "this contains a character or a number that cannot be stored, such as a NUL. Take it out"},
        422,
    )


@app.exception_handler(RequestValidationError)
def _not_valid(_: Request, e: RequestValidationError):
    """Like FastAPI's own answer, but it can also quote a text with half a character in it."""
    body = json.dumps({"detail": jsonable_encoder(e.errors())})
    return Response(body, 422, media_type="application/json")


COOKIE = "batonlane_session"


def actor(request: Request) -> Actor:
    header, platform = (
        request.headers.get("authorization", ""),
        request.headers.get("x-batonlane-platform", "")[:40],
    )
    if header:
        kind, _, token = header.partition(" ")
        token = token if kind.lower() == "bearer" else ""
    else:
        token = request.cookies.get(COOKIE, "")
        # Another website can make a browser send the cookie, but not this header.
        if token and request.method not in ("GET", "HEAD") and not platform:
            raise HTTPException(403, "the X-Batonlane-Platform header is missing")
    found = token and service.authenticate(token.strip(), platform or None)
    if not found:
        raise HTTPException(401, "missing or unknown token")
    return found


Me = Annotated[Actor, Depends(actor)]
Text = Annotated[str, Field(min_length=1, max_length=4000)]
Slug = Annotated[str, Field(pattern=SLUG)]


class TokenIn(BaseModel):
    principal: Slug
    scopes: list[str] = ["work"]
    projects: list[str] = ["*"]
    label: str = ""


class SignInIn(BaseModel):
    username: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=1, max_length=1000)


class DeviceIn(BaseModel):
    label: str = Field(default="", max_length=100)


class DeviceTokenIn(BaseModel):
    device_code: str = Field(max_length=200)


class SkillIn(BaseModel):
    body: str = Field(max_length=catalog.MAX_BODY)


class DesignIn(BaseModel):
    lang: Literal["en", "zh"] = "en"
    base: str | None = None
    version: int | None = None


class DesignEdit(BaseModel):
    rev: int
    draft: dict
    settled: list[str] = []


class SayIn(BaseModel):
    text: Text


class AgainIn(BaseModel):
    mode: Literal["llm", "guided"] | None = None


# A list is for several files or options. A file is the id of an upload, or a link.
Values = dict[str, str | int | float | bool | list[str] | None]


class CaseIn(BaseModel):
    project: Slug = "default"
    title: str = Field(min_length=1, max_length=200)
    goal: str = Field(default="", max_length=4000)
    workflow: str | None = None
    inputs: Values = {}
    steps: list[Step] | None = None
    external_ref: str | None = Field(default=None, max_length=200)
    trial: int | None = None  # a version of the workflow to try. Only the starter sees the case


class ClaimIn(BaseModel):
    capabilities: list[str] = []
    case: str | None = None
    ttl: int = 4 * 3600
    takeover: bool = False
    wait: int = Field(default=0, ge=0, le=config.MAX_WAIT_SECONDS)


class LeaseIn(BaseModel):
    lease: str


class FillIn(LeaseIn):
    values: Values


class NoteIn(LeaseIn):
    text: Text


class Handoff(BaseModel):
    """What the next person or agent gets. `summary` is the only required part."""

    summary: Text
    decisions: list[Text] = Field(default=[], max_length=20)
    next: list[Text] = Field(default=[], max_length=20)
    risks: list[Text] = Field(default=[], max_length=20)


class DoneIn(LeaseIn):
    handoff: Handoff
    result: str | None = Field(default=None, max_length=100)  # one of the step's results, if it has any
    skill_version: str | None = Field(default=None, max_length=40)


class AskIn(NoteIn):
    options: list[Annotated[str, Field(min_length=1, max_length=200)]] = Field(default=[], max_length=6)


class ConsultIn(BaseModel):
    text: Text
    ticket: str | None = None


class CheckIn(LeaseIn):
    handoff: Handoff


class ReleaseIn(NoteIn):
    after: int = Field(default=0, ge=0, le=30 * 86400)
    to: Slug | None = None


class FailIn(NoteIn):
    retry: bool = True


class ReworkIn(NoteIn):
    target: str


class LinkIn(LeaseIn):
    name: str = Field(min_length=1, max_length=200)
    uri: str = Field(pattern=r"^[a-zA-Z][a-zA-Z0-9+.-]*:", max_length=2000)


class CommentIn(BaseModel):
    text: Text


class DecisionIn(BaseModel):
    approve: bool
    comment: str = Field(default="", max_length=4000)
    back_to: str | None = None  # an earlier ticket, when a result is sent back further than to its author


class ReviewIn(BaseModel):
    reviewer: Slug | None = None  # an account. Left out: anyone who may approve
    note: str = Field(default="", max_length=4000)


class RunIn(BaseModel):
    lang: Literal["en", "zh"] = "en"
    takeover: bool = False


class RunFillIn(BaseModel):
    values: Values


class RunSayIn(BaseModel):
    text: str = Field(min_length=1, max_length=50_000)  # people paste logs


class DecideIn(BaseModel):
    decisions: list[runs.Decision] = Field(min_length=1, max_length=200)


class RunDoneIn(BaseModel):
    handoff: Handoff
    result: str | None = Field(default=None, max_length=100)


class RunBackIn(BaseModel):
    target: str
    text: Text


class ScheduleIn(BaseModel):
    cron: str
    timezone: str = "UTC"
    workflow: str
    project: Slug = "default"
    title: str = Field(min_length=1, max_length=200)
    inputs: Values = {}
    enabled: bool = True


# --- open endpoints: health, dashboard, skill download ---


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/readyz")
def readyz():
    with db.tx() as c:
        c.execute("SELECT 1")
    return {"ok": True}


@app.get("/.well-known/jwks.json")
def public_keys():
    """For the connections: the key that shows a token was signed by this server."""
    return connections.public_keys()


@app.get("/metrics", response_class=PlainTextResponse)
def metrics():
    return "\n".join([service.metrics(), *work.metrics(), ""])


@app.get("/", response_class=HTMLResponse)
def dashboard():
    html = files(__package__).joinpath("web/index.html").read_text()
    csp = "default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'self'; img-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
    return HTMLResponse(html, headers={"Content-Security-Policy": csp, "X-Content-Type-Options": "nosniff"})


def _web_file(name: str, kind: str) -> None:
    @app.get("/" + name, include_in_schema=False)
    def send():
        body = files(__package__).joinpath("web", name).read_text(encoding="utf-8")
        return Response(body, media_type=kind, headers={"Cache-Control": "no-cache"})


_web_file("builder.js", "text/javascript")
_web_file("asks.js", "text/javascript")
_web_file("graph.js", "text/javascript")
_web_file("run.js", "text/javascript")
_web_file("review.js", "text/javascript")
_web_file("guide.js", "text/javascript")
_web_file("batonlane.css", "text/css")
_web_file("icon.svg", "image/svg+xml")


@app.get("/skill.tar.gz")
def skill_archive():
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        tar.add(SKILL_DIR, "batonlane-tickets", filter=lambda i: None if "__pycache__" in i.name else i)
    return Response(buf.getvalue(), media_type="application/gzip")


@app.get("/install.py", response_class=PlainTextResponse)
def installer(request: Request):
    url = config.PUBLIC_URL or str(request.base_url).rstrip("/")
    return (SKILL_DIR / "scripts" / "install.py").read_text().replace('"@BATONLANE_URL@"', json.dumps(url))


# --- signing in ---


@app.get("/v1/auth")
def auth_methods():
    return {"directory": directory.enabled()}


@app.post("/v1/auth/session")
def sign_in(b: SignInIn, response: Response):
    secret = accounts.sign_in(b.username, b.password)
    response.set_cookie(
        COOKIE, secret, max_age=int(config.SESSION_HOURS * 3600), httponly=True, samesite="strict",
        secure=config.PUBLIC_URL.startswith("https://"),
    )  # fmt: skip
    return {"ok": True}


@app.delete("/v1/auth/session")
def sign_out(request: Request, response: Response):
    if secret := request.cookies.get(COOKIE):
        accounts.sign_out(secret)
    response.delete_cookie(COOKIE)
    return {"ok": True}


@app.post("/v1/device", status_code=201)
def device_start(b: DeviceIn, request: Request):
    if not directory.enabled():
        raise HTTPException(404, "this server has no company sign-in. Ask its administrator for a token")
    url = config.PUBLIC_URL or str(request.base_url).rstrip("/")
    started = accounts.device_start(b.label)
    return {**started, "url": f"{url}/#/connect/{started['user_code']}"}


@app.post("/v1/device/token")
def device_token(b: DeviceTokenIn):
    token = accounts.device_finish(b.device_code)
    return {"token": token} if token else JSONResponse({"detail": "not confirmed yet"}, 202)


# --- v1 API ---


@app.get("/v1/me")
def me(a: Me):
    return {"name": a.name, "scopes": sorted(a.scopes), "projects": a.projects, "human": a.human,
            "max_file": config.MAX_ARTIFACT_BYTES}  # fmt: skip


@app.get("/v1/device/{code}")
def device_show(a: Me, code: str):
    return accounts.device_show(a, code)


@app.post("/v1/device/{code}/confirm")
def device_confirm(a: Me, code: str):
    accounts.device_confirm(a, code)
    return {"ok": True}


@app.get("/v1/agents")
def agents(a: Me):
    return accounts.agents(a)


@app.delete("/v1/agents/{agent_id}")
def disconnect(a: Me, agent_id: int):
    accounts.disconnect(a, agent_id)
    return {"ok": True}


@app.get("/v1/people")
def people(a: Me, q: str = ""):
    return accounts.people(a, q[:100])


@app.get("/v1/skills")
def skills(a: Me):
    return catalog.overview(a)


@app.post("/v1/skills", status_code=201)
def publish_skill(a: Me, b: SkillIn):
    return catalog.publish(a, b.body)


@app.get("/v1/skills/{name}")
def skill(a: Me, name: str):
    return catalog.get(name)


@app.get("/v1/skills/{name}/files")
def skill_files(a: Me, name: str):
    return Response(catalog.archive(name), media_type="application/gzip")


@app.delete("/v1/skills/{name}")
def remove_skill(a: Me, name: str):
    catalog.remove(a, name)
    return {"ok": True}


@app.get("/v1/designs")
def my_designs(a: Me):
    return designs.mine(a)


@app.post("/v1/designs", status_code=201)
def new_design(a: Me, b: DesignIn):
    return designs.create(a, b.lang, b.base, b.version)


@app.get("/v1/designs/{did}")
def design(a: Me, did: str):
    return designs.get(a, did)


@app.put("/v1/designs/{did}")
def edit_design(a: Me, did: str, b: DesignEdit):
    return designs.edit(a, did, b.rev, b.draft, b.settled)


@app.delete("/v1/designs/{did}")
def delete_design(a: Me, did: str):
    designs.delete(a, did)
    return {"ok": True}


@app.post("/v1/designs/{did}/say")
def say(a: Me, did: str, b: SayIn):
    return designs.say(a, did, b.text)


@app.post("/v1/designs/{did}/again")
def say_again(a: Me, did: str, b: AgainIn):
    return designs.say(a, did, None, b.mode)


@app.post("/v1/designs/{did}/publish")
def publish(a: Me, did: str):
    return designs.publish(a, did)


@app.post("/v1/tokens", status_code=201)
def create_token(a: Me, b: TokenIn):
    return service.create_token(a, b.principal, b.scopes, b.projects, b.label)


@app.delete("/v1/tokens/{principal}")
def revoke_tokens(a: Me, principal: str):
    return {"revoked": service.revoke_tokens(a, principal)}


@app.get("/v1/cases")
def cases(a: Me, state: str | None = None):
    return service.list_cases(a, state)


@app.post("/v1/cases", status_code=201)
def create_case(a: Me, b: CaseIn):
    steps = _steps(b.steps) if b.steps else None
    cid = service.create_case(
        a, project=b.project, title=b.title, goal=b.goal, workflow_name=b.workflow, inputs=b.inputs, steps=steps,
        external_ref=b.external_ref, trial=b.trial,
    )  # fmt: skip
    return service.context(a, cid)


def _steps(steps: list[Step]) -> list[Step]:
    try:
        return Steps(steps=steps).steps
    except ValueError as e:
        raise HTTPException(422, str(e)) from None


@app.get("/v1/cases/{case_id}")
def case(a: Me, case_id: str):
    case = service.context(a, case_id)
    if a.human:  # which of them can this person do on the web page?
        for t in case["tickets"]:
            holder = t["lease_owner"] if t["state"] == "running" else t["assignee"]
            mine = holder == a.name or not holder and (not t["candidates"] or a.name in t["candidates"])
            if t["state"] in ("ready", "running") and mine:
                t["not_here"] = runs.why_not(t, case["project"])
    return case


@app.get("/v1/cases/{case_id}/events")
def case_events(a: Me, case_id: str, after: int = 0):
    return service.events(a, case_id, after)


@app.post("/v1/cases/{case_id}/cancel")
def cancel(a: Me, case_id: str, b: CommentIn):
    service.cancel_case(a, case_id, b.text)
    return {"state": "cancelled"}


@app.post("/v1/cases/{case_id}/tickets", status_code=201)
def add_ticket(a: Me, case_id: str, b: Step):
    return service.get_ticket(a, service.add_ticket(a, case_id, b))


@app.post("/v1/claim")
async def claim_next(a: Me, b: ClaimIn, request: Request):
    """The next ticket this worker can do, or 204. `wait` holds the request open until one appears."""
    end = asyncio.get_running_loop().time() + b.wait
    while True:
        got = await run_in_threadpool(
            service.claim, a, capabilities=b.capabilities, ttl=b.ttl, case_id=b.case
        )
        if got:
            return got
        if asyncio.get_running_loop().time() >= end or await request.is_disconnected():
            return Response(status_code=204)
        await asyncio.sleep(1)


@app.get("/v1/tickets")
def tickets(
    a: Me, state: Annotated[list[str] | None, Query()] = None, mine: bool = False,
):  # fmt: skip
    active = ["ready", "running", "waiting", "review", "approval", "failed"]
    rows = service.list_tickets(a, state or active, mine)
    if mine:  # may they be done on the web page?
        for t in rows:
            t["not_here"] = runs.why_not(t, t["project"])
    return rows


@app.get("/v1/tickets/{tid}")
def ticket(a: Me, tid: str):
    return service.get_ticket(a, tid)


@app.post("/v1/tickets/{tid}/claim")
def claim_one(a: Me, tid: str, b: ClaimIn):
    return service.claim(a, capabilities=b.capabilities, ttl=b.ttl, ticket_id=tid, takeover=b.takeover)


@app.post("/v1/tickets/{tid}/run")
def start_run(a: Me, tid: str, b: RunIn):
    """Do this step on the web page, or go on with it there. Everything about runs is only for people in a browser."""
    return runs.start(a, tid, b.lang, b.takeover)


@app.get("/v1/runs")
def my_runs(a: Me):
    return runs.mine(a)


@app.get("/v1/runs/{rid}")
def run(a: Me, rid: str):
    return runs.get(a, rid)


@app.get("/v1/runs/{rid}/calls/{n}", response_class=PlainTextResponse)
def run_result(a: Me, rid: str, n: int):
    return runs.result(a, rid, n)


@app.post("/v1/runs/{rid}/say")
def run_say(a: Me, rid: str, b: RunSayIn):
    return runs.say(a, rid, b.text)


@app.post("/v1/runs/{rid}/fill")
def run_fill(a: Me, rid: str, b: RunFillIn):
    """What the person entered and uploaded for this step. The agent goes on with it."""
    return runs.fill(a, rid, b.values)


@app.post("/v1/runs/{rid}/again")
def run_again(a: Me, rid: str):
    return runs.again(a, rid)


@app.post("/v1/runs/{rid}/stop")
def run_stop(a: Me, rid: str):
    return runs.stop(a, rid)


@app.post("/v1/runs/{rid}/decide")
def run_decide(a: Me, rid: str, b: DecideIn):
    return runs.decide(a, rid, b.decisions)


@app.post("/v1/runs/{rid}/done")
def run_done(a: Me, rid: str, b: RunDoneIn):
    return {"state": runs.done(a, rid, b.handoff.model_dump(), b.result)}


@app.put("/v1/runs/{rid}/files/{name}", status_code=201)
async def run_file(a: Me, rid: str, name: str, request: Request):
    return await run_in_threadpool(runs.attach, a, rid, name, await _upload(request))


@app.post("/v1/runs/{rid}/back")
def run_back(a: Me, rid: str, b: RunBackIn):
    """The person sends the work back to an earlier step."""
    return {"new_tickets": runs.back(a, rid, b.target, b.text)}


@app.post("/v1/runs/{rid}/leave")
def run_leave(a: Me, rid: str, b: CommentIn):
    runs.leave(a, rid, b.text)
    return {"ok": True}


@app.post("/v1/tickets/{tid}/heartbeat")
def heartbeat(a: Me, tid: str, b: LeaseIn):
    return service.heartbeat(a, tid, b.lease)


@app.post("/v1/tickets/{tid}/note")
def note(a: Me, tid: str, b: NoteIn):
    service.note(a, tid, b.lease, b.text)
    return {"ok": True}


@app.post("/v1/tickets/{tid}/fill")
def fill(a: Me, tid: str, b: FillIn):
    return {"answers": service.fill(a, tid, b.lease, b.values)}


@app.post("/v1/tickets/{tid}/done")
def done(a: Me, tid: str, b: DoneIn):
    return {"state": service.complete(a, tid, b.lease, b.handoff.model_dump(), b.skill_version, b.result)}


@app.post("/v1/tickets/{tid}/check", status_code=201)
def check_handoff(a: Me, tid: str, b: CheckIn):
    """Start reading a handoff before it is final. Without an `id` there is nothing to wait for."""
    return {"id": helper.check_handoff(a, tid, b.lease, b.handoff.model_dump())}


@app.post("/v1/consults", status_code=201)
def consult(a: Me, b: ConsultIn):
    return {"id": helper.consult(a, b.text, b.ticket)}


@app.get("/v1/consults/{qid}")
async def consult_answer(
    a: Me, qid: str, request: Request, wait: Annotated[int, Query(ge=0, le=config.MAX_WAIT_SECONDS)] = 0
):
    end = asyncio.get_running_loop().time() + wait
    while True:
        got = await run_in_threadpool(helper.get, a, qid)
        late = asyncio.get_running_loop().time() >= end
        if got["state"] != "thinking" or late or await request.is_disconnected():
            return got
        await asyncio.sleep(0.5)


@app.post("/v1/tickets/{tid}/ask")
def ask(a: Me, tid: str, b: AskIn):
    service.ask(a, tid, b.lease, b.text, b.options)
    return {"state": "waiting"}


@app.post("/v1/tickets/{tid}/release")
def release(a: Me, tid: str, b: ReleaseIn):
    service.release(a, tid, b.lease, b.text, b.after, b.to)
    return {"state": "ready"}


@app.post("/v1/tickets/{tid}/fail")
def fail(a: Me, tid: str, b: FailIn):
    return {"state": service.fail(a, tid, b.lease, b.text, b.retry)}


@app.post("/v1/tickets/{tid}/rework")
def rework(a: Me, tid: str, b: ReworkIn):
    return {"state": "superseded", "new_tickets": service.rework(a, tid, b.lease, b.target, b.text)}


@app.post("/v1/tickets/{tid}/links", status_code=201)
def add_link(a: Me, tid: str, b: LinkIn):
    return service.add_artifact(a, tid, b.lease, b.name, uri=b.uri)


@app.put("/v1/tickets/{tid}/files/{name}", status_code=201)
async def add_file(a: Me, tid: str, name: str, lease: str, request: Request):
    body = await _upload(request)
    return await run_in_threadpool(service.add_artifact, a, tid, lease, name[:200], content=body)


async def _upload(request: Request) -> bytes:
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > config.MAX_ARTIFACT_BYTES:
            raise HTTPException(413, "file is too large, attach a link instead")
    return bytes(body)


@app.put("/v1/uploads/{name}", status_code=201)
async def add_upload(a: Me, name: str, request: Request):
    """A file for the start of a workflow or for a field of a step. The answer has the id to give there."""
    return await run_in_threadpool(service.add_upload, a, name[:200], await _upload(request))


@app.get("/v1/artifacts/{aid}")
def artifact(a: Me, aid: str):
    x = service.get_artifact(a, aid)
    if x["uri"]:
        return {"uri": x["uri"]}
    disposition = f"attachment; filename*=UTF-8''{quote(x['name'], safe='')}"
    return Response(
        x["content"], media_type="application/octet-stream", headers={"Content-Disposition": disposition}
    )


@app.post("/v1/tickets/{tid}/decision")
def decision(a: Me, tid: str, b: DecisionIn):
    return {"state": service.decide(a, tid, b.approve, b.comment, b.back_to)}


@app.post("/v1/tickets/{tid}/answer")
def answer(a: Me, tid: str, b: CommentIn):
    service.answer(a, tid, b.text)
    return {"state": "ready"}


@app.post("/v1/tickets/{tid}/retry")
def retry(a: Me, tid: str, b: CommentIn):
    return {"state": service.override(a, tid, "retry", b.text)}


@app.post("/v1/tickets/{tid}/skip")
def skip(a: Me, tid: str, b: CommentIn):
    return {"state": service.override(a, tid, "skip", b.text)}


@app.post("/v1/tickets/{tid}/suggest", status_code=201)
def suggest(a: Me, tid: str, b: CommentIn):
    service.suggest(a, tid, b.text)
    return {"ok": True}


@app.get("/v1/suggestions")
def suggestions(a: Me, workflow: str | None = None):
    return service.suggestions(a, workflow)


@app.post("/v1/suggestions/{sid}/close")
def close_suggestion(a: Me, sid: int):
    service.close_suggestion(a, sid)
    return {"ok": True}


@app.get("/v1/workflows")
def workflows(a: Me):
    rows = service.table(a, "workflows")
    for w in rows:
        if w["state"] == "active" or w["version"] == w["archived_version"] or w["created_by"] == a.name:
            w["about"] = _about(w["source"])
    return rows


@app.post("/v1/workflows", status_code=201)
async def save_workflow(a: Me, request: Request):
    body = await request.body()
    if len(body) > 500_000:
        raise HTTPException(413, "workflow file is too large")
    return await run_in_threadpool(service.save_workflow, a, body.decode("utf-8", "replace"))


@app.post("/v1/workflows/{name}/{version}/activate")
def activate(a: Me, name: str, version: int):
    service.activate_workflow(a, name, version)
    return {"state": "active"}


@app.post("/v1/workflows/{name}/archive")
def archive_workflow(a: Me, name: str):
    service.archive_workflow(a, name)
    return {"ok": True}


@app.post("/v1/workflows/{name}/restore")
def restore_workflow(a: Me, name: str):
    service.restore_workflow(a, name)
    return {"ok": True}


@app.delete("/v1/workflows/{name}")
def delete_workflow(a: Me, name: str):
    """For good. Only a workflow that is archived."""
    service.delete_workflow(a, name)
    return {"ok": True}


@app.delete("/v1/workflows/{name}/drafts")
def delete_drafts(a: Me, name: str):
    """The caller's own versions that were never open to others."""
    service.delete_drafts(a, name)
    return {"ok": True}


@app.get("/v1/reviews")
def reviews(a: Me):
    """Versions of workflows that wait for a review, and what was decided about the others."""
    rows = service.reviews(a)
    for r in rows:
        r["about"] = _about(r.pop("source"))
        old = r.pop("base_source")
        r["before"] = _about(old) if old else None
    return rows


def _about(source: str) -> dict:
    wf = workflow.parse(source)
    # `inputs` stays a list of names, which clients from before there were other fields rely on.
    return wf.model_dump(include={"title", "description", "steps"}) | {
        "inputs": [i.name for i in wf.inputs],
        "fields": [dict(i) for i in wf.inputs],
    }


@app.post("/v1/workflows/{name}/{version}/review", status_code=201)
def ask_review(a: Me, name: str, version: int, b: ReviewIn):
    service.ask_review(a, name, version, b.reviewer, b.note)
    return {"ok": True}


@app.delete("/v1/workflows/{name}/{version}/review")
def withdraw_review(a: Me, name: str, version: int):
    service.withdraw_review(a, name, version)
    return {"ok": True}


@app.post("/v1/workflows/{name}/{version}/decision")
def decide_review(a: Me, name: str, version: int, b: DecisionIn):
    service.decide_review(a, name, version, b.approve, b.comment)
    return {"ok": True}


@app.get("/v1/schedules")
def schedules(a: Me):
    return service.table(a, "schedules")


@app.put("/v1/schedules/{name}")
def put_schedule(a: Me, name: str, b: ScheduleIn):
    return service.put_schedule(a, {"name": name, **b.model_dump()})


@app.get("/v1/resources")
def resources(a: Me):
    return service.table(a, "resources")


@app.put("/v1/resources/{name}")
def put_resource(a: Me, name: str, capacity: int):
    if capacity < 0:
        raise HTTPException(422, "capacity cannot be negative")
    service.put_resource(a, name, capacity)
    return {"name": name, "capacity": capacity}
