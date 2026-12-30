"use strict";
/* Doing one step on the page, together with Batonlane's agent.
   Uses h, t, api, get, note, frame, handoff and files from index.html. Like there: textContent only, never innerHTML. */

Object.assign(BUILDER_ZH, {
  "Do it here": "在這裡執行", "Open it": "打開", "Bring it here": "移到這裡執行", "Go on here": "在這裡繼續", "Open here": "正在網頁執行",
  "Or say this to your own agent:": "或跟你自己的 agent 說：", "Not possible on this page: {why}": "不能在網頁執行：{why}",
  "Do a step together with Batonlane's agent. It asks before it changes anything in another system.": "和 Batonlane 的 agent 一起完成這一步。要更動其他系統之前，一定會先問你。",
  "Interrupt": "中斷", "Give it back": "先交還", "Finish this step": "完成這一步", "Say something, also while it works": "輸入訊息，agent 工作時也可以插話",
  "Please check and approve": "請確認後核准", "Batonlane will do this in your name:": "以下動作會以你的名義執行：", "Batonlane will do this for you:": "Batonlane 會替你執行：", "with a shared account": "使用共用帳號",
  "Approve and do it ({n})": "核准並執行（{n}）", "Refuse all": "全部拒絕", "Why not? The agent takes it into account.": "為什麼不要？agent 會照著調整。", "Do this": "執行這一項",
  "It is not known whether this arrived. Look in {system} first.": "無法確定這個動作有沒有送達，請先到 {system} 查看。", "It has been done": "已經完成了", "Do it again": "再做一次", "Leave it": "不要做", "Send my decision": "送出決定",
  "Waiting for {job} in {system}. You can close this page: the agent goes on by itself when it is over.": "正在等 {system} 的 {job}。你可以先關掉這一頁，結束後 agent 會自己接著做。", "Last answer, {time}:": "最近一次回覆，{time}：", "Not asked yet.": "還沒有查詢過。",
  "{job} in {system} is over.": "{system} 的 {job} 已經結束。", "{job} in {system} is still not over. Batonlane stops waiting for it.": "{system} 的 {job} 還沒結束，Batonlane 不再繼續等。", "{job} in {system} cannot be followed any more, because its system does not answer.": "{system} 沒有回應，無法繼續追蹤 {job}。",
  "Attach a file": "附上檔案", "Attach {name}": "附上 {name}", "Attach a file, if there is one": "附上檔案（有的話）", "Or a link": "或貼連結", "This step is done by hand. Write down the result when you are finished.": "這一步由人動手做。做完後在這裡寫下結果。", "Send it back to an earlier step": "退回較早的步驟", "What is wrong?": "哪裡有問題？", "{id} is finished.": "「{id}」完成了。", "Not finished yet": "還沒完成", "I did it myself, and only write down the result": "我已經自己做完了，只要填結果", "The work goes back, and everything from there on is done again.": "會從那一步開始重做。", "I attached {name} ({id}).": "我附上了 {name}（{id}）。",
  "Give this step back": "交還這一步", "What should whoever goes on know? What was changed in other systems is added by itself.": "接手的人需要知道什麼？對其他系統做過的更動會自動附上。", "Let the agent write it": "讓 agent 寫", "Not now": "先不要",
  "Write a short note for whoever goes on with this step: what is done, what is still open, and what to watch out for. Only the note, without a greeting.": "請為接手這一步的人寫一份簡短說明：做完了什麼、還剩什麼、要注意什麼。只要說明本身，不用開場白。",
  "read ticket": "看這一步的內容", "read case": "看整個執行的內容", "read file": "看檔案", "read skill file": "看 skill 的檔案", "read result": "看完整結果", "attach text": "附上檔案", "attach result": "把結果附成檔案", "attach link": "附上連結",
  "The handoff": "這一步的結果", "The next person sees this, the files and the links, but not the conversation. Change what you like.": "下一個人只看得到這些內容、檔案和連結，看不到對話。你可以直接修改。", "Decisions, next steps and risks ({n})": "決定、待辦和風險（{n}）",
  "Finish, and do the next step": "完成，做下一步", "Finish, and stop here": "完成，先停在這裡", "Finish, and hand over to {who}": "完成，交給 {who}", "Send it to {who} for review": "送給 {who} 審核",
  "The agent wants to do this in {system}": "agent 想在「{system}」做這件事", "The agent wants to do {n} things": "agent 想做 {n} 件事", "Yes: {label}": "可以，{label}", "What exactly": "技術細節",
  "What was done and what came out": "做了什麼、結果如何", "Decisions, one per line": "決定（一行一項）", "Next, one per line": "接下來要做的（一行一項）", "Risks, one per line": "風險（一行一項）",
  "This step is finished.": "這一步完成了。", "It now waits for a review.": "接下來等待審核。", "Go on with the next step: {title}": "接著做下一步：{title}", "To the whole run": "看整個執行",
  "The conversation is still here, but the step is not held from this page: {why}": "對話還在，但這一步目前不由這個頁面執行：{why}", "it was given back": "已經交還", "it is in the hands of {who}": "正由 {who} 執行", "its state is: {state}": "目前狀態是「{state}」",
  "You interrupted the agent.": "你中斷了 agent。", "You came back to this step.": "你回到這一步了。", "refused": "已拒絕", "did not work": "沒有成功", "not known whether it arrived": "不確定是否送達", "working on it": "執行中", "What was sent": "送出的內容", "What came back": "傳回的結果", "Show all of it": "顯示全部",
  "The step": "這一步", "From the steps before": "前面步驟的交接", "Files of this step": "這一步的檔案", "What this is about": "這次要完成的事", "Model calls: {n}, tokens: {k} thousand": "呼叫模型 {n} 次，約 {k} 千 token",
  "The conversation stays here, and you can go on later.": "對話會留著，之後可以回來繼續。", "Given back on the web page": "在網頁上交還",
  "ticket.action": "在其他系統執行", "ticket.lookup": "查詢其他系統", "refused by {who}": "{who} 拒絕", "approved by {who}": "{who} 核准",
});
Object.assign(BUILDER_EN, { "ticket.action": "Done in another system", "ticket.lookup": "Looked up in another system" });

