"""Fields and files: what a workflow and a step ask for, from the interview to the agent that uses it."""

import base64
import io
import re
import subprocess
import uuid
import zipfile

import openpyxl
import psycopg
import pytest
from batonlane_server import asks, config, db, grill, reading, service, workflow
from batonlane_server.asks import Ask
from batonlane_server.errors import Invalid
from playwright.sync_api import expect

from .conftest import ADMIN_DSN
from .test_builder_page import page_as  # noqa: F401  a fixture
from .test_cli import batonlane  # noqa: F401  a fixture
from .test_grill import talk
from .test_runs import HAND_OVER, lab, lab_server, person, settled  # noqa: F401  fixtures

FLOW = """
name: {name}
title: 規格驗證
inputs:
  - build
  - {{name: spec, label: 規格書, type: file, accept: [.txt, .xlsx], many: true, help: 從 DMS 下載}}
  - {{name: lab, type: choice, options: [Hsinchu, Taipei], required: false}}
steps:
  - key: check
    title: Check {{{{spec}}}} for {{{{build}}}}
    instructions: At {{{{lab}}}}. Later see {{{{log}}}}
    assignee: "@starter"
  - key: measure
    title: Measure
    needs: [check]
    by: person
    asks:
      - {{name: log, label: Bench log, type: file}}
      - {{name: loss, type: number}}
      - {{name: remark, type: lines, required: false}}
"""


def upload(u, name, data=b"hello"):
    r = u.api.put(f"/v1/uploads/{name}", content=data, headers=u.headers)
    assert r.status_code == 201, r.text
    return r.json()["id"]


@pytest.fixture
def flow(admin):
    name = "spec-" + uuid.uuid4().hex[:6]
    r = admin.api.post("/v1/workflows", content=FLOW.format(name=name).encode(), headers=admin.headers)
    assert r.status_code == 201, r.text
    admin("POST", f"/workflows/{name}/1/activate")
    return name


# --- what a field is ---


def test_a_plain_name_stays_what_it_was():
    wf = workflow.parse("name: x\ninputs: [build]\nsteps: [{key: a, title: '{{build}}'}]")
    assert wf.model_dump()["inputs"] == ["build"]
    assert "inputs:\n- build\n" in workflow.dump(workflow.Draft.model_validate(wf.model_dump()))
    typed = workflow.parse(FLOW.format(name="x"))
    again = workflow.parse(workflow.dump(workflow.Draft.model_validate(typed.model_dump())))
    assert again == typed


@pytest.mark.parametrize(
    "field, value, kept",
    [
        ({"type": "number"}, "3.5", "3.5"),
        ({"type": "number"}, "nan", None),
        ({"type": "date"}, "2026-12-30", "2026-12-30"),
        ({"type": "date"}, "30.12.", None),
        ({"options": ["a", "b, c"]}, "b, c", "b, c"),
        ({"options": ["a", "b"]}, "c", None),
        ({"options": ["a", "b", "c"], "many": True}, "c, a", "a, c"),
        ({"type": "file"}, "U-1", ["U-1"]),
        ({"type": "file"}, "https://dms/spec", ["https://dms/spec"]),
        ({"type": "file"}, r"\\server\share\my spec.pdf", [r"\\server\share\my spec.pdf"]),
        ({"type": "file"}, "spec.pdf", None),
        ({"type": "file"}, ["U-1", "U-2"], None),
        ({"type": "text"}, ["a"], None),
    ],
)
def test_values_have_to_fit(field, value, kept):
    a = Ask(name="x", **field)
    if kept is None:
        with pytest.raises(Invalid):
            asks.check(a, value)
    else:
        assert asks.check(a, value) == kept


