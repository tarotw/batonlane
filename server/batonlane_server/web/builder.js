"use strict";
/* Building workflows, starting them, the skill catalog, and connecting agents.
   Uses h, t, api, get, note, frame and act from index.html. Like there: textContent only, never innerHTML. */

const BUILDER_ZH = {
  "Skills": "Skill 目錄", "New workflow": "建立工作流", "Not finished yet": "還沒完成的",
  "Archive": "封存", "Restore": "還原", "Delete for good": "永久刪除", "Archived ({n})": "已封存（{n}）", "archived by {who}": "由 {who} 封存",
  "Archive “{title}”? Nobody can start or change it until you restore it. Runs that are going on are finished as usual.": "要封存「{title}」嗎？還原之前，沒有人能執行或修改它。進行中的執行會照常做完。",
  "“{title}” is archived. You find it at the end of this page.": "「{title}」已封存，在這一頁最下面可以找到。", "“{title}” is back, and can be started again.": "「{title}」已還原，可以再執行了。", "“{title}” is deleted.": "「{title}」已刪除。",
  "Delete “{title}” with all its versions, for good? This cannot be undone. The records of its runs stay.": "要永久刪除「{title}」和它的所有版本嗎？刪除後無法復原。執行紀錄會保留。",
  "Delete your versions of “{title}” that were never open to others ({n})? This cannot be undone.": "要刪除「{title}」還沒開放的版本嗎（共 {n} 版，都是你寫的）？刪除後無法復原。",
  "Archived by {who}. Nobody can start or change it. Runs that were going on are finished as usual.": "已由 {who} 封存。沒有人能執行或修改它，原本進行中的執行會照常做完。", "This workflow does not exist. It may have been deleted.": "沒有這條工作流，可能已經刪除了。",
  "Untitled": "未命名", "Name it, for example: Nightly regression": "取個名稱，例如：每晚回歸測試", "What is it for?": "用途是什麼？", "{n} steps": "{n} 個步驟", "Open": "打開", "Start": "開始", "Change": "修改", "Delete": "刪除", "Workflow builder": "建立工作流", "Draft": "草稿", "Interview": "訪談", "No steps yet": "還沒有步驟", "No workflows yet": "還沒有工作流",
  "Answer the questions, and the workflow takes shape. You can also change every step by hand.": "回答訪談的問題，工作流會跟著成形，每個步驟也可以直接修改。", "Who does what with which skill, and when it is handed on.": "每條工作流記錄誰用哪個 skill 做哪一步，以及何時交棒。",
  "All skills": "全部 skill", "Uses skills": "使用的 skill", "Owners": "負責人", "Owner": "擁有者", "Version": "版本", "Handed on": "交付內容", "Handoff": "交付內容", "Approval": "核准點", "What if": "退回與分路",
  "What the departments have shared. The builder picks from these.": "各部門貢獻的 skill，建立工作流時會從這裡挑選。", "Last read {when}": "最近同步 {when}", "Departments": "部門", "Used in workflows": "已用於工作流", "Missing": "缺少",
  "The tools that may take and finish steps under your name.": "可以用你的名義接手並完成步驟的工具。",
  "Describe how you work. Batonlane asks about what is missing, finds the skills, and you get a workflow that your colleagues can go on with.": "說說你平常怎麼做事。Batonlane 會追問缺少的部分、幫你對應 skill，最後變成一條同事都能接手的工作流。",
  "Delete this draft and its conversation?": "要刪除這份草稿和對話嗎？", "Not active yet": "尚未啟用",
  "Conversation": "對話", "Your answer": "你的回答", "Send": "送出", "Thinking…": "思考中…", "Reading {what}…": "正在查閱 {what}…", "Looked at: {list}": "查閱了：{list}", "Enter sends, Shift+Enter starts a new line.": "Enter 送出，Shift+Enter 換行。",
  "Try again": "重試", "Go on without the model": "改用固定問題繼續", "Use the model again": "改回語言模型",
  "No language model is connected, so Batonlane asks its fixed questions. You can change everything on the page.": "目前沒有接上語言模型，Batonlane 會依固定的問題來問。頁面上的內容都可以直接修改。",
  "Waiting for a free place, {n} before you…": "排隊中，前面還有 {n} 個…",
  "What it is for": "用途", "Asked for each time: {list}": "每次開始時要提供：{list}",
  "Publish": "發布", "Finish building": "完成", "Everything is decided.": "都決定好了。", "1 thing is still open": "還有 1 件事沒決定", "1 thing is still open. Decide it first.": "還有 1 件事沒決定，決定後才能完成。", "{n} things are still open": "還有 {n} 件事沒決定",
  "{n} things are still open. Decide them first.": "還有 {n} 件事沒決定，決定後才能完成。", "If a reviewer says no, whoever did the step does it again.": "審核不通過時，由做這一步的人重做。", "Suggested": "建議", "Did I understand this correctly?": "這樣理解對嗎？", "Yes, that is right": "沒錯", "No, change it": "不對，要改", "{topic} is not right: ": "{topic}不對：", "No step needs an approval or a review.": "沒有步驟需要核准或審核。", "Waiting for you to confirm": "等你確認", "{step}: {gate}, decided by {who}": "{step}：{gate}，由 {who} 決定", "Give it a name first.": "請先取個名稱。", "Add at least one step first.": "請先加入至少一個步驟。",
  "{id} is ready. Try it yourself before others use it.": "{id} 建好了。開放給別人之前，先自己試跑一次。",
  "goal": "用途是什麼", "steps": "有哪些步驟", "how": "怎麼做", "who": "誰來做", "deliver": "要交給下一個人什麼", "inputs": "每次開始時要填什麼", "gates": "哪裡需要人核准或審核", "rework": "結果不同時怎麼走", "confidential": "哪些步驟碰到機密資料", "Confidential data": "機密資料", "name": "名稱",
  "Mark as settled": "標記為確認過", "Steps appear here as you talk. You can also add them yourself.": "步驟會隨著對話出現在這裡，你也可以自己加。", "Add a step": "加一個步驟", "New step": "新的步驟",
  "Hand over to {who}": "交棒給 {who}", "whoever starts it": "啟動的人", "anyone who is free": "有空的人", "Not decided": "未決定",
  "By hand": "人工", "By hand, a skill is missing": "人工，缺 skill", "The agent itself": "agent 自己做", "Approval before": "開始前核准", "Review after": "完成後審核",
  "Step": "步驟", "How it is done": "執行方式", "The agent, without a special skill": "agent 自己做，不用特別的 skill", "Someone, by hand": "由人動手做", "Missing skill, if one should exist": "缺少的 skill（如果應該要有）",
  "Not in the catalog any more": "目錄裡已經沒有", "Who does it": "負責人", "A colleague": "指定同事", "Account name": "帳號", "What the next person must find": "要留給下一個人的東西", "Instructions": "做法說明",
  "Someone approves before it starts": "開始前要有人核准", "Someone reviews the result": "結果要有人審核", "one of {list}": "{list} 其中一人", " or ": " 或 ", ", then ": "，再由 ", "Then also": "接著還要", "Take this person out": "拿掉這一位",
  "Add another person, who decides after that": "再加一位，前一位同意後才輪到", "For one of several people, write their accounts with commas: bob, eva": "幾個人其中一人就可以的話，帳號用逗號分開：bob, eva",
  "Ways this can turn out": "可能的結果", "One per line, at least two, if what comes next depends on it. Whoever does the step picks one.": "後面要做什麼會看結果時才填。一行一種，至少兩種，做這一步的人會選一種。", "Write at least two results, one per line.": "至少要寫兩種結果，一行一種。",
  "Only done when": "什麼情況下才做", "Nothing ticked: it is always done.": "都不勾就是一定會做。", "“{step}” ended with: {results}": "「{step}」的結果是：{results}",
  "Goes back to an earlier step": "退回較早的步驟", "Add a way back": "加一條退回線", "Back to": "退回到", "When": "什麼情況", "if the result is not right": "結果不對", "Remove this way back": "移除這條退回線", "When something is wrong here, the work can go back and is done again from there.": "在這一步發現問題時，可以退回那一步，從那裡重做。",
  "“{step}” goes back to “{to}”: {when}": "「{step}」發現「{when}」時，退回「{to}」", "“{step}” is only done when “{asked}” ended with: {results}": "「{asked}」的結果是「{results}」，才做「{step}」", "“{step}” ends with “{results}”: “{next}” comes next, as always": "「{step}」的結果是「{results}」時，照常接著做「{next}」", "“{step}” ends with “{results}”: nothing is done after it": "「{step}」的結果是「{results}」時，後面都不做，到此結束",
  "Nothing goes back, and every step is always done.": "沒有退回，也沒有分路，每一步都會做。", "Comes at the end": "最後一起確認", "people": "同事名單", "equipment": "設備清單", "workflows": "現有的工作流", "Who approves": "由誰核准", "Who reviews": "由誰審核", "Comes after": "接在哪些步驟之後", "Close": "收合", "Remove step": "移除步驟", "Add a step after this": "在後面加一步",
  "Start it": "開始這條工作流", "Title": "標題", "Start here": "開始執行", "Copy": "複製", "Copied": "已複製",
  "Use Batonlane to start the workflow {name}": "用 Batonlane 開始工作流 {name}", "Use Batonlane to take {id}": "用 Batonlane 接手 {id}",
  "Versions": "版本", "Fill in {name}.": "請填寫 {name}。",
  "Search": "搜尋", "No skill fits this search.": "沒有符合的 skill。", "The catalog is empty.": "目錄是空的。", "An administrator points Batonlane at the repository or folder with everyone's skills. People can also publish their own.": "管理員把 Batonlane 指到放大家 skill 的 git repo 或資料夾就會出現。每個人也可以自己發布。",
  "Used in {list}": "用在 {list}", "published by {who}": "由 {who} 發布", "Others": "其他", "Show SKILL.md": "顯示 SKILL.md", "{n} skills hardly say what they do": "有 {n} 個 skill 的說明太短，看不出能做什麼", "The interview chooses a skill by its description. One sentence about what goes in and what comes out makes these easier to find.": "訪談會依說明來挑 skill。補一句「需要什麼、產出什麼」，就更容易被挑到。",
  "Skills people are missing": "大家還缺的 skill", "Written down while building a workflow. Whoever can write one of these helps the most.": "這些是建立工作流時記下的缺口，最值得先補。",
  "Used in a workflow, but not in the catalog: {list}": "工作流有用到、但目錄裡沒有：{list}", "{n} folders could not be read": "有 {n} 個資料夾讀不進來", "Publish a skill": "發布一個 skill",
  "Paste the whole SKILL.md. Everyone can read it. Its other files stay with you, so a skill with scripts belongs in the shared repository.": "貼上整份 SKILL.md。所有人都看得到。其他檔案不會上傳，所以有腳本的 skill 請放到共用的 repo。",
  "{id} is in the catalog.": "{id} 已加入目錄。", "Remove": "移除", "{id} is removed.": "{id} 已移除。", "Remove {id} from the catalog?": "要把 {id} 從目錄移除嗎？",
  "Connect an agent": "連接 agent", "1. Install the skill. It works for Claude Code, Codex and OpenCode.": "1. 安裝 skill，Claude Code、Codex、OpenCode 都能用。", "2. Connect. The command shows a link and a code, and you confirm here.": "2. 連線。指令會顯示連結和代碼，回到這裡確認。",
  "Connected": "已連接的", "Nothing is connected yet.": "還沒有連接任何 agent。", "until {when}": "有效到 {when}", "Disconnect": "中斷連接", "Disconnect {id}? Agents there can no longer use Batonlane under your name.": "要中斷 {id} 嗎？那裡的 agent 就不能再用你的名義使用 Batonlane。", "{id} is disconnected.": "{id} 已中斷。",
  "Connect this agent?": "要連接這個 agent 嗎？", "Only confirm if you just started this yourself, and the code is the same as on your screen.": "只有在這是你自己剛剛發起、而且代碼和你畫面上的相同時才確認。", "It can take steps and finish them under your name. It cannot approve anything.": "它可以用你的名義接步驟、完成步驟，但不能核准任何事。",
  "Yes, connect it": "確認連接", "It is connected. Go back to your agent.": "連接完成，回到你的 agent 就可以了。", "This agent is already connected.": "這個 agent 已經連接了。",
  "Files or links that must be attached": "必須附上的檔案或連結", "One name per line. The step cannot be finished without them. * stands for anything, as in log-*.txt.": "一行一個名稱，沒附上就不能完成這一步。* 代表任意文字，例如 log-*.txt。",
  "Who decides": "誰來決定", "anyone who may approve": "任何有核准權限的人", "someone other than its author": "非執行者本人", "Must be attached": "必須附上",
  "Suggestions from people who ran it": "執行過的人提出的建議", "Handled": "已處理", "Press Change to work these in. Batonlane then starts the conversation with them.": "按「修改」就能把這些納入，Batonlane 會從這些建議開始對話。", "{n} suggestions": "{n} 則建議",
  "Close the step": "關閉這個步驟",
  "Sign in with your company account to do this.": "請用公司帳號登入後再操作。",
};
const BUILDER_EN = {
  goal: "What it is for", steps: "Which steps there are", how: "How it is done", who: "Who does it", deliver: "What the next person must find", inputs: "What is filled in at the start", gates: "Where a person approves or reviews", rework: "What happens when it turns out differently", confidential: "Which steps handle confidential data", name: "A name",
};