/* The server says in English why a step cannot be done here. */
const WHY_ZH = [
  [/^This step is done by hand\.$/, "這一步要由人動手做。"], [/^No language model.*$/, "這台 server 沒有接上能使用工具的語言模型。"],
  [/^The skill '(.+)' is not in the catalog\.$/, "目錄裡沒有「$1」這個 skill。"], [/^The skill '(.+)' runs scripts.*$/, "「$1」這個 skill 會執行 script，只能用你電腦上的 agent 執行。"],
  [/^The skill needs the connection '(.+)', which.*$/, "這個 skill 需要「$1」連接，但管理員還沒有設定。"], [/^The connection '(.+)' may not be used in the project '(.+)'\.$/, "專案「$2」不能使用「$1」連接。"],
  [/^The administrator's list of connections has a mistake\..*$/, "管理員的連接設定檔有錯誤。"],
];
const because = (why) => (lang === "zh" && [...WHY_ZH, ...SERVER_ZH].filter(([x]) => x.test(why)).map(([x, y]) => why.replace(x, y))[0]) || why;

const WEB = "batonlane-web";
async function startRun(ticket, takeover) {
  await guard(async () => {
    const r = await (await api("POST", "/tickets/" + encodeURIComponent(ticket) + "/run", { lang, takeover: !!takeover })).json();
    if (location.hash === "#/run/" + r.id) show(true); else location.hash = "#/run/" + r.id;
  });
}
/* The way into a step from other pages. `not_here` only comes with steps this person may do. */
function runButton(x) {
  if (!me.human || x.not_here === undefined || !["ready", "running"].includes(x.state)) return null;
  if (x.not_here) return h("p", { class: "small soft" }, t("Not possible on this page: {why}", { why: because(x.not_here) }));
  const running = x.state === "running", web = running && x.lease_platform === WEB;
  return h("div", { class: "actions" }, h("button", { type: "button", class: running && !web ? "" : "go", onclick: () => startRun(x.id, running && !web) }, t(web ? "Open it" : running ? "Bring it here" : "Do it here")));
}

/* Just enough of Markdown to read what a model writes. Links stay text, so nobody is led to a place that looks harmless. */
function rich(s) {
  const line = (x) => x.split(/(`[^`\n]+`|\*\*[^*\n]+\*\*)/).map((p) => (/^`.+`$/.test(p) ? h("code", {}, p.slice(1, -1)) : /^\*\*.+\*\*$/.test(p) ? h("b", {}, p.slice(2, -2)) : p));
  const words = (x) => x.trim() && h("p", { class: "text" }, line(x.trim().replace(/^#{1,6} +(.+)$/gm, "**$1**")));
  const cells = (row) => row.trim().replace(/^\||\|$/g, "").split("|").map((x) => line(x.trim()));
  const table = (x) => { const [head, , ...rows] = x.trim().split("\n"); return h("div", { class: "grid" }, h("table", {}, h("thead", {}, h("tr", {}, cells(head).map((c) => h("th", {}, c)))), h("tbody", {}, rows.map((r) => h("tr", {}, cells(r).map((c) => h("td", {}, c))))))); };
  const plain = (x) => x.split(/^(\|.+\|[ \t]*\n\|[ :|-]+\|[ \t]*(?:\n\|.*\|[ \t]*)*)$/m).map((p, i) => (i % 2 ? table(p) : words(p)));
  return s.replace(/\r/g, "").split(/^```[^\n]*\n?/m).map((part, i) => (i % 2 ? h("pre", {}, h("div", {}, part.replace(/\n$/, ""))) : plain(part)));
}

let R = null; // { r: the run from the server, ticket, case, timer, draft: what the person changed in the handoff }

async function runPage(id) {
  clearTimeout(timer);
  const mine = visit;
  if (R) clearTimeout(R.timer);
  const r = await get("/runs/" + encodeURIComponent(id));
  const ticket = await get("/tickets/" + r.ticket_id), c = await get("/cases/" + ticket.case_id);
  if (mine !== visit) return;
  R = { r, ticket, case: c, timer: 0, draft: null };
  frame(PAGES.find((p) => p[0] === "cases"), [title(ticket.title, h("span", { id: "run-where" }), h("span", { id: "run-actions", class: "actions" }), ["cases/" + c.id, c.title, t("The step")]), h("div", { id: "run-rail" }),
    h("div", { class: "run" }, h("section", { id: "run", "aria-label": t("Conversation") }, h("div", { id: "run-log", role: "log" }), h("div", { id: "run-ask" }), composer()), h("section", { id: "run-step" }))], true);
  drawRun(true);
  drawStep();
  watchRun();
}
const runHere = (id) => R && R.r.id === id && document.getElementById("run-log");

function watchRun() {
  clearTimeout(R.timer);
  const id = R.r.id;
  R.timer = setTimeout(async () => {
    if (!runHere(id)) return;
    if (document.hidden) return watchRun();
    try { const r = await get("/runs/" + id); if (runHere(id)) await took(r); } catch (e) { if (e instanceof Gone) return; }
    if (runHere(id)) watchRun();
  }, R.r.state === "thinking" ? 700 : 5000);
}
async function took(r) {
  const was = R.r;
  R.r = r;
  if (JSON.stringify(was) === JSON.stringify(r)) return;
  if (was.state !== r.state) R.draft = null;
  later(drawRun);
  if (was.state !== r.state || was.calls.length !== r.calls.length) {
    const [ticket, c] = await Promise.all([get("/tickets/" + r.ticket_id), get("/cases/" + R.case.id)]);
    if (runHere(r.id)) { Object.assign(R, { ticket, case: c }); later(drawStep); later(drawRun); }
  }
}
async function tell(path, body) {
  const id = R.r.id;
  document.querySelectorAll("#run-ask button, #run-actions button").forEach((b) => (b.disabled = true));
  try {
    const r = await (await api("POST", "/runs/" + id + path, body)).json();
    if (runHere(id)) { note(""); if (r.id) await took(r); watchRun(); }
    return r;
  } catch (e) {
    if (e instanceof Gone || !runHere(id)) return null;
    note(e.message, true);
    try { R.r = await get("/runs/" + id); } catch { /* the message above says enough */ }
    drawRun();
    return null;
  }
}

function composer() {
  const box = h("textarea", { id: "run-say", rows: 2, maxlength: 50000, "aria-label": t("Your answer"), placeholder: t("Say something, also while it works") });
  const send = async () => { const x = box.value.trim(); if (!x) return; box.value = ""; if (!(await tell("/say", { text: x })) && !box.value) box.value = x; };
  box.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing && e.keyCode !== 229) { e.preventDefault(); send(); } });
  return h("form", { id: "run-form", onsubmit: (e) => { e.preventDefault(); send(); } }, box, h("div", { class: "row" }, h("button", { class: "go" }, t("Send")), h("span", { class: "soft small push" }, t("Enter sends, Shift+Enter starts a new line.")), attachButton(box)));
}