@pytest.mark.parametrize(
    "text, wrong",
    [
        (
            "inputs: [{name: a, type: choice, options: [x]}]\nsteps: [{key: s, title: S}]",
            "at least two options",
        ),
        ("inputs: [{name: a, accept: ['image/*']}]\nsteps: [{key: s, title: S}]", "endings of files"),
        ("inputs: [log]\nsteps: [{key: s, title: S, asks: [log]}]", "at the start and again"),
        ("steps: [{key: s, title: S, asks: [log, log]}]", "two inputs called"),
        ("steps: [{key: s, title: S, asks: [my log]}]", "letters, digits"),
    ],
)
def test_a_workflow_with_a_wrong_field_is_refused(text, wrong):
    with pytest.raises(Invalid, match=wrong):
        workflow.parse("name: x\n" + text)


# --- the interview ---


def test_the_model_writes_down_a_file():
    draft = grill.apply(workflow.Draft(), [
        grill.Change(op="step", key="a", title="A", asks=[{"name": "log", "type": "file"}]),
        grill.Change(op="workflow", inputs=["build", {"name": "spec", "label": "規格書", "accept": ["PDF"]}]),
    ], [])  # fmt: skip
    assert [(i.name, i.type, i.accept) for i in draft.inputs] == [
        ("build", "text", []),
        ("spec", "file", [".pdf"]),
    ]
    # Named again without its type, it stays a file.
    again = grill.apply(draft, [grill.Change(op="workflow", inputs=["spec", "who"])], [])
    assert [(i.name, i.type) for i in again.inputs] == [("spec", "file"), ("who", "text")]
    assert again.steps[0].asks[0].type == "file"
    text = grill.apply(again, [grill.Change(op="workflow", inputs=[{"name": "spec", "type": "text"}])], [])
    assert text.inputs[0].type == "text"  # said on purpose
    assert '"type": "file"' in grill.situation(grill.Interview(again, []))


def test_without_a_model_files_are_understood_too():
    say = grill.SAY["zh"]
    iv, _ = talk(
        ["測試", "看規格", say["hand"], say["who_me"], "build、規格書（檔案）、bench log 檔、截止日（日期）"],
        lang="zh",
    )
    assert [(i.name, i.type) for i in iv.draft.inputs] == [
        ("build", "text"), ("規格書", "file"), ("bench_log_檔", "file"), ("截止日", "date"),
    ]  # fmt: skip


# --- the server ---


def test_from_the_start_to_the_last_step(flow, user, admin):
    u, other = user(), user()
    start = {"title": "t", "workflow": flow}
    assert "spec" in u("POST", "/cases", {**start, "inputs": {"build": "B7"}}, 422)["detail"]
    a, b = upload(u, "規格.txt"), upload(u, "b.xlsx")
    refused = other("POST", "/cases", {**start, "inputs": {"build": "B7", "spec": a}}, 422)
    assert "no uploaded file" in refused["detail"]  # an upload belongs to whoever made it
    bad = upload(u, "c.exe")
    assert (
        "not c.exe" in u("POST", "/cases", {**start, "inputs": {"build": "B7", "spec": bad}}, 422)["detail"]
    )

    c = u(
        "POST",
        "/cases",
        {**start, "inputs": {"build": "B7", "spec": [a, b, "https://dms/x/old%20spec.txt?v=1"]}},
        201,
    )
    files = {f["name"]: f for f in c["artifacts"]}
    assert set(files) == {"規格.txt", "b.xlsx", "old spec.txt"}
    assert all(f["ticket_id"] is None and f["input"] == "spec" and not f["outdated"] for f in files.values())
    first, second = c["tickets"]
    assert files["規格.txt"]["id"] in c["inputs"]["spec"] and files["規格.txt"]["id"] in first["title"]
    detail = u("GET", f"/tickets/{first['id']}")
    assert detail["instructions"] == "At -. Later see (Bench log: Measure)"
    assert u.api.get(f"/v1/artifacts/{files['規格.txt']['id']}", headers=u.headers).content == b"hello"
    # An upload is used once, and what failed before is still there.
    assert (
        "no uploaded file"
        in u("POST", "/cases", {**start, "inputs": {"build": "B7", "spec": a}}, 422)["detail"]
    )

    got = u("POST", f"/tickets/{first['id']}/claim", {})
    u("POST", f"/tickets/{first['id']}/done", {"lease": got["lease"], "handoff": {"summary": "ok"}})
    tid = second["id"]
    lease = u("POST", f"/tickets/{tid}/claim", {})["lease"]
    done = {"lease": lease, "handoff": {"summary": "measured"}}
    assert "log, loss" in u("POST", f"/tickets/{tid}/done", done, 422)["detail"]

    def fill(status=200, **values):
        return u("POST", f"/tickets/{tid}/fill", {"lease": lease, "values": values}, status)

    assert "has to be a number" in fill(422, loss="high")["detail"]
    assert "does not ask for: other" in fill(422, other="x")["detail"]
    fill(loss="3.2", log=upload(u, "run1.log"), remark="warm")
    now = fill(log=upload(u, "run2.log"), remark="")["answers"]
    assert now["loss"] == "3.2" and "run2.log" in now["log"] and "remark" not in now
    u("POST", f"/tickets/{tid}/done", done)
    c = u("GET", f"/cases/{c['id']}")
    logs = {f["name"]: f["outdated"] for f in c["artifacts"] if f["ticket_id"] == tid}
    assert logs == {"run1.log": True, "run2.log": False}
    assert c["state"] == "done" and c["tickets"][1]["answers"]["loss"] == "3.2"