const TOPICS = [["goal", "Goal"], ["steps", "Steps"], ["how", "Skill"], ["who", "Owners"], ["deliver", "Handoff"], ["inputs", "Inputs"], ["gates", "Approval"], ["rework", "What if"], ["confidential", "Confidential data"], ["name", "Name"]];

const STARTER = "@starter", ANYONE = "@anyone", OTHER = "@other";
const who = (a) => (!a ? t("Not decided") : a === STARTER ? t("whoever starts it") : a === ANYONE ? t("anyone who is free") : a.includes(",") ? t("one of {list}", { list: people(a).join(", ") }) : a);
/* "bob, eva" is whoever of them is free, or either of them. */
const people = (a) => (a || "").split(/[,，、;；\s]+/).map((x) => x.trim().toLowerCase()).filter(Boolean);
const oneJudge = (a) => (!a ? t("anyone who may approve") : a === OTHER ? t("someone other than its author") : people(a).join(t(" or ")));
/* Who decides, one after the other. */
const judges = (list) => (list?.length ? list.map(oneJudge).join(t(", then ")) : oneJudge(null));
/* What a step does when things turn out differently, in sentences. */
function turnsOut(s, steps) {
  const name = (key) => steps.find((x) => x.key === key)?.title || key, out = (s.rework || []).map((r) => t("“{step}” goes back to “{to}”: {when}", { step: s.title, when: r.when, to: name(r.to) }));
  if (s.only_if) out.push(t("“{step}” is only done when “{asked}” ended with: {results}", { step: s.title, asked: name(s.only_if.step), results: s.only_if.results.join(" / ") }));
  const free = (s.results || []).filter((r) => !steps.some((x) => x.only_if?.step === s.key && x.only_if.results.includes(r)));
  const next = steps.filter((x) => x.needs.includes(s.key) && x.only_if?.step !== s.key).map((x) => x.title).join(t(", "));
  if (free.length) out.push(next ? t("“{step}” ends with “{results}”: “{next}” comes next, as always", { step: s.title, results: free.join(" / "), next }) : t("“{step}” ends with “{results}”: nothing is done after it", { step: s.title, results: free.join(" / ") }));
  return out;
}
/* All steps that are finished before this one starts. */
function ancestors(steps, key) {
  const at = Object.fromEntries(steps.map((s) => [s.key, s])), found = new Set(), todo = [...(at[key]?.needs || [])];
  while (todo.length) { const k = todo.pop(); if (!found.has(k) && at[k]) { found.add(k); todo.push(...at[k].needs); } }
  return found;
}
/* After an edit, take out what no longer fits, so that the server never has to refuse it. */
function tidy(d) {
  for (const s of d.steps) {
    if (s.rework?.length) { const before = ancestors(d.steps, s.key); s.rework = s.rework.filter((r) => before.has(r.to)); }
    if (s.only_if) {
      const asked = s.needs.includes(s.only_if.step) && d.steps.find((x) => x.key === s.only_if.step), left = asked ? s.only_if.results.filter((r) => asked.results?.includes(r)) : [];
      s.only_if = left.length ? { step: s.only_if.step, results: left } : null;
    }
    if (s.gate && !s.gate.before) s.approvers = [];
    if (s.gate && !s.gate.after) s.reviewers = [];
  }
}

function field(label, input, hint) {
  return h("div", {}, h("label", { for: input.id }, label), input, hint && h("p", { class: "soft small" }, hint));
}
async function copy(text, button) {
  try {
    await navigator.clipboard.writeText(text);
  } catch { // no clipboard without HTTPS
    const x = h("textarea", {}, text);
    document.body.append(x);
    x.select();
    document.execCommand("copy");
    x.remove();
  }
  button.textContent = t("Copied");
  setTimeout(() => (button.textContent = t("Copy")), 2000);
}
const say = (text, command) => h("div", { class: "say" + (command ? " command" : "") }, h("code", {}, text), h("button", { type: "button", class: "small-button", onclick: (e) => copy(text, e.currentTarget) }, t("Copy")));
async function guard(work) {
  try { return await work(); } catch (e) { if (!(e instanceof Gone)) note(e.message, true); }
}

/* --- the picture of a workflow --- */