/* A file from this machine. It belongs to the step, and the sentence in the box tells the agent about it. */
function attachButton(box) {
  const input = h("input", { type: "file", hidden: true, multiple: true, onchange: () => guard(async () => {
    const id = R.r.id, list = [...input.files];
    input.value = "";
    const large = list.map(tooLarge).find(Boolean);
    if (large) return note(large, true);
    for (const f of list) {
      const a = await (await api("PUT", "/runs/" + id + "/files/" + encodeURIComponent(f.name), f)).json();
      if (!runHere(id)) return;
      box.value = [box.value.trimEnd(), t("I attached {name} ({id}).", { name: f.name, id: a.id })].filter(Boolean).join("\n");
    }
    const c = await get("/cases/" + R.case.id);
    if (runHere(id)) { R.case = c; drawStep(); box.focus(); }
  }) });
  return h("span", {}, input, h("button", { type: "button", id: "run-file", onclick: () => input.click() }, t("Attach a file")));
}

const argument = (v) => (typeof v === "string" ? v : JSON.stringify(v, null, 1));
/* A file that the agent passes on is an id in what it sends. People want to see its name. */
const named = (v) => (typeof v === "string" ? v.replace(/^batonlane-(?:file|text):(A-\d+)$/, (all, id) => { const a = R.case.artifacts.find((f) => f.id === id); return a ? a.name + " (" + id + ")" : all; }) : Array.isArray(v) ? v.map(named) : v);
const args = (x) => h("dl", { class: "args" }, Object.entries(x.args).map(([k, v]) => h("div", {}, h("dt", {}, k), h("dd", { class: "text" }, argument(named(v))))));
const system = (x) => (x.system ? [h("b", {}, x.system), " ", x.label] : t(x.label));