def test_a_step_that_is_done_again_can_use_the_old_file(case, user):
    w, _, ids = case([
        {"key": "a", "title": "A", "asks": [{"name": "log", "type": "file"}]},
        {"key": "b", "title": "B", "needs": ["a"]},
    ])  # fmt: skip

    def take(tid):
        return w("POST", f"/tickets/{tid}/claim", {})["lease"]

    lease = take(ids["a"])
    w("POST", f"/tickets/{ids['a']}/fill", {"lease": lease, "values": {"log": upload(w, "x.log")}})
    w("POST", f"/tickets/{ids['a']}/done", {"lease": lease, "handoff": {"summary": "s"}})
    new = w(
        "POST", f"/tickets/{ids['b']}/rework", {"lease": take(ids["b"]), "target": ids["a"], "text": "no"}
    )
    tid = new["new_tickets"][0]
    t = w("GET", f"/tickets/{tid}")
    assert t["answers"] == {} and t["asks"][0]["name"] == "log"
    old = t["previous"]["artifacts"][0]
    assert old["input"] == "log"
    stranger, _, theirs = case([{"key": "a", "title": "A", "asks": [{"name": "log", "type": "file"}]}])
    lease = stranger("POST", f"/tickets/{theirs['a']}/claim", {})["lease"]
    body = {"lease": lease, "values": {"log": old["id"]}}
    assert "no uploaded file" in stranger("POST", f"/tickets/{theirs['a']}/fill", body, 422)["detail"]
    lease = take(tid)
    now = w("POST", f"/tickets/{tid}/fill", {"lease": lease, "values": {"log": old["id"]}})
    assert "x.log" in now["answers"]["log"] and old["id"] not in now["answers"]["log"]


def test_an_unattended_worker_leaves_it_to_a_person(case):
    w, _, ids = case([{"key": "a", "title": "A", "asks": ["result"]}])
    w.headers["X-Batonlane-Platform"] = "opencode-runner"
    w("POST", "/claim", {}, 204)
    assert "a person has to give" in w("POST", f"/tickets/{ids['a']}/claim", {}, 409)["detail"]
    w.headers["X-Batonlane-Platform"] = "opencode"
    assert w("POST", "/claim", {})["ticket"]["id"] == ids["a"]


def test_uploads_have_limits(user, monkeypatch):
    u = user()
    monkeypatch.setattr(config, "MAX_ARTIFACT_BYTES", 10)
    assert u.api.put("/v1/uploads/x", content=b"x" * 11, headers=u.headers).status_code == 413
    monkeypatch.setattr(config, "MAX_WAITING_UPLOADS", 1)
    old = upload(u, "x")
    assert u.api.put("/v1/uploads/x", content=b"x", headers=u.headers).status_code == 409
    with db.tx() as c:
        c.execute("UPDATE uploads SET created_at = now() - interval '25 hours' WHERE id=%s", (old,))
    assert service.drop_uploads() == 1
    upload(u, "x")