/* Steps that can run at the same time share a row. */
function rows(steps) {
  const level = {};
  for (const s of steps) level[s.key] = Math.max(-1, ...s.needs.map((n) => level[n] ?? -1)) + 1;
  const out = [];
  for (const s of steps) (out[level[s.key]] ||= []).push(s);
  return out;
}
/* `edit` is left out when the picture is only to look at. `diffs` says for each step what is different from before. */
function flow(steps, edit, diffs) {
  const byKey = Object.fromEntries(steps.map((s) => [s.key, s]));
  return h("ol", { class: "flow" }, rows(steps).map((row, i) => h("li", {},
    i > 0 && h("div", { class: "arrow" }, handover(row, byKey)),
    h("div", { class: "lane" }, row.map((s) => card(s, steps, edit, diffs && diffs[s.key]))))));
}
function handover(row, byKey) {
  const next = [...new Set(row.filter((s) => s.assignee && (s.assignee === ANYONE || s.needs.some((n) => byKey[n]?.assignee !== s.assignee))).map((s) => who(s.assignee)))];
  return next.length > 0 && h("span", {}, icon("right", true), t("Hand over to {who}", { who: next.join(", ") }));
}
function card(s, steps, edit, diff) {
  const how = s.skill ? h("span", { class: "chip skill" }, s.skill)
    : s.gap ? h("span", { class: "chip gap" }, t("By hand, a skill is missing"))
    : s.by === "person" ? h("span", { class: "chip" }, t("By hand"))
    : s.by === "agent" ? h("span", { class: "chip" }, t("The agent itself"))
    : h("span", { class: "chip open" }, t("Not decided"));
  const open = edit && edit.selected === s.key;
  const cell = (label, value) => h("span", {}, h("span", { class: "key" }, t(label)), value);
  const head = [h("span", { class: "no", "aria-hidden": "true" }, String(steps.indexOf(s) + 1)), h("span", {},
    h("span", { class: "name" }, s.title, s.gate.before && h("span", { class: "chip gate" }, t("Approval before")), s.gate.after && h("span", { class: "chip gate" }, t("Review after")), diff && diff.length > 0 && h("span", { class: "chip gate" }, t(diff === "new" ? "new" : "changed"))),
    !open && h("span", { class: "cells small" }, cell("How it is done", [how, s.gap && h("span", { class: "text soft" }, " " + s.gap)]),
      cell("Who does it", s.assignee ? who(s.assignee) : h("span", { class: "chip open" }, t("Not decided"))),
      s.deliver && cell("Handed on", h("span", { class: "text" }, s.deliver)),
      s.asks?.length > 0 && cell("Asked for", h("span", { class: "text" }, fieldsOf(s.asks))),
      s.outputs?.length > 0 && cell("Must be attached", h("span", { class: "text" }, s.outputs.join(", "))),
      s.gate.before && cell("Who approves", h("span", { class: "text" }, judges(s.approvers))), s.gate.after && cell("Who reviews", h("span", { class: "text" }, judges(s.reviewers))),
      s.results?.length > 0 && cell("Ways this can turn out", h("span", { class: "text" }, s.results.join(" / ")))),
    !open && turnsOut({ ...s, results: [] }, steps).map((x) => h("span", { class: "small text turns" }, icon("turn", true), x)),
    !open && s.instructions && !(diff && diff !== "new" && diff.some(([label]) => label === "Instructions")) && h("span", { class: "small soft text hint-lines" }, s.instructions),
    Array.isArray(diff) && diff.length > 0 && wasNow(diff))];
  return h("div", { class: "card" + (open ? " selected" : "") + (diff && diff.length ? " changed" : ""), "data-step": s.key },
    edit ? h("button", { type: "button", class: "head", id: "head-" + s.key, "aria-expanded": String(open), onclick: () => edit.select(open ? null : s.key) }, head) : h("div", { class: "head" }, head),
    open && editor(s, steps, edit));
}

/* --- the builder --- */

const BEGIN = "@begin"; // selected in place of a step: what is given at the start
let B = null; // { d: the design from the server, skills, selected, queue, busy, timer }

async function build(id) {
  clearTimeout(timer);
  const mine = visit;
  if (B) clearTimeout(B.timer);
  const [d, c] = await Promise.all([get("/designs/" + encodeURIComponent(id)), get("/skills")]);
  if (mine !== visit) return;
  B = { d, skills: c.skills, selected: null, naming: null, queue: [], busy: false, timer: 0 };
  frame(PAGES.find((p) => p[0] === "workflows"), h("div", { class: "studio" }, h("section", { id: "draft" }, h("div", { id: "draft-head" }), h("div", { id: "draft-graph" }), h("div", { id: "draft-step" }), h("div", { id: "draft-list" })), h("section", { id: "chat", "aria-label": t("Conversation") })), "full");
  drawChat();
  drawDraft();
  watch();
}
/* Redrawing between the press and the release of a mouse button would swallow the click, and redrawing while someone
   puts a Chinese word together would break the word. Both wait. */
let held = null, waiting = new Set();
const letGo = () => setTimeout(() => { held = null; const all = waiting; waiting = new Set(); all.forEach((draw) => { if ([drawRun, drawStep].includes(draw) || (document.getElementById("draft") && B)) draw(); }); });
addEventListener("pointerdown", () => { held = "pointer"; }, true);
for (const e of ["pointerup", "pointercancel", "dragend"]) addEventListener(e, letGo, true);
addEventListener("change", (e) => { if (e.target.tagName === "SELECT") letGo(); }, true); // its list swallows the release
addEventListener("compositionstart", () => { held = "word"; }, true);
addEventListener("compositionend", letGo, true);
const later = (draw) => (held ? waiting.add(draw) : draw());

const here = (id) => B && B.d.id === id && document.getElementById("draft");

/* While the model works on an answer, ask for it every second. */
function watch() {
  clearTimeout(B.timer);
  const id = B.d.id;
  if (!B.d.thinking) return;
  B.timer = setTimeout(async () => {
    let d;
    try { d = await get("/designs/" + id); } catch (e) { if (!(e instanceof Gone) && here(id)) watch(); return; }
    if (!here(id)) return;
    if (d.thinking && (d.doing !== B.d.doing || d.ahead !== B.d.ahead)) { Object.assign(B.d, { doing: d.doing, ahead: d.ahead }); later(drawChat); }
    if (!d.thinking && !B.busy) accept(d);
    else if (!d.thinking) B.d.thinking = true;
    watch();
  }, 1000);
}
function accept(d) {
  const talked = JSON.stringify(unconfirmed(d)) !== JSON.stringify(unconfirmed(B.d)) || d.doing !== B.d.doing || d.messages.length !== B.d.messages.length || d.thinking !== B.d.thinking;
  B.d = d;
  if (B.selected && B.selected !== BEGIN && !d.draft.steps.some((s) => s.key === B.selected)) B.selected = null;
  if (talked) later(drawChat);
  later(drawDraft);
}

/* An edit is a function on the draft. If the draft moved on in the meantime, the edit is simply made again on the new one. */
async function change(fn) {
  B.queue.push(fn);
  if (B.busy) return;
  const b = B, path = "/designs/" + b.d.id;
  b.busy = true;
  let tries = 0;
  while (b.queue.length) {
    const draft = structuredClone(b.d.draft), settled = new Set(b.d.settled);
    b.queue[0](draft, settled);
    tidy(draft);
    try {
      const d = await (await api("PUT", path, { rev: b.d.rev, draft, settled: [...settled] })).json();
      b.queue.shift();
      tries = 0;
      if (B === b && here(d.id)) { note(""); accept(d); } else b.d = d;
    } catch (e) {
      if (e.status === 409 && ++tries < 5) { b.d = await get(path).catch(() => b.d); continue; }
      b.queue = [];
      if (!(e instanceof Gone) && B === b) { drawDraft(); note(e.message, true); }
    }
  }
  b.busy = false;
  if (B === b && here(b.d.id)) watch();
}
const changeStep = (key, fn) => change((d) => { const s = d.steps.find((x) => x.key === key); if (s) fn(s, d); });

async function send(path, body) {
  const id = B.d.id;
  B.d.thinking = true;
  if (body.text) B.d.messages = [...B.d.messages, { who: "person", text: body.text }];
  drawChat();
  try {
    const d = await (await api("POST", "/designs/" + id + path, body)).json();
    if (here(id)) { B.d = { ...d, messages: [] }; accept(d); watch(); document.getElementById("answer")?.focus(); }
  } catch (e) {
    if (e instanceof Gone || !here(id)) return;
    const d = await get("/designs/" + id).catch(() => null);
    if (d) { B.d = d; drawChat(); watch(); }
    const again = document.getElementById("answer");
    if (again && !again.value) again.value = body.text || "";
    note(e.message, true);
  }
}

/* What the interviewer understood, for the person to confirm once the steps themselves are clear. Approvals, ways back and
   branches are read from the workflow itself, so what is confirmed is what will happen, and not what the model says about it. */
const LAST = ["inputs", "gates", "rework", "confidential", "name"];
function unconfirmed(d) {
  if (d.open.some((p) => !LAST.includes(p.kind))) return [];
  return d.open.filter((p) => p.kind in d.proposed).map(({ kind }) => {
    if (kind === "rework") return [kind, d.draft.steps.flatMap((s) => turnsOut(s, d.draft.steps)).join("\n") || t("Nothing goes back, and every step is always done.")];
    if (kind !== "gates") return [kind, d.proposed[kind]];
    const lines = d.draft.steps.flatMap((s, i) => [["before", "Approval before", s.approvers], ["after", "Review after", s.reviewers]].filter(([when]) => s.gate[when]).map(([, label, list]) =>
      t("{step}: {gate}, decided by {who}", { step: i + 1 + ". " + s.title, gate: t(label), who: judges(list) })));
    if (d.draft.steps.some((s) => s.gate.after && !s.rework.length)) lines.push(t("If a reviewer says no, whoever did the step does it again."));
    return [kind, lines.join("\n") || t("No step needs an approval or a review.")];
  });
}
/* If the page was behind, the text may have changed under the button. Then the new text has to be confirmed. */
const confirmed = (kind, said) => change((d, settled) => { if (unconfirmed(B.d).some(([k, now]) => k === kind && now === said)) settled.add(kind); });