/* One line per tool the agent used. What went out and what came back is one click away. */
function callLine(x) {
  const busy = x.state === "started" || (x.state === "approved" && R.r.state === "thinking");
  const how = { denied: "refused", failed: "did not work", unknown: "not known whether it arrived" }[x.state] || (busy ? "working on it" : null);
  const brief = Object.values(x.args).map(argument).join(", ").replace(/\s+/g, " ").slice(0, 80);
  const all = x.size > 600 && h("button", { type: "button", class: "link small", onclick: (e) => guard(async () => { const b = e.target; const whole = await (await api("GET", "/runs/" + R.r.id + "/calls/" + x.n)).text(); b.previousSibling.replaceChildren(h("div", {}, whole)); b.remove(); }) }, t("Show all of it"));
  return h("details", { class: "call " + x.state + (busy ? " thinking" : ""), "data-n": x.n }, h("summary", { class: "small" }, icon(x.kind === "confirm" ? "right" : "find", true), system(x), brief && h("span", { class: "soft" }, " " + brief), how && h("span", { class: "soft" }, " · " + t(how))),
    h("p", { class: "small soft mono" }, [x.connection, x.tool].filter(Boolean).join(" ")), Object.keys(x.args).length > 0 && [h("p", { class: "key" }, t("What was sent")), args(x)], x.result && [h("p", { class: "key" }, t("What came back")), h("pre", {}, h("div", {}, x.result)), all]);
}

function drawRun(first) {
  const log = document.getElementById("run-log");
  if (!R || !log) return;
  const { r } = R, busy = r.state === "thinking";
  const atEnd = first || innerHeight + scrollY > document.documentElement.scrollHeight - 160;
  const open = new Set([...log.querySelectorAll("details[open]")].map((d) => d.dataset.n));
  const items = [...r.messages.map((m) => [m.at, m]), ...r.calls.filter((x) => !waits(x)).map((x) => [x.at, x])].sort((a, b) => new Date(a[0]) - new Date(b[0]));
  log.replaceChildren(...items.map(([, m]) => m.tool ? callLine(m)
    : m.job ? h("p", { class: "soft small" }, t({ finished: "{job} in {system} is over.", late: "{job} in {system} is still not over. Batonlane stops waiting for it.", unreachable: "{job} in {system} cannot be followed any more, because its system does not answer." }[m.job.over], { job: m.job.id, system: m.job.system || m.job.connection }))
    : m.stopped || m.back ? h("p", { class: "soft small" }, t(m.stopped ? "You interrupted the agent." : "You came back to this step."))
    : h("div", { class: "bubble " + (m.error ? "bad" : m.who) }, m.who !== "person" && h("span", { class: "key" }, "Batonlane"), rich(m.text))),
    busy && r.live ? h("div", { class: "bubble batonlane live" }, h("span", { class: "key" }, "Batonlane"), rich(r.live)) : "",
    busy && !r.live && !r.calls.some((x) => x.state === "started") ? h("p", { class: "soft thinking" }, r.ahead ? t("Waiting for a free place, {n} before you…", { n: r.ahead }) : t("Thinking…")) : "",
    ...(["done", "left"].includes(r.state) ? [] : r.jobs.map(jobLine)));
  log.querySelectorAll("details").forEach((d) => { if (open.has(d.dataset.n)) d.open = true; });
  document.getElementById("run-form").hidden = r.state === "done" || r.state === "left";
  document.getElementById("run-actions").replaceChildren(
    busy ? h("button", { type: "button", class: "stop", onclick: () => tell("/stop") }, t("Interrupt")) : "",
    !["done", "left"].includes(r.state) ? h("button", { type: "button", onclick: () => { R.leaving = true; drawAsk(); document.getElementById("run-note").focus(); } }, t("Give it back")) : "",
    !["done", "left"].includes(r.state) && waysBack(R.case, R.ticket).length ? h("button", { type: "button", id: "run-back", onclick: () => { R.leaving = "back"; drawAsk(); document.getElementById("run-why-back").focus(); } }, t("Send it back to an earlier step")) : "");
  drawAsk();
  if (atEnd) scrollTo({ top: document.documentElement.scrollHeight });
}
const jobLine = (x) => h("div", { class: "panel job", "data-job": x.job }, h("p", { class: "thinking" }, t("Waiting for {job} in {system}. You can close this page: the agent goes on by itself when it is over.", { job: x.job, system: x.system })),
  h("p", { class: "small soft" }, x.asked_at ? [t("Last answer, {time}:", { time: new Date(x.asked_at).toLocaleTimeString() }), " ", h("code", {}, x.status.replace(/\s+/g, " "))] : t("Not asked yet.")));
const waits = (x) => ["asked", "unknown"].includes(x.state) && !x.decided_by;