def test_an_installed_server_can_be_updated():
    """The tables of the version before files, with work in them, and then this version's schema on top. Twice, because
    every start runs it."""
    was = subprocess.run(
        ["git", "show", "2ce0ac7:server/batonlane_server/schema.sql"],
        capture_output=True,
        text=True,
        check=False,
    )
    if was.returncode:
        pytest.skip("needs the history of the repository")
    from importlib.resources import files

    now = files("batonlane_server").joinpath("schema.sql").read_text()
    name = "batonlane_old_" + uuid.uuid4().hex[:8]
    with psycopg.connect(ADMIN_DSN, autocommit=True) as c:
        c.execute(f"CREATE DATABASE {name}")
    try:
        with psycopg.connect(ADMIN_DSN.rsplit("/", 1)[0] + "/" + name, autocommit=True) as c:
            c.execute(was.stdout)
            c.execute(
                "INSERT INTO cases(project, title, created_by, inputs) VALUES ('p','t','ann','{\"build\": \"B7\"}')"
            )
            c.execute("INSERT INTO tickets(case_id, key, title, state) VALUES ('C-1','a','A','ready')")
            c.execute(
                "INSERT INTO artifacts(case_id, ticket_id, name, content, created_by) VALUES ('C-1','T-1','f','x','ann')"
            )
            draft = '{"name": "w", "inputs": ["build"], "steps": [{"key": "a", "title": "A"}]}'
            c.execute("INSERT INTO designs(owner, lang, mode, draft) VALUES ('ann','zh','llm',%s)", (draft,))
            c.execute(
                """INSERT INTO workflows(name, version, state, source, created_by) VALUES
                   ('w',1,'retired','x','ann'), ('w',2,'active','x','bob')"""
            )
            c.execute(now)
            c.execute(now)
            sql = f"SELECT {service.OWNER} FROM workflows w WHERE state='active'"
            assert c.execute(sql).fetchall() == [("ann",)]
            assert c.execute("SELECT asks, answers FROM tickets").fetchone() == ([], {})
            assert c.execute("SELECT name, input, replaced FROM artifacts").fetchone() == ("f", None, False)
            kept = c.execute("SELECT draft FROM designs").fetchone()[0]
            assert workflow.Draft.model_validate(kept).inputs == [Ask(name="build")]
    finally:
        with psycopg.connect(ADMIN_DSN, autocommit=True) as c:
            c.execute(f"DROP DATABASE {name} WITH (FORCE)")


# --- the command line, which OpenCode and the others use ---


def test_an_agent_gives_files_with_the_client(flow, user, batonlane):  # noqa: F811
    u = user(projects=["files-client"])  # `next` must not find what other tests left behind
    me = batonlane(u)
    assert "spec (file)" in me("workflows")
    said = me("start", flow, "build=B7", code=1)
    assert "spec=@path 規格書 (files (.txt, .xlsx); 從 DMS 下載)" in said and "lab=" in said
    assert "there is no file" in me("start", flow, "build=B7", "spec=@nothing.txt", code=1)
    (me.home / "a b.txt").write_text("one")
    (me.home / "c.txt").write_text("two")
    out = me(
        "start", flow, "build=B7", "spec=@a b.txt", "spec=c.txt", "lab=Taipei", "--project", "files-client"
    )
    assert (
        "You now hold" in out
        and "a b.txt" in out
        and "given at the start, spec" in out
        and "B7 a b.txt c.txt" in out
    )
    aid = re.search(r"^(A-\d+) a b\.txt", out, re.MULTILINE)[1]
    me("fetch", aid, "-o", "back.txt")
    assert (me.home / "back.txt").read_text() == "one"
    me("done", "--summary", "ok")
    out = me("next")
    assert "Ask the user for these, never make them up" in out and "log=@path Bench log (file)" in out
    assert "batonlane fill log=" in me("done", "--summary", "x", code=1)
    assert "has to be a number" in me("fill", "loss=high", code=1)
    assert "loss: 3.2" in me("fill", "loss=3.2", "log=@c.txt")
    assert "Bench log: c.txt" in me("show")
    assert "is now 'done'" in me("done", "--summary", "x")