function drawChat() {
  const d = B.d, last = d.messages[d.messages.length - 1];
  const failed = last && last.error, idle = !d.thinking;
  const old = document.getElementById("answer"), writing = old && old === document.activeElement;
  const box = h("textarea", { id: "answer", rows: 2, maxlength: 4000, placeholder: t("Your answer"), "aria-label": t("Your answer") });
  if (old) box.value = old.value;
  const submit = () => { const text = box.value.trim(); if (text && !B.d.thinking) { box.value = ""; send("/say", { text }); } };
  // Enter also confirms a word in a Chinese input method. That one must not send.
  box.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing && e.keyCode !== 229) { e.preventDefault(); submit(); } });
  const again = (label, mode) => h("button", { type: "button", onclick: () => send("/again", { mode }) }, t(label));
  const log = h("div", { class: "talk", role: "log" },
    d.messages.map((m) => h("div", { class: "bubble " + (m.error ? "bad" : m.who) }, m.who !== "person" && h("span", { class: "key" }, "Batonlane"), text(m.error ? because(m.text) : m.text),
      m.read && h("p", { class: "soft small" }, t("Looked at: {list}", { list: m.read.join(", ") })))),
    d.thinking && h("p", { class: "soft thinking" }, d.doing ? t("Reading {what}…", { what: t(d.doing) }) : d.ahead ? t("Waiting for a free place, {n} before you…", { n: d.ahead }) : t("Thinking…")));
  const label = (kind) => t(TOPICS.find(([k]) => k === kind)[1]);
  const wrong = (kind) => { box.value = t("{topic} is not right: ", { topic: label(kind) }) + box.value; box.focus(); };
  document.getElementById("chat").replaceChildren(
    h("div", { class: "bar-top" }, t("Interview")),
    d.mode === "guided" && !d.model && h("p", { class: "hint" }, t("No language model is connected, so Batonlane asks its fixed questions. You can change everything on the page.")) || "",
    log,
    idle && !unconfirmed(d).length && last && last.options && last.options.length > 0 ? h("div", { class: "options" }, last.options.map((o) =>
      h("button", { type: "button", class: o.suggested && "suggested", onclick: () => send("/say", { text: o.label }) }, o.suggested && [h("span", { class: "tag" }, t("Suggested")), " "], o.label, o.note && h("span", { class: "soft small" }, o.note)))) : "",
    unconfirmed(d).length ? h("div", { class: "confirms" }, unconfirmed(d).map(([kind, said]) => h("div", { class: "confirm", role: "group", "aria-label": label(kind) },
      h("b", {}, label(kind)), " ", h("span", { class: "soft small" }, t("Did I understand this correctly?")), text(said),
      h("div", { class: "row" }, h("button", { type: "button", class: "small-button", onclick: () => confirmed(kind, said) }, t("Yes, that is right")),
        d.mode === "llm" && h("button", { type: "button", class: "link small", onclick: () => wrong(kind) }, t("No, change it")))))) : "",
    idle && failed ? h("div", { class: "actions" }, again("Try again", null), d.mode === "llm" && again("Go on without the model", "guided")) : "",
    idle && d.model && d.mode === "guided" ? h("button", { type: "button", class: "link small", onclick: () => send("/again", { mode: "llm" }) }, t("Use the model again")) : "",
    h("form", { onsubmit: (e) => { e.preventDefault(); submit(); } }, box, h("div", { class: "row" }, h("button", { class: "go", disabled: d.thinking }, t("Send")), h("span", { class: "soft small" }, t("Enter sends, Shift+Enter starts a new line.")))));
  log.scrollTop = log.scrollHeight;
  if (writing) { box.focus({ preventScroll: true }); box.setSelectionRange(old.selectionStart, old.selectionEnd); }
}

/* Redraw the draft, but leave whoever is typing in it alone: same field, same text, same cursor. */
function drawDraft() {
  const root = document.getElementById("draft"), active = document.activeElement;
  const typing = root.contains(active) && active.id ? { id: active.id, value: active.value, start: active.selectionStart, end: active.selectionEnd } : null;
  const wasOpen = root.querySelector("details.todo")?.open;
  const { draft, open } = B.d;
  const name = h("input", { id: "wf-name", value: draft.title || draft.name, maxlength: 100, placeholder: t("Name it, for example: Nightly regression"),
    onchange: (e) => { const v = e.target.value.trim(); change((d) => { d.title = v; if (!B.d.base) d.name = ""; }); } }); // the server makes the name for addresses out of it
  const about = h("textarea", { id: "wf-about", rows: 2, maxlength: 2000, placeholder: t("What is it for?"), onchange: (e) => { const v = e.target.value; change((d) => { d.description = v; }); } }, draft.description);
  const edit = { selected: B.selected, select: (key) => { B.selected = key; B.naming = null; drawDraft(); const x = key && document.getElementById(key === BEGIN ? "in-0-label" : "s-title"); if (x) x.focus({ preventScroll: true }); else document.getElementById("head-" + key)?.focus(); } };
  const confirming = unconfirmed(B.d).length > 0;
  const points = open.map((p) => {
    const i = draft.steps.findIndex((s) => s.key === p.step), label = t(p.kind);
    return h("li", {}, p.step ? h("button", { type: "button", class: "link", onclick: () => edit.select(p.step) }, i + 1 + ". " + draft.steps[i].title + ": " + label) : label,
      p.kind in B.d.proposed ? h("span", { class: "soft small" }, " " + t(confirming ? "Waiting for you to confirm" : "Comes at the end"))
        : ["inputs", "gates", "rework", "confidential"].includes(p.kind) && [" ", h("button", { type: "button", class: "small-button", onclick: () => change((d, settled) => settled.add(p.kind)) }, t("Mark as settled"))]);
  });
  // Until there are steps, nothing about steps can be settled, and what to hand on depends on who comes next.
  const left = new Set(open.map((p) => p.kind));
  if (!draft.steps.length) for (const [kind] of TOPICS) if (kind !== "goal" && (kind !== "name" || !draft.name)) left.add(kind);
  if (left.has("who") && draft.steps.length > 1) left.add("deliver");
  const steps = draft.steps, own = B.selected && steps.find((s) => s.key === B.selected), asGraph = view === "graph";
  const put = (id, ...parts) => document.getElementById(id).replaceChildren(...parts.flat(Infinity).filter(Boolean));
  put("draft-head", h("div", { class: "studio-top" },
    h("a", { class: "up", href: "#/workflows", "aria-label": t("Workflows"), title: t("Workflows") }, icon("back")),
    h("div", { class: "called" }, h("label", { for: "wf-name", class: "unseen" }, t("Name")), name, h("label", { for: "wf-about", class: "unseen" }, t("What it is for")), about),
    open.length ? h("details", { class: "todo", open: wasOpen }, h("summary", {}, t(open.length === 1 ? "1 thing is still open" : "{n} things are still open", { n: open.length })), h("ul", {}, points)) : h("p", { class: "settled" }, icon("check", true), t("Everything is decided.")),
    viewSwitch(drawDraft), h("button", { type: "button", class: "go", onclick: publish }, t("Finish building"))),
    h("ol", { class: "topics", "aria-label": t("Progress") }, TOPICS.map(([kind, label]) => h("li", { class: !left.has(kind) && "done" }, !left.has(kind) && icon("check", true), t(label)))));
  const begins = B.selected === BEGIN, begin = () => edit.select(begins ? null : BEGIN);
  const startFields = () => [h("p", { class: "soft small" }, t("Whoever starts the workflow fills these in or uploads them. Every step can use them.")), asksEditor("in", draft.inputs, (fn) => change((d) => { d.inputs = d.inputs.map(asked); fn(d.inputs, d); }))];
  root.classList.toggle("editing", asGraph && (begins || !!own));
  document.getElementById("draft-graph").hidden = !asGraph;
  document.getElementById("draft-list").hidden = asGraph;
  const add = (label) => h("button", { type: "button", onclick: () => addStep(steps.length ? steps[steps.length - 1].key : null) }, icon("plus", true), t(label));
  if (asGraph) {
    put("draft-list"); // it has the same fields
    put("draft-step", begins ? [h("div", { class: "bar-top" }, h("span", { class: "grow" }, t("Given at the start")), h("button", { type: "button", class: "plain", "aria-label": t("Close"), title: t("Close"), onclick: begin }, icon("close", true))), h("div", { class: "editor" }, startFields())] : own && [h("div", { class: "bar-top" }, h("span", { class: "no" }, String(steps.indexOf(own) + 1)), h("span", { class: "grow" }, own.title), h("button", { type: "button", class: "plain", "aria-label": t("Close the step"), title: t("Close the step"), onclick: () => edit.select(null) }, icon("close", true))), editor(own, steps, edit)]);
    const g = graph("draft-" + B.d.id, steps, { full: true, dir: "down", selected: B.selected, select: (key) => edit.select(key === B.selected ? null : key), inputs: draft.inputs, begin, open: new Set(open.map((p) => p.step).filter(Boolean)), film: () => preview(steps, draft.inputs), routes: routesOf(steps),
      edit: { insert: insertStep, connect: connectSteps, cut: (a, b) => changeStep(b, (s) => { s.needs = s.needs.filter((n) => n !== a); }), assign: (key, lane) => { const s = steps.find((x) => x.key === key); note(t("{who} takes over: {step}", { who: who(lane), step: s.title })); changeStep(key, (x) => { x.assignee = lane; }); } } });
    const at = document.getElementById("draft-graph");
    if (g.parentNode !== at) at.append(g);
    at.querySelector(".g-empty")?.remove();
    if (!steps.length) at.append(h("div", { class: "g-empty" }, h("div", { class: "g-ghost", "aria-hidden": "true" }, h("i"), h("i"), h("i")), h("b", {}, t("No steps yet")), h("p", { class: "soft" }, t("Steps appear here as you talk. You can also add them yourself.")), add("Add a step")));
  } else {
    put("draft-step");
    put("draft-list", steps.length > 0 && h("div", { class: "panel given" }, h("button", { type: "button", class: "g-begin", id: "head-" + BEGIN, "aria-expanded": String(begins), onclick: begin }, icon("run", true), h("span", {}, h("b", {}, t("Given at the start")), " ", h("span", { class: "small soft" }, draft.inputs.length ? t("Asked for each time: {list}", { list: fieldsOf(draft.inputs) }) : t("Nothing is asked for at the start.")))), begins && startFields()), steps.length ? flow(steps, edit) : empty("flow", t("No steps yet"), t("Steps appear here as you talk. You can also add them yourself.")), add("Add a step"));
  }
  if (B.fresh && B.fresh === B.selected && draft.steps.some((s) => s.key === B.fresh)) {
    B.fresh = null;
    const x = document.getElementById("s-title");
    x.focus();
    x.select();
  } else if (typing) {
    const x = document.getElementById(typing.id);
    if (x) {
      if (["INPUT", "TEXTAREA"].includes(x.tagName) && x.type !== "checkbox") x.value = typing.value;
      x.focus({ preventScroll: true });
      if (typing.start !== null && typing.start !== undefined && x.setSelectionRange) try { x.setSelectionRange(typing.start, typing.end); } catch { /* not a text field */ }
    }
  }
}
function addStep(after) {
  let n = B.d.draft.steps.length + 1;
  while (B.d.draft.steps.some((s) => s.key === "step-" + n)) n++;
  const key = "step-" + n;
  change((d) => {
    B.selected = B.fresh = key; B.naming = null; // here and not before, because an earlier edit may still be on its way
    // Whatever came after now comes after the new step.
    if (after) for (const s of d.steps) if (s.needs.includes(after)) swapNeed(s, after, key);
    d.steps.push({ key, title: t("New step"), needs: after ? [after] : [] });
  });
}
/* A step of its own between two others, or after one without moving the rest. Without `a` it becomes the first one. */
function insertStep(a, b) {
  if (!b) return addStep(a);
  let n = B.d.draft.steps.length + 1;
  while (B.d.draft.steps.some((s) => s.key === "step-" + n)) n++;
  const key = "step-" + n;
  change((d) => {
    B.selected = B.fresh = key; B.naming = null;
    const next = d.steps.find((s) => s.key === b);
    if (!next) return;
    if (a) swapNeed(next, a, key); else next.needs = [key];
    d.steps.push({ key, title: t("New step"), needs: a ? [a] : [] });
  });
}
/* A step that depends on the result of `a` still has to come after it, also with a new step in between. */
function swapNeed(s, a, key) { s.needs = s.needs.flatMap((x) => (x !== a ? [x] : s.only_if?.step === a ? [a, key] : [key])); }
function connectSteps(a, b) {
  const { steps } = B.d.draft, before = new Set([a]);
  for (const s of [...steps].reverse()) if (before.has(s.key)) s.needs.forEach((n) => before.add(n));
  if (before.has(b)) return note(t("It would go round in a circle."), true);
  changeStep(b, (s) => { if (!s.needs.includes(a)) s.needs.push(a); });
}
function removeStep(key) {
  B.selected = null;
  change((d) => {
    const gone = d.steps.find((s) => s.key === key);
    d.steps = d.steps.filter((s) => s.key !== key);
    for (const s of d.steps) if (s.needs.includes(key)) s.needs = [...new Set([...s.needs.filter((x) => x !== key), ...gone.needs])];
  });
}
/* One of a few choices, or a colleague's account. B.naming remembers that someone chose to write a name, because saving
   the field before it redraws the page. */