/* What the page needs from the person right now. Drawn again only when that changes, so nothing they typed is lost. */
function drawAsk() {
  const root = document.getElementById("run-ask"), { r } = R;
  const key = JSON.stringify([lang, r.id, r.state, r.calls.filter(waits).map((x) => [x.n, x.state]), r.handoff, R.ticket.state, R.ticket.lease_owner, r.state === "done" && nextStep()?.id, R.leaving || false, needsFilling() && [r.filling, R.ticket.answers]]);
  if (root.dataset.key === key) return void root.querySelectorAll("button").forEach((b) => (b.disabled = false));
  root.dataset.key = key;
  root.replaceChildren(...[needsFilling() && fillCard(), R.leaving && !["done", "left"].includes(r.state) && (R.leaving === "back" ? backCard() : leavingCard()), r.state === "confirming" ? confirmCard(r.calls.filter(waits)) : r.state === "review" ? handoffForm(r.handoff) : r.state === "done" ? finished() : r.state === "left" ? elsewhere()
    : r.state === "problem" ? h("div", { class: "actions" }, h("button", { type: "button", class: "go", onclick: () => tell("/again") }, t("Try again"))) : null].filter(Boolean));
}
/* The fields of the step: before the agent begins, and again if something is still missing when it waits. */
const needsFilling = () => ["asking", "review", "problem"].includes(R.r.state) && (R.r.filling || lacks(R.ticket));
function fillCard(changing) {
  const x = R.ticket, id = R.r.id, go = h("button", { class: "go" }, t(R.r.filling ? "Send it, and begin" : "Send it"));
  const form = askForm(x.asks, changing ? "refill" : "fill", { had: x.answers, last: x.previous?.artifacts || [] });
  return h("form", { class: changing ? "" : "panel confirm", id: changing ? null : "run-fill", onsubmit: async (e) => {
    e.preventDefault();
    go.disabled = true;
    await guard(async () => {
      if (!(await tell("/fill", { values: await form.read() })) || !runHere(id)) return;
      const [ticket, c] = await Promise.all([get("/tickets/" + x.id), get("/cases/" + R.case.id)]);
      if (runHere(id)) { Object.assign(R, { ticket, case: c }); later(drawStep); later(drawAsk); }
    });
    go.disabled = false;
  } }, !changing && [h("h2", {}, t(R.r.filling ? "First, this is needed from you" : "Still needed from you")), R.r.filling && h("p", { class: "soft" }, t("The agent begins when you have sent it."))], form.nodes, h("div", { class: "actions" }, go));
}
function confirmCard(list) {
  const why = h("textarea", { id: "run-why", rows: 1, maxlength: 2000, "aria-label": t("Why not? The agent takes it into account."), placeholder: t("Why not? The agent takes it into account.") });
  const choice = {}; // n: yes, no, already, or not decided yet
  const go = h("button", { type: "button", class: "go", onclick: () => tell("/decide", { decisions: list.map((x) => ({ n: x.n, do: choice[x.n], reason: choice[x.n] === "no" ? why.value.trim() : "" })) }) });
  const redraw = () => {
    const n = list.filter((x) => choice[x.n] === "yes").length, unknown = list.some((x) => x.state === "unknown");
    go.replaceChildren(unknown || !n ? t("Send my decision") : list.length === 1 ? t("Yes: {label}", { label: list[0].label }) : t("Approve and do it ({n})", { n }));
    go.disabled = list.some((x) => !choice[x.n]);
    why.hidden = !list.some((x) => choice[x.n] === "no");
  };
  const row = (x) => {
    if (x.state === "asked") choice[x.n] = "yes";
    const pick = x.state === "asked"
      ? list.length > 1 && h("label", { class: "check" }, h("input", { type: "checkbox", checked: true, onchange: (e) => { choice[x.n] = e.target.checked ? "yes" : "no"; redraw(); } }), t("Do this"))
      : [h("p", { class: "message bad" }, icon("alert"), t("It is not known whether this arrived. Look in {system} first.", { system: x.system })), h("div", { class: "row", role: "radiogroup" }, [["already", "It has been done"], ["yes", "Do it again"], ["no", "Leave it"]].map(([v, label]) =>
        h("label", { class: "check" }, h("input", { type: "radio", name: "call-" + x.n, onchange: () => { choice[x.n] = v; redraw(); } }), t(label))))];
    return h("div", { class: "quote", "data-call": x.n }, h("p", {}, system(x), x.shared && h("span", { class: "soft small" }, " · " + t("with a shared account"))), args(x), pick,
      h("details", {}, h("summary", { class: "small" }, t("What exactly")), h("code", { class: "small" }, x.connection + " " + x.tool)));
  };
  const card = h("div", { class: "confirm panel", role: "group", "aria-label": t("Please check and approve") }, h("h2", {}, list.length === 1 ? t("The agent wants to do this in {system}", { system: list[0].system }) : t("The agent wants to do {n} things", { n: list.length })), h("p", { class: "soft" }, t(list.some((x) => x.shared) ? "Batonlane will do this for you:" : "Batonlane will do this in your name:")), list.map(row), why,
    h("div", { class: "actions" }, go, list.every((x) => x.state === "asked") && h("button", { type: "button", class: "stop", onclick: () => {
      if (why.hidden) { why.hidden = false; why.focus(); go.hidden = true; return; }
      tell("/decide", { decisions: list.map((x) => ({ n: x.n, do: "no", reason: why.value.trim() })) });
    } }, t(list.length > 1 ? "Refuse all" : "Refuse"))));
  redraw();
  return card;
}
/* What happens once this step is finished, so that the button can say it. */
function afterwards() {
  const x = R.ticket, all = R.case.tickets.filter((s) => s.state !== "superseded");
  if (x.gate_after) return { label: t("Send it to {who} for review", { who: reviewing(x.reviewers[0]) }) };
  if (x.results.length) return { label: t("Finish this step") }; // who goes on depends on the result
  const ready = all.filter((s) => s.needs.includes(x.id) && s.needs.every((n) => n === x.id || ["done", "skipped"].includes((all.find((y) => y.id === n) || {}).state)));
  const mine = ready.find((s) => !s.gate_before && s.by !== "person" && s.assignee === me.name);
  if (mine) return { next: true, label: t("Finish, and do the next step") };
  const to = ready.find((s) => s.assignee && s.assignee !== me.name);
  return { label: to ? t("Finish, and hand over to {who}", { who: to.assignee }) : t("Finish this step") };
}
function handoffForm(d) {
  const after = afterwards(), more = d.decisions.length + d.next.length + d.risks.length;
  const lines = (x) => x.value.split("\n").map((y) => y.trim()).filter(Boolean);
  const area = (id, value, rows) => h("textarea", { id: "ho-" + id, rows, maxlength: 4000 }, Array.isArray(value) ? value.join("\n") : value);
  const result = pickResult(R.ticket, d.result);
  const summary = area("summary", d.summary, 5), parts = Object.fromEntries(["decisions", "next", "risks"].map((k) => [k, area(k, d[k].map((x) => x.replace(/\s*\n\s*/g, " ")), Math.max(2, d[k].length))]));
  return h("form", { class: "panel confirm", onsubmit: async (e) => {
    e.preventDefault();
    const handoff = { summary: summary.value.trim(), ...Object.fromEntries(Object.entries(parts).map(([k, x]) => [k, lines(x)])) };
    const onward = after.next && e.submitter?.id !== "run-finish";
    if (await tell("/done", { handoff, result: picked_(result) || null })) { const id = R.r.id, r = await get("/runs/" + id); if (runHere(id)) { note(""); await took(r); const next = nextStep(); if (onward && next) await startRun(next.id); } }
  } }, h("h2", {}, t("The handoff")), h("p", { class: "soft" }, t("The next person sees this, the files and the links, but not the conversation. Change what you like.")), result,
  field(t("What was done and what came out"), summary), h("details", { id: "ho-more" }, h("summary", {}, t("Decisions, next steps and risks ({n})", { n: more })), field(t("Decisions, one per line"), parts.decisions), field(t("Next, one per line"), parts.next), field(t("Risks, one per line"), parts.risks)),
  h("div", { class: "actions" }, h("button", { class: "go" }, after.label), after.next && h("button", { id: "run-finish" }, t("Finish, and stop here"))));
}
/* A step that a person did without the agent: they write down what came out, with the files and links, and it is finished. */
const byHand = (x) => me.human && (x.state === "ready" ? forMe(x) : x.state === "running" && x.lease_owner === me.name && x.lease_platform === "dashboard");
function pickResult(x, chosen) {
  const id = "result-" + x.id;
  return x.results?.length > 0 && h("fieldset", { class: "results", id }, h("legend", {}, t("How did it turn out?")), x.results.map((r) => h("label", { class: "check" }, h("input", { type: "radio", name: id, value: r, required: true, checked: r === chosen }), r)));
}
const picked_ = (box) => box && (box.querySelector("input:checked")?.value ?? null);
function handForm(c, x) {
  const at = "hand-" + x.id, path = "/tickets/" + encodeURIComponent(x.id), result = pickResult(x), ways = waysBack(c, x);
  const summary = h("textarea", { id: at, rows: 3, maxlength: 4000 }), problem = h("div", { class: "problem", role: "alert" });
  const names = x.outputs.length ? x.outputs : [""];
  const attach = names.map((name, i) => ({ name, file: h("input", { type: "file", id: `${at}-f${i}`, multiple: !name || name.includes("*") }), link: h("input", { type: "url", id: `${at}-l${i}`, "data-keep": true, placeholder: "https://…", "aria-label": t("Or a link") }) }));
  const target = h("select", { id: at + "-to" }, ways.map((s) => h("option", { value: s.id }, wayBack(s)))), why = h("textarea", { id: at + "-why", rows: 2, maxlength: 4000 });
  // Whatever happens, the step is held only for this moment.
  const hold = async (work, done, first) => {
    form.querySelectorAll("button").forEach((b) => (b.disabled = true));
    let lease = null;
    try {
      const ready = await first?.(); // what is missing is said before the step is taken
      ({ lease } = await (await api("POST", path + "/claim", { takeover: x.state === "running" })).json());
      const text = await work(lease, ready);
      flash = text ?? done;
      form.querySelectorAll("textarea, input").forEach((e) => { if (["radio", "checkbox"].includes(e.type)) e.checked = false; else e.value = ""; });
      await show(true);
      scrollTo({ top: 0 });
    } catch (e) {
      if (e instanceof Gone) return;
      if (lease) await api("POST", path + "/release", { lease, text: t("Not finished yet") }).catch(() => {});
      form.querySelectorAll("button").forEach((b) => (b.disabled = false));
      problem.replaceChildren(h("p", { class: "message bad" }, e.message));
    }
  };
  const asks = askForm(x.asks, at + "-a", { had: x.answers, last: c.artifacts.filter((a) => x.supersedes && a.ticket_id === x.supersedes && !a.replaced) });
  const fits = (name, own) => (!name.includes("*") ? name : own); // a file with a fixed name gets it, whatever it is called on this machine
  const form = h("form", { class: "hand quote", onsubmit: (e) => {
    e.preventDefault();
    const large = attach.flatMap((a) => [...a.file.files]).map(tooLarge).find(Boolean);
    if (large) return problem.replaceChildren(h("p", { class: "message bad" }, large));
    hold(async (lease, values) => {
      if (x.asks.length) await api("POST", path + "/fill", { lease, values });
      for (const a of attach) {
        for (const f of a.file.files) await api("PUT", path + "/files/" + encodeURIComponent(a.name ? fits(a.name, f.name) : f.name) + "?lease=" + encodeURIComponent(lease), f);
        if (a.link.value.trim()) await api("POST", path + "/links", { lease, name: a.name ? a.name.replace(/\*/g, "link") : a.link.value.trim().slice(0, 200), uri: a.link.value.trim() });
      }
      await api("POST", path + "/done", { lease, handoff: { summary: summary.value.trim() }, result: picked_(result) || null });
    }, t("{id} is finished.", { id: x.title }), () => asks.read());
  } }, h("p", {}, h("b", {}, t(x.by === "person" ? "This step is done by hand. Write down the result when you are finished." : "Write down the result"))),
    asks.nodes, result, h("label", { for: at }, t("What was done and what came out")), summary, x.deliver && h("p", { class: "small soft" }, t("Left for the next step") + ": " + x.deliver),
    attach.map((a) => h("div", { class: "attach" }, h("label", { for: a.file.id }, a.name ? t("Attach {name}", { name: a.name }) : t("Attach a file, if there is one")), h("div", { class: "row" }, a.file, h("span", { class: "small soft" }, t("Or a link")), a.link))),
    problem, h("div", { class: "actions" }, h("button", { class: "go" }, t("Finish this step"))),
    ways.length > 0 && h("details", { "data-k": "back" + x.id }, h("summary", { class: "small" }, t("Send it back to an earlier step")), field(t("Back to whom?"), target), field(t("What is wrong?"), why),
      h("div", { class: "actions" }, h("button", { type: "button", class: "stop", onclick: () => {
        if (!why.value.trim()) return why.focus();
        const to = ways.find((s) => s.id === target.value);
        hold(async (lease) => { await api("POST", path + "/rework", { lease, target: to.id, text: why.value.trim() }); }, t("{id} went back to an earlier step.", { id: to.title }));
      } }, t("Send back")))));
  summary.required = true;
  return form;
}
const nextStep = () => R.case.tickets.find((x) => x.state === "ready" && x.needs.includes(R.r.ticket_id) && x.not_here === "");
function finished() {
  const next = nextStep();
  return h("div", { class: "panel" }, h("p", {}, h("b", {}, t("This step is finished.")), " ", R.ticket.state === "review" && t("It now waits for a review.")),
    R.case.trial_of && R.case.state === "done" && trialDone(R.case),
    h("div", { class: "actions" }, next && h("button", { type: "button", class: "go", onclick: () => startRun(next.id) }, t("Go on with the next step: {title}", { title: next.title })), h("a", { class: "button", href: "#/cases/" + R.case.id }, t("To the whole run"))));
}
function elsewhere() {
  const x = R.ticket, own = x.state === "running" && x.lease_owner === me.name;
  const why = x.state === "ready" ? t("it was given back") : x.state === "running" ? t("it is in the hands of {who}", { who: x.lease_owner + (x.lease_platform ? " (" + x.lease_platform + ")" : "") }) : t("its state is: {state}", { state: t(x.state) });
  return h("div", { class: "panel" }, h("p", {}, t("The conversation is still here, but the step is not held from this page: {why}", { why })),
    h("div", { class: "actions" }, (x.state === "ready" || own) && h("button", { type: "button", class: "go", onclick: () => startRun(x.id, own) }, t(own ? "Bring it here" : "Go on here")), h("a", { class: "button", href: "#/cases/" + R.case.id }, t("To the whole run"))));
}
function backCard() {
  const ways = waysBack(R.case, R.ticket), target = h("select", { id: "run-back-to" }, ways.map((s) => h("option", { value: s.id }, wayBack(s)))), why = h("textarea", { id: "run-why-back", rows: 3, maxlength: 4000 });
  return h("div", { class: "panel confirm" }, h("h2", {}, t("Send it back to an earlier step")), h("p", { class: "soft" }, t("The work goes back, and everything from there on is done again.")), field(t("Back to whom?"), target), field(t("What is wrong?"), why),
    h("div", { class: "actions" }, h("button", { type: "button", class: "stop", onclick: async () => {
      if (!why.value.trim()) return why.focus();
      const to = ways.find((s) => s.id === target.value), id = R.case.id;
      if (await tell("/back", { target: to.id, text: why.value.trim() })) { R.leaving = null; flash = t("{id} went back to an earlier step.", { id: to.title }); location.hash = "#/cases/" + id; }
    } }, t("Send back")), h("button", { type: "button", onclick: () => { R.leaving = false; drawAsk(); } }, t("Not now"))));
}
/* Whoever goes on does not see this conversation, so a note helps. The agent can write it, the person has the last word. */
function leavingCard() {
  const box = h("textarea", { id: "run-note", rows: 4, maxlength: 4000, oninput: () => { R.note = box.value; } });
  box.value = R.note || "";
  const write = h("button", { type: "button", onclick: async () => {
    write.disabled = true;
    const id = R.r.id, before = R.r.messages.length;
    if (!(await tell("/say", { text: t("Write a short note for whoever goes on with this step: what is done, what is still open, and what to watch out for. Only the note, without a greeting.") }))) return;
    while (runHere(id) && R.leaving && R.r.state === "thinking") await new Promise((ok) => setTimeout(ok, 300));
    const said = runHere(id) && R.leaving && R.r.messages.slice(before).filter((m) => m.who === "batonlane" && m.text && !m.error).pop(), now = document.getElementById("run-note");
    if (said && now && !now.value.trim()) now.value = R.note = said.text.slice(0, 4000);
  } }, t("Let the agent write it"));
  return h("div", { class: "panel confirm" }, h("h2", {}, t("Give this step back")), h("p", { class: "soft" }, t("The conversation stays here, and you can go on later.")),
    field(t("What should whoever goes on know? What was changed in other systems is added by itself."), box),
    h("div", { class: "actions" }, h("button", { type: "button", class: "go", onclick: async () => {
      const id = R.r.id;
      if (await tell("/leave", { text: box.value.trim() || t("Given back on the web page") })) { const r = await get("/runs/" + id); if (runHere(id)) { R.leaving = R.note = null; await took(r); } }
    } }, t("Give it back")), R.r.state === "asking" && write, h("button", { type: "button", onclick: () => { R.leaving = false; drawAsk(); } }, t("Not now"))));
}