# --- the agent on the web page ---


def docx(*paragraphs):
    out = io.BytesIO()
    body = "".join(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paragraphs)
    cells = "".join(f"<w:tc><w:p><w:r><w:t>{x}</w:t></w:r></w:p></w:tc>" for x in "AB")
    with zipfile.ZipFile(out, "w") as z:
        ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
        z.writestr("word/document.xml", f'<w:document xmlns:w="{ns}"><w:body>{body}<w:tbl><w:tr>{cells}</w:tr></w:tbl></w:body></w:document>')  # fmt: skip
    return out.getvalue()


def xlsx(*rows):
    book, out = openpyxl.Workbook(), io.BytesIO()
    for r in rows:
        book.active.append(r)
    book.save(out)
    return out.getvalue()


def pdf(text):
    stream = f"BT /F1 12 Tf 20 100 Td ({text}) Tj ET".encode()
    parts = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
             b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 200]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
             b"<</Length %d>>stream\n%s\nendstream" % (len(stream), stream), b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]  # fmt: skip
    out, at = b"%PDF-1.4\n", []
    for i, p in enumerate(parts, 1):
        at.append(len(out))
        out += b"%d 0 obj%s endobj\n" % (i, p)
    table = b"".join(b"%010d 00000 n \n" % a for a in at)
    return (
        out
        + b"xref\n0 6\n0000000000 65535 f \n%strailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF"
        % (table, len(out))
    )


def test_reading_what_people_upload():
    assert reading.text_of("a.docx", docx("規格", "Band 78")) == "規格\nBand 78\nA\tB"
    assert (
        reading.text_of("a.xlsx", xlsx(["Case", "頻段"], [1, None, "n78"]))
        == "--- sheet Sheet ---\nCase\t頻段\n1\t\tn78"
    )
    assert "Band 78" in reading.text_of("a.pdf", pdf("Band 78"))
    assert reading.text_of("a.txt", "測試".encode("cp950")) == "測試"
    assert reading.text_of("a.csv", "測試".encode("utf-16")) == "測試"
    for broken in (b"PK\x03\x04 broken", b"%PDF-1.4 broken", b"\0\1\2"):
        assert reading.text_of("x", broken) is None


def test_the_agent_waits_for_the_file_and_passes_it_on(lab, person, tool_model):  # noqa: F811
    ann = person()
    steps = [{"key": "run", "title": "Run", "skill": "bench-runner", "asks": [{"name": "spec", "label": "Spec", "type": "file"}]}]  # fmt: skip
    c = ann("POST", "/cases", {"title": "t", "steps": steps}, 201)
    r = ann("POST", f"/tickets/{c['tickets'][0]['id']}/run", {"lang": "en"})
    assert r["state"] == "asking" and r["filling"] and not tool_model.asked  # nothing happens without it
    assert "missing" in ann("POST", f"/runs/{r['id']}/fill", {"values": {}}, 422)["detail"]
    data = xlsx(["Case", "Band"], ["TC-1", "n78"])
    aid = []

    def read(body):
        aid.append(re.search(r"Spec: spec\.xlsx \((A-\d+)\)", str(body["messages"]))[1])
        return [("read_file", {"id": aid[0]})]

    def send(body):
        assert "TC-1\\tn78" in str(body["messages"][-1])
        more = [f"batonlane-text:{aid[0]}", "plain"]
        return [("lab_check_spec", {"name": "s", "content": f"batonlane-file:{aid[0]}", "more": more})]

    tool_model.answers = [read, send, HAND_OVER]
    r = ann("POST", f"/runs/{r['id']}/fill", {"values": {"spec": upload(ann, "spec.xlsx", data)}})
    r = settled(ann, r)
    assert r["state"] == "confirming" and not r["filling"]
    ask = r["calls"][-1]
    assert (
        ask["args"]["content"] == f"batonlane-file:{aid[0]}"
    )  # what the person confirms, not a wall of base64
    r = settled(ann, ann("POST", f"/runs/{r['id']}/decide", {"decisions": [{"n": ask["n"], "do": "yes"}]}))
    [(_, content, more)] = lab.received
    assert base64.b64decode(content) == data and "n78" in more[0] and more[1] == "plain"
    ann("POST", f"/runs/{r['id']}/done", {"handoff": {"summary": "ok"}})