function person(id, value, choices, set, label) {
  const known = !value || choices.some(([v]) => v === value), naming = B.naming === id || !known;
  const list = h("datalist", { id: id + "-people" });
  const account = h("input", { id: id + "-account", list: list.id, value: known ? "" : value, placeholder: t("Account name"), "aria-label": t("Account name"), title: t("For one of several people, write their accounts with commas: bob, eva"), autocomplete: "off", spellcheck: "false",
    oninput: (e) => findPeople(e.target.value, list), onchange: (e) => { const v = people(e.target.value).join(", "); if (v) { B.naming = null; set(v); } } });
  const pick = h("select", { id, "aria-label": label, onchange: (e) => {
    const v = e.target.value;
    B.naming = v === "name" ? id : null;
    account.hidden = v !== "name";
    if (v === "name") account.focus(); else set(v || null);
  } }, [...choices, ["name", t("A colleague")]].map(([v, label]) => h("option", { value: v, selected: v === (naming ? "name" : value || "") }, label)));
  account.hidden = !naming;
  return h("div", { class: "row" }, pick, account, list);
}
function editor(s, steps, edit) {
  const area = (id, value, set, rows = 2) => h("textarea", { id, rows, onchange: (e) => { const v = e.target.value; changeStep(s.key, (x) => set(x, v)); } }, value);
  const owners = Map.groupBy ? Map.groupBy(B.skills, (x) => x.owner || t("Others")) : B.skills.reduce((m, x) => m.set(x.owner || t("Others"), [...(m.get(x.owner || t("Others")) || []), x]), new Map());
  const known = B.skills.find((x) => x.name === s.skill);
  const now = s.skill ? "skill:" + s.skill : s.by || "";
  const option = (value, label, title) => h("option", { value, selected: value === now, title }, label);
  const how = h("select", { id: "s-how", onchange: (e) => { const v = e.target.value; changeStep(s.key, (x) => { x.skill = v.startsWith("skill:") ? v.slice(6) : null; x.by = v.startsWith("skill:") ? "agent" : v || null; if (x.by !== "person") x.gap = ""; }); } },
    option("", t("Not decided")), option("agent", t("The agent, without a special skill")), option("person", t("Someone, by hand")),
    s.skill && !known && option(now, s.skill + " (" + t("Not in the catalog any more") + ")"),
    [...owners].map(([owner, list]) => h("optgroup", { label: owner }, list.map((x) => option("skill:" + x.name, x.name, x.description)))));
  const whom = person("s-who", s.assignee, [["", t("Not decided")], [STARTER, t("whoever starts it")], [ANYONE, t("anyone who is free")]], (v) => changeStep(s.key, (x) => { x.assignee = v; }));
  const check = (id, label, on, set) => h("label", { class: "check", for: id }, h("input", { type: "checkbox", id, checked: on, onchange: (e) => { const v = e.target.checked; changeStep(s.key, (x) => set(x, v)); } }), label);
  // The people who decide, one after the other. Nobody checks their own work, unless someone says so.
  const gate = (when, field, label, name) => [check("s-" + when, t(label), s.gate[when], (x, v) => { x.gate[when] = v; x[field] = v ? [OTHER] : []; }),
    s.gate[when] && h("div", { class: "judges" }, h("label", { for: `s-${when}-0` }, t(name)), (s[field].length ? s[field] : [null]).map((one, i, all) => h("div", { class: "row" }, i > 0 && h("span", { class: "small soft" }, t("Then also")),
      person(`s-${when}-${i}`, one, [...(all.length === 1 ? [["", t("anyone who may approve")]] : []), [OTHER, t("someone other than its author")]], (v) => changeStep(s.key, (x) => { if (v) x[field][i] = v; else x[field] = []; }), t(name)),
      all.length > 1 && h("button", { type: "button", class: "plain", "aria-label": t("Take this person out"), title: t("Take this person out"), onclick: () => changeStep(s.key, (x) => x[field].splice(i, 1)) }, icon("close", true)))),
    s[field].length < 5 && h("button", { type: "button", class: "link small", id: `s-${when}-more`, onclick: () => changeStep(s.key, (x) => { x[field] = x[field].length ? [...x[field], OTHER] : [OTHER, OTHER]; }) }, t("Add another person, who decides after that")))];
  // The results of this step, which results of earlier ones it depends on, and where it can go back to.
  const before = ancestors(steps, s.key), forks = steps.filter((x) => before.has(x.key) && x.results.length > 0);
  const results = h("textarea", { id: "s-results", rows: Math.max(2, s.results.length + 1), onchange: (e) => {
    const list = [...new Set(e.target.value.split("\n").map((x) => x.trim().slice(0, 100)).filter(Boolean))].slice(0, 10);
    if (list.length === 1) return note(t("Write at least two results, one per line."), true);
    changeStep(s.key, (x, d) => { // a result with a new name keeps the steps that depend on it
      const old = x.results;
      if (old.length === list.length) for (const y of d.steps) if (y.only_if?.step === s.key) y.only_if.results = y.only_if.results.map((r) => list[old.indexOf(r)] ?? r);
      x.results = list;
    });
  } }, s.results.join("\n"));
  const condition = (x) => h("div", {}, h("p", { class: "small" }, t("“{step}” ended with: {results}", { step: steps.indexOf(x) + 1 + ". " + x.title, results: "" })), x.results.map((r, i) => check(`s-if-${x.key}-${i}`, r, s.only_if?.step === x.key && s.only_if.results.includes(r), (y, v) => {
    const now = y.only_if?.step === x.key ? y.only_if.results : [], next = v ? [...now, r] : now.filter((z) => z !== r);
    y.only_if = next.length ? { step: x.key, results: next } : null;
    if (next.length && !y.needs.includes(x.key)) y.needs.push(x.key);
  })));
  const wayBack = (r, i) => h("div", { class: "route" }, h("div", { class: "row" }, h("select", { id: "s-back-" + i, "aria-label": t("Back to"), onchange: (e) => { const v = e.target.value; changeStep(s.key, (x) => { x.rework[i].to = v; }); } }, steps.filter((x) => before.has(x.key)).map((x) => h("option", { value: x.key, selected: x.key === r.to }, steps.indexOf(x) + 1 + ". " + x.title))),
      h("button", { type: "button", class: "plain", "aria-label": t("Remove this way back"), title: t("Remove this way back"), onclick: () => changeStep(s.key, (x) => x.rework.splice(i, 1)) }, icon("close", true))),
    h("input", { id: `s-back-${i}-when`, value: r.when, maxlength: 500, "aria-label": t("When"), placeholder: t("When"), onchange: (e) => { const v = e.target.value.trim(); if (v) changeStep(s.key, (x) => { x.rework[i].when = v; }); } }));
  // A step cannot come after something that waits for it.
  const after = new Set([s.key]);
  for (const x of steps) if (x.needs.some((n) => after.has(n))) after.add(x.key);
  const earlier = steps.filter((x) => !after.has(x.key));
  return h("div", { class: "editor" },
    field(t("Step"), h("input", { id: "s-title", value: s.title, maxlength: 200, onchange: (e) => { const v = e.target.value.trim(); if (v) changeStep(s.key, (x) => { x.title = v; }); } })),
    field(t("How it is done"), how, known && known.description),
    s.by === "person" && field(t("Missing skill, if one should exist"), area("s-gap", s.gap, (x, v) => { x.gap = v.trim(); })),
    h("div", {}, h("label", { for: "s-who" }, t("Who does it")), whom),
    h("fieldset", {}, h("legend", {}, t("Asked of whoever does this step")), h("p", { class: "soft small" }, t("What only exists once the work has come this far, such as a log or a measured number.")), asksEditor("s-asks", s.asks, (fn) => changeStep(s.key, (x, d) => { x.asks = (x.asks || []).map(asked); fn(x.asks, d); }))),
    field(t("What the next person must find"), area("s-deliver", s.deliver, (x, v) => { x.deliver = v; })),
    gate("before", "approvers", "Someone approves before it starts", "Who approves"),
    gate("after", "reviewers", "Someone reviews the result", "Who reviews"),
    before.size > 0 && h("fieldset", { id: "s-ways-back" }, h("legend", {}, t("Goes back to an earlier step")), h("p", { class: "soft small" }, t("When something is wrong here, the work can go back and is done again from there.")), s.rework.map(wayBack),
      s.rework.length < 10 && h("button", { type: "button", class: "link small", id: "s-back-more", onclick: () => changeStep(s.key, (x, d) => { x.rework.push({ to: s.needs[0] ?? [...ancestors(d.steps, s.key)][0], when: t("if the result is not right") }); }) }, t("Add a way back"))),
    field(t("Ways this can turn out"), results, t("One per line, at least two, if what comes next depends on it. Whoever does the step picks one.")),
    forks.length > 0 && h("fieldset", { id: "s-only-if" }, h("legend", {}, t("Only done when")), forks.map(condition), h("p", { class: "soft small" }, t("Nothing ticked: it is always done."))),
    field(t("Files or links that must be attached"), area("s-outputs", s.outputs.join("\n"), (x, v) => { x.outputs = [...new Set(v.split("\n").map((o) => o.trim()).filter(Boolean))]; }), t("One name per line. The step cannot be finished without them. * stands for anything, as in log-*.txt.")),
    field(t("Instructions"), area("s-instructions", s.instructions, (x, v) => { x.instructions = v; }, 4)),
    earlier.length > 0 && h("fieldset", {}, h("legend", {}, t("Comes after")), earlier.map((x) => check("s-need-" + x.key, steps.indexOf(x) + 1 + ". " + x.title, s.needs.includes(x.key), (y, v) => { y.needs = v ? [...y.needs, x.key] : y.needs.filter((n) => n !== x.key); }))),
    h("div", { class: "actions" }, h("button", { type: "button", onclick: () => edit.select(null) }, t("Close")), h("button", { type: "button", onclick: () => addStep(s.key) }, t("Add a step after this")), h("button", { type: "button", class: "stop push", onclick: () => removeStep(s.key) }, t("Remove step"))));
}
let peopleTimer = 0;
function findPeople(text, list) {
  clearTimeout(peopleTimer);
  const last = text.split(/[,，、]/).pop().trim(), before = people(text.slice(0, text.length - last.length)).map((x) => x + ", ").join(""); // of several, the one being written
  if (last.length < 2) return;
  peopleTimer = setTimeout(async () => {
    const found = await get("/people?q=" + encodeURIComponent(last)).catch(() => []);
    list.replaceChildren(...found.map((p) => h("option", { value: before + p.username }, p.name)));
  }, 250);
}
async function publish() {
  while (B.busy) await new Promise((r) => setTimeout(r, 50));
  const { draft, open, id } = B.d;
  if (!draft.steps.length) return note(t("Add at least one step first."), true);
  if (!draft.name) { note(t("Give it a name first."), true); return document.getElementById("wf-name").focus(); }
  if (open.length) {
    const todo = document.querySelector("#draft details.todo");
    todo.open = true;
    todo.scrollIntoView({ block: "center" });
    return note(t(open.length === 1 ? "1 thing is still open. Decide it first." : "{n} things are still open. Decide them first.", { n: open.length }), true);
  }
  await guard(async () => {
    const r = await (await api("POST", "/designs/" + id + "/publish")).json();
    flash = t("{id} is ready. Try it yourself before others use it.", { id: draft.title || r.name });
    location.hash = "#/workflows/" + r.name;
  });
}