/* All steps of this run, who does them, and where this one is. */
function drawRail() {
  const { ticket: x, case: c } = R, all = current(c), i = all.findIndex((s) => s.id === x.id);
  const next = all.find((s) => s.needs.includes(x.id));
  const then = x.gate_after ? t("then {who} reviews it", { who: judges(x.reviewers) }) : next && !x.results.length && (next.assignee === me.name ? t("then you go on") : t("then {who} goes on", { who: whose(next) }));
  document.getElementById("run-where").replaceChildren(...[t("Step {i} of {n}", { i: i + 1, n: all.length }) + (then ? "，" + then : ""), trial(c)].filter(Boolean).flatMap((y) => [y, " "]));
  const g = graph("run-" + c.id, runSteps(c), { small: true, plain: true, now: x.key, select: (key) => { if (key !== x.key) { picked = { id: c.id, key }; location.hash = "#/cases/" + c.id; } } });
  const at = document.getElementById("run-rail");
  if (g.parentNode !== at) at.replaceChildren(g);
}
function drawStep() {
  const root = document.getElementById("run-step");
  if (!R || !root) return;
  const { ticket: x, case: c, r } = R;
  drawRail();
  const own = filesOf(c, x.id), first = filesOf(c, null), before = c.tickets.filter((s) => x.needs.includes(s.id) && s.handoff);
  const open = new Set([...root.querySelectorAll("details[open]")].map((d) => d.dataset.k));
  root.replaceChildren(
    h("div", { class: "panel" }, h("h2", {}, t("The step")), h("p", { class: "row" }, state(x.state), x.skill && h("span", { class: "chip skill" }, x.skill)),
      x.instructions && text(x.instructions), x.feedback && h("div", { class: "quote" }, h("p", { class: "key" }, t("Feedback")), text(x.feedback)),
      x.deliver && h("p", { class: "small text" }, t("Left for the next step") + ": " + x.deliver), x.outputs.length > 0 && h("p", { class: "small text" }, t("Must be attached: {list}", { list: x.outputs.join(", ") })),
      c.goal && h("p", { class: "small text soft" }, t("What this is about") + ": " + c.goal),
      Object.keys(c.inputs).length > 0 && h("p", { class: "small text" }, Object.entries(c.inputs).map(([k, v]) => k.replace(/_/g, " ") + ": " + v).join("\n"))),
    given(x) ? h("div", { class: "panel" }, given(x), !["done", "left", "thinking", "confirming"].includes(r.state) && !needsFilling() && h("details", { "data-k": "refill" }, h("summary", { class: "small" }, t("Change what was given")), fillCard(true))) : "",
    first.length ? h("div", { class: "panel" }, h("h2", {}, t("Files given at the start")), files(first)) : "",
    own.length ? h("div", { class: "panel" }, h("h2", {}, t("Files of this step")), files(own)) : "",
    before.length ? h("div", { class: "panel" }, h("h2", {}, t("From the steps before")), before.map((b) => h("details", { "data-k": b.id, open: before.length === 1 }, h("summary", {}, b.title + (b.worked_by ? " · " + b.worked_by : "")), handoff(b.handoff), files(c.artifacts.filter((a) => a.ticket_id === b.id))))) : "",
    r.usage.calls ? h("p", { class: "small soft" }, t("Model calls: {n}, tokens: {k} thousand", { n: r.usage.calls, k: Math.round((r.usage.input + r.usage.output) / 1000) })) : "");
  root.querySelectorAll("details").forEach((d) => { if (open.has(d.dataset.k)) d.open = true; });
}