def test_a_file_of_another_case_is_not_passed_on(lab, person, tool_model):  # noqa: F811
    ann = person()
    ids = []
    for _ in range(2):
        c = ann(
            "POST",
            "/cases",
            {"title": "t", "steps": [{"key": "a", "title": "A", "skill": "bench-runner"}]},
            201,
        )
        ids.append(c["tickets"][0]["id"])
    got = ann("POST", f"/tickets/{ids[0]}/claim", {})
    a = ann.api.put(
        f"/v1/tickets/{ids[0]}/files/x?lease={got['lease']}", content=b"x", headers=ann.headers
    ).json()
    tool_model.answers = [
        [("lab_check_spec", {"name": "s", "content": f"batonlane-file:{a['id']}"})],
        "It did not work.",
    ]
    r = settled(ann, ann("POST", f"/tickets/{ids[1]}/run", {"lang": "en"}))
    r = settled(
        ann, ann("POST", f"/runs/{r['id']}/decide", {"decisions": [{"n": r["calls"][-1]["n"], "do": "yes"}]})
    )
    assert "does not belong to this case" in r["calls"][-1]["result"] and not lab.received


# --- the page ---


def test_the_page_from_the_field_to_the_file(lab, page_as, tool_model, monkeypatch):  # noqa: F811
    """Set the fields up by hand, try the workflow with files, and see the agent get them."""
    monkeypatch.setattr(config, "LLM_URL", config.LLM_URL)
    page = page_as("alice", lang="zh-TW")
    root = page.url.split("/#")[0]
    head = {"X-Batonlane-Platform": "dashboard"}
    d = page.request.post(root + "/v1/designs", data={"lang": "zh"}, headers=head).json()
    steps = [
        {"key": "check", "title": "檢查規格", "skill": "bench-runner", "assignee": "@starter"},
        {"key": "measure", "title": "量測", "needs": ["check"], "by": "person", "assignee": "@starter"},
    ]
    draft = {"title": "規格驗證", "description": "驗證", "steps": steps}
    body = {"rev": d["rev"], "draft": draft, "settled": ["inputs", "gates", "rework", "confidential"]}
    assert page.request.put(f"{root}/v1/designs/{d['id']}", data=body, headers=head).ok
    page.goto(f"{root}/#/build/{d['id']}")

    page.locator("#g-begin").click()
    page.locator("#in-more").click()
    page.locator("#in-0-label").fill("規格書")
    page.locator("#in-0-label").press("Tab")
    page.locator("#in-0-accept").fill("xlsx, .pdf")
    page.locator("#in-0-accept").press("Tab")
    page.locator("#in-0-many").check()
    page.locator("#in-more").click()
    page.locator("#in-1-type").select_option("choice")
    page.locator("#in-1-options").fill("新竹\n台北")
    page.locator("#in-1-label").fill("地點")
    page.locator("#in-1-label").press("Tab")
    page.locator("#in-1-required").uncheck()
    expect(page.locator("#g-begin")).to_contain_text("規格書, 地點")
    page.locator(".node", has_text="量測").click()
    page.locator("#s-asks-more").click()
    page.locator("#s-asks-0-label").fill("量測 log")
    page.locator("#s-asks-0-label").press("Tab")
    page.locator("#s-asks-more").click()
    page.locator("#s-asks-1-type").select_option("number")
    page.locator("#s-asks-1-label").fill("loss")
    page.locator("#s-asks-1-label").press("Tab")
    page.get_by_role("button", name="清單").click()
    expect(page.locator("#draft-list")).to_contain_text(
        "規格書（檔案，.xlsx .pdf，可多個）、地點（選項，新竹 / 台北，可不填）"
    )
    page.get_by_role("button", name="收合").click()
    expect(page.locator(".card", has_text="量測")).to_contain_text("量測 log（檔案）、loss（數字）")
    page.get_by_role("button", name="完成", exact=True).click()

    form = page.locator("#own form").first
    form.get_by_role("button", name="開始試跑").click()
    expect(page.locator("#flash")).to_contain_text("請提供：規格書")
    pick = form.locator("input[type=file]")
    pick.set_input_files({"name": "x.exe", "mimeType": "a/b", "buffer": b"x"})
    expect(form).to_contain_text("格式不符")
    pick.set_input_files({"name": "a.xlsx", "mimeType": "a/b", "buffer": xlsx(["n78"])})
    pick.set_input_files({"name": "b.pdf", "mimeType": "a/b", "buffer": pdf("Band 78")})
    expect(form.locator(".chosen li")).to_have_count(2)
    page.wait_for_timeout(300)
    form.locator("select").select_option("台北")
    tool_model.answers = [
        lambda body: [("read_file", {"id": re.search(r"a\.xlsx \((A-\d+)\)", str(body["messages"]))[1]})],
        HAND_OVER,
    ]
    form.get_by_role("button", name="開始試跑").click()
    expect(page.locator("h1")).to_contain_text("檢查規格")
    expect(page.locator("#run-step")).to_contain_text("開始時提供的檔案")
    expect(page.locator("#run-step")).to_contain_text("b.pdf")
    page.get_by_role("button", name=re.compile("完成")).click()

    page.goto(page.url.split("#")[0] + "#/cases")
    page.get_by_role("link", name=re.compile("a.xlsx b.pdf 台北")).click()
    hand = page.locator("form.hand")
    hand.locator("textarea").first.fill("量好了")
    hand.locator("input[type=number]").fill("3.2")
    hand.get_by_role("button", name="完成這一步").click()
    expect(hand).to_contain_text("請提供：量測 log")
    hand.locator(".drop input[type=file]").set_input_files(
        {"name": "m.log", "mimeType": "a/b", "buffer": b"1"}
    )
    hand.get_by_role("button", name="完成這一步").click()
    expect(page.locator("main")).to_contain_text("試跑完成")
    expect(page.locator("main")).to_contain_text("m.log")