/* --- workflows --- */

async function design(base, version) {
  await guard(async () => { location.hash = "#/build/" + (await (await api("POST", "/designs", { lang, base, version })).json()).id; });
}
workflows.load = async () => { const [list, drafts, ideas, asked] = await Promise.all([get("/workflows"), get("/designs"), get("/suggestions"), get("/reviews")]); return { list, drafts, ideas, asked }; };
/* The person's own newest version, if it is newer than the one that everyone uses. */
function ownNewest(versions) {
  const active = versions.find((w) => w.state === "active"), own = versions.find((w) => w.state === "draft" && w.created_by === me.name);
  return own && (!active || own.version > active.version) ? own : null;
}
const reviewOf = (asked, w) => asked.find((x) => x.name === w.name && x.version === w.version);
function openness(w, asked) {
  if (w.state === "active") return h("span", { class: "state active" }, t("Open to everyone"));
  const x = reviewOf(asked, w);
  if (x && !x.closed_at) return h("span", { class: "state review" }, t("Waiting for {who}", { who: reviewing(x.reviewer) }));
  return h("span", { class: "state" + (x && x.approved === false ? " failed" : "") }, t(x && x.approved === false ? "Sent back" : "Only you can see it"));
}
/* Putting workflows away. Whoever owns one may do it, and administrators. */
const mayPutAway = (owner) => me.scopes.includes("admin") || (owner === me.name && (me.human || mayDecide()));
const flowPath = (name) => "/workflows/" + encodeURIComponent(name);
function putAway(label, title, method, path, question, done, cls = "", count) {
  return h("button", { type: "button", class: cls, "aria-label": t(label) + " " + title, onclick: () => (!question || confirm(t(question, { title, n: count }))) && guard(async () => {
    await api(method, path);
    flash = t(done, { title });
    if (location.hash === "#/workflows") await show(true); else location.hash = "#/workflows";
  }) }, t(label));
}
const archiveButton = (name, title, cls) => putAway("Archive", title, "POST", flowPath(name) + "/archive", "Archive “{title}”? Nobody can start or change it until you restore it. Runs that are going on are finished as usual.", "“{title}” is archived. You find it at the end of this page.", cls);
const restoreButton = (name, title, cls) => putAway("Restore", title, "POST", flowPath(name) + "/restore", "", "“{title}” is back, and can be started again.", cls);
const deleteButton = (name, title, cls) => putAway("Delete for good", title, "DELETE", flowPath(name), "Delete “{title}” with all its versions, for good? This cannot be undone. The records of its runs stay.", "“{title}” is deleted.", cls);
const neverOpen = (versions) => versions.filter((w) => w.state === "draft" && w.created_by === me.name).length;
const discardButton = (name, title, count, cls) => putAway("Delete", title, "DELETE", flowPath(name) + "/drafts", "Delete your versions of “{title}” that were never open to others ({n})? This cannot be undone.", "“{title}” is deleted.", cls, count);
const lastOpen = (versions) => versions.find((w) => w.version === w.archived_version);

function workflows({ list, drafts, ideas, asked }) {
  const names = [...new Set(list.map((w) => w.name))], told = (name) => ideas.filter((x) => x.workflow === name).length;
  const groups = names.map((name) => { const all = list.filter((w) => w.name === name); return { name, all, active: all.find((w) => w.state === "active"), own: ownNewest(all), owner: all[0].owner, archived: lastOpen(all) }; });
  const away = groups.filter((x) => x.archived), shown = groups.filter((x) => !x.archived && (x.active || x.own));
  return [
    title(t("Workflows"), t("Who does what with which skill, and when it is handed on."), h("button", { class: "go", onclick: () => design(null) }, icon("plus", true), t("New workflow"))),
    !shown.length && !drafts.length && empty("flow", t("No workflows yet"), t("Describe how you work. Batonlane asks about what is missing, finds the skills, and you get a workflow that your colleagues can go on with.")),
    drafts.length > 0 && [h("h2", {}, t("Not finished yet")), h("ul", { class: "panel table plain list" }, drafts.map((d) => {
      const title = d.title || d.name || (d.description || "").slice(0, 60) || t("Untitled");
      return h("li", { class: "row" }, h("a", { href: "#/build/" + d.id }, title), h("span", { class: "small soft" }, t("{n} steps", { n: d.steps }) + " · " + when(d.updated_at)),
        h("button", { class: "link quiet small push", "aria-label": t("Delete") + " " + title, onclick: () => confirm(t("Delete this draft and its conversation?")) && guard(async () => { await api("DELETE", "/designs/" + d.id); show(true); }) }, t("Delete")));
    }))],
    shown.length > 0 && drafts.length > 0 && h("h2", {}, t("Workflows")),
    shown.map(({ name, all, active, own, owner }) => {
      const w = active || own, href = "#/workflows/" + encodeURIComponent(name);
      return h("section", { class: "panel", "data-workflow": name },
        h("div", { class: "row" }, h("h3", {}, h("a", { href }, called(w))), h("span", { class: "small soft" }, owner), openness(w, asked), active && own && h("a", { class: "small", href }, t("Your version {n} is not open yet", { n: own.version })),
          told(name) > 0 && h("a", { class: "small", href }, t("{n} suggestions", { n: told(name) })),
          h("span", { class: "push row" }, active ? mayPutAway(owner) && archiveButton(name, called(w), "link quiet small") : discardButton(name, called(w), neverOpen(all), "link quiet small"), h("a", { class: "button small-button" + (active ? " go" : ""), href }, t(active ? "Run" : "Open")))),
        w.about.description && h("p", { class: "text soft" }, w.about.description),
        h("div", { class: "chain" }, w.about.steps.map((s, i) => [i > 0 && icon("next", true), h("span", {}, s.title)])));
    }),
    away.length > 0 && h("details", { class: "panel", id: "archived", "data-k": "archived" }, h("summary", {}, t("Archived ({n})", { n: away.length })), away.map(({ name, owner, archived: w }) =>
      h("div", { class: "step row", "data-archived": name }, h("a", { href: "#/workflows/" + encodeURIComponent(name) }, called(w)), h("span", { class: "small soft" }, owner + " · " + t("archived by {who}", { who: w.archived_by }) + " · " + when(w.archived_at)),
        mayPutAway(owner) && h("span", { class: "push row" }, restoreButton(name, called(w), "small-button"), deleteButton(name, called(w), "link quiet small"))))),
  ];
}
/* The steps of a finished workflow: the graph with one step next to it, or all of them below each other. */
const shownStep = {};
function stepsOf(id, { steps, fields: inputs }, diffs, begin) {
  const key = steps.some((s) => s.key === shownStep[id]) ? shownStep[id] : (steps.find((s) => diffs?.[s.key]?.length) || steps[0]).key;
  return [h("div", { class: "heading" }, h("h2", {}, t("Steps")), viewSwitch(() => show(true))),
    view === "list" ? [begin, flow(steps, null, diffs)]
      : h("div", { class: "stage" }, h("div", {}, graph(id, steps, { selected: key, select: (k) => { shownStep[id] = k; show(true); }, inputs, diffs, routes: routesOf(steps), film: () => preview(steps, inputs) })), h("div", {}, begin, card(steps.find((s) => s.key === key), steps, null, diffs && diffs[key])))];
}
/* What people who ran the workflow would change about it. */
function heard(ideas, mayClose) {
  return ideas.length > 0 && [h("h2", {}, t("Suggestions from people who ran it")), mayClose && h("p", { class: "soft" }, t("Press Change to work these in. Batonlane then starts the conversation with them.")),
    h("section", { class: "panel" }, ideas.map((x) => {
      const area = h("div", { class: "step", "data-idea": x.id });
      area.append(h("div", { class: "row" }, h("b", {}, x.step_title), h("a", { class: "small soft", href: "#/cases/" + x.case_id }, x.ticket_id), h("span", { class: "small soft" }, t("by {who}", { who: x.created_by }) + " · " + t("Version {n}", { n: x.version }) + " · " + when(x.created_at))),
        text(x.text), h("div", { class: "problem", role: "alert" }));
      if (mayClose) area.append(h("div", { class: "actions" }, h("button", { onclick: () => act(area, "/suggestions/" + x.id + "/close", null, "") }, t("Handled"))));
      return area;
    }))];
}
/* The same rules as on the server, which has the last word. */
function mayOpen(w) {
  if (me.scopes.includes("admin")) return true;
  if (w.activated_by && w.owner === me.name) return true;
  return mayDecide() && w.created_by !== me.name && w.owner === w.created_by && !w.activated_by;
}
function workflowPage({ list, ideas, asked }, name) {
  const versions = list.filter((w) => w.name === name), active = versions.find((w) => w.state === "active"), away = lastOpen(versions), own = away ? null : ownNewest(versions);
  if (!versions.length) return h("p", { class: "message bad" }, t("This workflow does not exist. It may have been deleted."));
  const owner = versions[0].owner, w = active || own || away;
  return [
    title(w ? called(w) : name, w && [w.about.description, h("br"), h("span", { class: "small" }, [t("Owner") + " " + owner, active && t("Version {n}", { n: active.version })].filter(Boolean).join(" · "))], active && [!own && h("button", { onclick: () => design(name) }, t(owner === me.name ? "Change" : "Suggest a change")), mayPutAway(owner) && archiveButton(name, called(w))], ["workflows", "Workflows", w ? called(w) : name]),
    away && h("div", { class: "panel", id: "away" }, h("p", {}, t("Archived by {who}. Nobody can start or change it. Runs that were going on are finished as usual.", { who: away.archived_by })),
      mayPutAway(owner) && h("div", { class: "actions" }, restoreButton(name, called(away), "go"), deleteButton(name, called(away), "stop"))),
    own && ownVersion(own, reviewOf(asked, own), owner, discardButton(name, called(own), neverOpen(versions), "small-button")),
    w && stepsOf("wf-" + name, (own || w).about, own && active ? changesOf(active.about, own.about).steps : null, active && starter(active)),
    heard(ideas.filter((x) => x.workflow === name), !away && (mayDecide() || owner === me.name)),
    h("details", { class: "panel", "data-k": "versions", open: !w }, h("summary", {}, t("Versions")), versions.map((w) => {
      const id = w.name + "@" + w.version, area = h("div", { class: "step" }), x = reviewOf(asked, w);
      area.append(
        h("div", { class: "row" }, h("b", {}, t("Version {n}", { n: w.version })), state(w.state), h("span", { class: "small soft" }, t("by {who}", { who: w.created_by }), x && !x.closed_at && " · " + t("Waiting for {who}", { who: reviewing(x.reviewer) }))),
        ...(active && active !== w ? [h("details", { "data-k": "d" + id }, h("summary", { class: "small" }, t("Changes from the active version ({id})", { id: name + "@" + active.version })),
          active.source === w.source ? h("p", { class: "soft" }, t("Same as the active version.")) : diff(active.source, w.source))] : []),
        h("details", { "data-k": "s" + id }, h("summary", { class: "small" }, t("Show the file")), h("pre", {}, w.source.split("\n").map((l) => h("div", {}, l)))),
        h("div", { class: "problem", role: "alert" }));
      if (w !== active && !away && mayOpen(w)) area.append(h("div", { class: "actions" }, h("button", { onclick: () =>
        confirm(t("Use {id} from now on? What already runs keeps its version.", { id })) &&
        act(area, "/workflows/" + encodeURIComponent(w.name) + "/" + w.version + "/activate", null, t("{id} is now active.", { id })) }, t("Activate"))));
      return area;
    })),
  ];
}
/* Fill in what differs each time, and the first step opens right away. A trial belongs to one person alone. */
function starter(w, trial) {
  const at = (trial ? "try-" + w.name + w.version : "in") + "-";
  const form = askForm(w.about.fields, at + "f");
  const name = h("input", { id: at + "-title", maxlength: 200, placeholder: called(w), "data-keep": true });
  const project = h("input", { id: at + "-project", class: "project", value: me.projects.includes("*") ? "default" : me.projects[0] || "default", required: true });
  const go = h("button", { class: "go" }, t(trial ? "Start a trial" : "Start here"));
  return h("form", { class: trial ? "quote" : "panel", onsubmit: async (e) => {
    e.preventDefault();
    go.disabled = true;
    const label = go.textContent, box = e.target;
    await guard(async () => {
      const words = form.words();
      if (box.querySelector(".chosen li")) go.textContent = t("Uploading…");
      const values = await form.read();
      const c = await (await api("POST", "/cases", { workflow: w.name, inputs: values, project: project.value.trim(), goal: w.about.description.slice(0, 4000), title: name.value.trim() || [called(w), ...words].join(" ").replace(/\s+/g, " ").slice(0, 200), trial: trial ? w.version : null })).json();
      box.querySelectorAll("[data-keep], input[type=file]").forEach((x) => (x.value = ""));
      const mine = me.human && c.tickets.find((x) => x.state === "ready" && forMe(x));
      if (mine && mine.by !== "person") {
        try { const r = await (await api("POST", "/tickets/" + encodeURIComponent(mine.id) + "/run", { lang, takeover: false })).json(); location.hash = "#/run/" + r.id; return; } catch (err) { if (err instanceof Gone) throw err; } // done by hand, for example: the next page says so
      }
      const first = c.tickets.find((x) => ["ready", "approval"].includes(x.state));
      flash = t("It has started. Now it is up to {who}.", { who: !first ? "?" : first.state === "approval" ? reviewing(first.reviewer) : mine ? t("you") : whose(first) });
      location.hash = "#/cases/" + c.id;
    });
    go.disabled = false;
    go.textContent = label;
  } },
    !trial && h("h3", {}, t("Start it")), form.nodes,
    h("div", { class: "actions" }, go),
    h("details", {}, h("summary", { class: "small" }, t("More options")), h("div", { class: "fields" }, field(t("Title"), name), field(t("Project"), project)), !trial && [h("p", { class: "key or" }, t("Use my own agent instead")), say(t("Use Batonlane to start the workflow {name}", { name: w.name }))]));
}