def test_an_empty_choice_or_link_is_not_an_answer():
    choice = Ask(name="c", type="choice", many=True, options=["x", "y"])
    for ask, value in ((Ask(name="f", type="file"), [""]), (choice, " , "), (choice, [])):
        with pytest.raises(Invalid, match="missing workflow input"):
            asks.check_all([ask], {ask.name: value})
        assert asks.check_all([ask.model_copy(update={"required": False})], {ask.name: value}) == {}
    with pytest.raises(Invalid, match="has to be a number"):
        asks.check(Ask(name="n", type="number"), 10**400)


def test_a_replaced_file_is_not_a_promised_result(case):
    w, c, ids = case(
        [{"key": "a", "title": "A", "outputs": ["*.log"], "asks": [{"name": "f", "type": "file"}]}]
    )
    got = w("POST", "/claim", {"case": c["id"]})
    at = f"/tickets/{ids['a']}/"
    for link in ("https://x/run.log", "https://x/run.txt"):
        w("POST", at + "fill", {"lease": got["lease"], "values": {"f": link}})
    done = {"lease": got["lease"], "handoff": {"summary": "ok"}}
    w("POST", at + "done", done, 422)
    w("POST", at + "fill", {"lease": got["lease"], "values": {"f": "https://x/run.log"}})
    w("POST", at + "done", done)