/* --- skills --- */

skills.load = () => get("/skills");
function skills(c) {
  const list = h("div", {});
  const search = h("input", { id: "find", type: "search", "aria-label": t("Search"), placeholder: t("Search"), "data-keep": true, oninput: () => draw() });
  function draw() {
    const words = search.value.toLowerCase().split(/\s+/).filter(Boolean);
    const found = c.skills.filter((s) => words.every((w) => (s.name + " " + s.description + " " + s.owner).toLowerCase().includes(w)));
    const owners = [...new Set(found.map((s) => s.owner))].sort((a, b) => !a - !b || a.localeCompare(b));
    list.replaceChildren(...(found.length ? owners.flatMap((o) => [h("h2", {}, o || t("Others"), h("span", { class: "soft small" }, "  " + found.filter((s) => s.owner === o).length)), h("div", { class: "panel" }, found.filter((s) => s.owner === o).map(one))]) : [h("p", { class: "panel soft" }, t("No skill fits this search."))]));
  }
  const one = (s) => h("div", { class: "step", "data-skill": s.name },
    h("div", { class: "row" }, h("b", { class: "mono" }, s.name), s.source === "published" && h("span", { class: "small soft" }, t("published by {who}", { who: s.added_by })),
      s.source === "published" && (s.added_by === me.name || mayDecide()) && h("button", { class: "link quiet small push", "aria-label": t("Remove") + " " + s.name, onclick: () => confirm(t("Remove {id} from the catalog?", { id: s.name })) && guard(async () => { await api("DELETE", "/skills/" + encodeURIComponent(s.name)); flash = t("{id} is removed.", { id: s.name }); show(true); }) }, t("Remove"))),
    text(s.description), s.used_by.length > 0 && h("p", { class: "small soft" }, t("Used in {list}", { list: s.used_by.join(", ") })),
    h("details", { "data-k": "k" + s.name, ontoggle: (e) => {
      const d = e.currentTarget;
      if (d.open && !d.querySelector("pre")) guard(async () => { const x = await get("/skills/" + encodeURIComponent(s.name)); if (!d.querySelector("pre")) d.append(h("pre", {}, x.body.split("\n").map((l) => h("div", {}, l)))); });
    } }, h("summary", { class: "small" }, t("Show SKILL.md"))));
  const body = h("textarea", { id: "skill-body", rows: 8, placeholder: "---\nname: log-parser\ndescription: ...\n---" });
  draw();
  const thin = c.skills.filter((s) => s.description.replace(/[\u3400-\u9fff]/g, "xxx").length < 24); // a Chinese character says about as much as three letters
  return [
    title(t("Skills"), t("What the departments have shared. The builder picks from these.")),
    c.skills.length > 0 && figures([["All skills", c.skills.length], ["Departments", new Set(c.skills.map((s) => s.owner).filter(Boolean)).size], ["Used in workflows", c.skills.filter((s) => s.used_by.length).length], ["Missing", c.gaps.length]]),
    c.skills.length ? h("div", { class: "find" }, icon("find"), search, c.folder && c.synced_at && h("span", { class: "small soft" }, t("Last read {when}", { when: when(c.synced_at) }))) : empty("skills", t("The catalog is empty."), t("An administrator points Batonlane at the repository or folder with everyone's skills. People can also publish their own.")),
    c.missing.length > 0 && h("p", { class: "message plain" }, t("Used in a workflow, but not in the catalog: {list}", { list: c.missing.join(", ") })),
    thin.length > 0 && h("details", { class: "panel", "data-k": "thin" }, h("summary", {}, t("{n} skills hardly say what they do", { n: thin.length })), h("p", { class: "soft small" }, t("The interview chooses a skill by its description. One sentence about what goes in and what comes out makes these easier to find.")), h("ul", {}, thin.map((s) => h("li", { class: "text small" }, h("b", { class: "mono" }, s.name), " · " + s.owner + " · " + s.description)))),
    c.gaps.length > 0 && [h("h2", {}, t("Skills people are missing")), h("div", { class: "panel" }, h("p", { class: "soft small" }, t("Written down while building a workflow. Whoever can write one of these helps the most.")),
      h("ul", {}, c.gaps.map((g) => h("li", { class: "text" }, g.gap, h("span", { class: "small soft" }, " · " + g.workflow + ": " + g.step)))))],
    c.skills.length > 0 && list,
    c.problems.length > 0 && h("details", { class: "panel", "data-k": "problems" }, h("summary", {}, t("{n} folders could not be read", { n: c.problems.length })), h("ul", {}, c.problems.map((p) => h("li", { class: "text small" }, p)))),
    h("details", { class: "panel", "data-k": "publish" }, h("summary", {}, t("Publish a skill")), h("p", { class: "soft small" }, t("Paste the whole SKILL.md. Everyone can read it. Its other files stay with you, so a skill with scripts belongs in the shared repository.")),
      h("label", { for: "skill-body" }, "SKILL.md"), body, h("div", { class: "actions" }, h("button", { onclick: () => guard(async () => { const r = await (await api("POST", "/skills", { body: body.value })).json(); body.value = search.value = ""; flash = t("{id} is in the catalog.", { id: r.name }); await show(true); }) }, t("Publish")))),
  ];
}

/* --- connecting agents --- */

agents.load = async (code) => ({ code, list: await get("/agents"), ask: code && me.human ? await get("/device/" + encodeURIComponent(code)).catch((e) => { if (e instanceof Gone) throw e; return { problem: e.message }; }) : null });
function agents({ code, list, ask }) {
  const origin = location.origin;
  return [
    title(t("Connect your own agent"), t("The tools that may take and finish steps under your name.")),
    code && !me.human && h("p", { class: "message bad" }, t("Sign in with your company account to do this.")),
    ask && ask.problem && h("p", { class: "message bad", role: "alert" }, ask.problem),
    ask && ask.connected && h("p", { class: "message plain" }, t("This agent is already connected.")),
    ask && ask.code && !ask.connected && h("section", { class: "panel" }, h("h3", {}, t("Connect this agent?")), h("p", { class: "code" }, ask.code), h("p", {}, ask.label),
      h("p", {}, t("Only confirm if you just started this yourself, and the code is the same as on your screen.")), h("p", { class: "soft" }, t("It can take steps and finish them under your name. It cannot approve anything.")),
      h("div", { class: "actions" }, h("button", { class: "go", onclick: () => guard(async () => { await api("POST", "/device/" + encodeURIComponent(ask.code) + "/confirm"); flash = t("It is connected. Go back to your agent."); history.replaceState(null, "", "#/agents"); await show(true); }) }, t("Yes, connect it")))),
    h("h2", {}, t("Connected")),
    list.length ? h("ul", { class: "panel table plain list" }, list.map((a) => { const id = a.label || "#" + a.id; return h("li", { class: "row" }, icon("agent"), h("b", {}, id), h("span", { class: "small soft" }, t("until {when}", { when: when(a.expires_at) })),
      me.human && h("button", { class: "link quiet small push", "aria-label": t("Disconnect") + " " + id, onclick: () => confirm(t("Disconnect {id}? Agents there can no longer use Batonlane under your name.", { id })) && guard(async () => { await api("DELETE", "/agents/" + a.id); flash = t("{id} is disconnected.", { id }); await show(true); }) }, t("Disconnect"))); })) : h("p", { class: "panel soft" }, t("Nothing is connected yet.")),
    h("h2", {}, t("Connect an agent")),
    h("div", { class: "panel" }, h("p", {}, t("1. Install the skill. It works for Claude Code, Codex and OpenCode.")), say("curl -fsSL " + origin + "/install.py | python3 -", true),
      h("p", {}, t("2. Connect. The command shows a link and a code, and you confirm here.")), say("python3 ~/.agents/skills/batonlane-tickets/scripts/batonlane.py login --url " + origin, true)),
  ];
}
