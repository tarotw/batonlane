"use strict";
/* The first page, and everything about reviews: results of steps, and changes to workflows.
   Uses h, t, api, get, note, frame, act, decide and files from index.html. Like there: textContent only, never innerHTML. */

const REVIEW_ZH = {
  "Home": "首頁", "Runs": "執行", "Review": "審核", "More": "其他", "Connect your own agent": "連接自己的 agent",
  "Build your own workflow, run it here, and review each other's work": "建立自己的工作流，在這裡執行，互相審核",
  "Nothing to install. The agent works with you on this page.": "不用安裝任何東西，agent 就在這個網頁裡和你一起做。",
  "Write down the result": "填寫結果", "How did it turn out?": "結果是哪一種？", "Back to whom?": "退回到哪裡？", "{step}, done again by {who}": "「{step}」，由 {who} 重做", "the same step": "這一步", "{id} went back to an earlier step.": "已退回到「{id}」，會從那裡重做。",
  "It turned out: {result}": "結果：{result}", "not needed this time": "這次沒走到", "ticket.unused": "這次不用做", "{who} has decided before": "{who} 已同意", "One of {list} may take it": "{list} 其中一人可以接手",
  "Build": "建立", "Run": "執行", "{n} wait for you": "{n} 件等你",
  "Say how you usually work. Batonlane turns it into steps, each with the right skill.": "說說你平常怎麼做事，Batonlane 幫你整理成步驟，並配上合適的 skill。",
  "Pick a workflow and do it step by step with the agent. It asks before it changes anything in another system.": "選一條工作流，和 agent 一步一步做完。要更動其他系統之前，一定先問你。",
  "See what colleagues made, and how they want to change a workflow. Pass it, or send it back.": "看同事交出來的結果，以及他們想改的工作流，通過或退回。",
  "Build a workflow": "建立工作流", "Pick one to run": "選一條來執行", "Start reviewing": "開始審核", "Look at reviews": "看審核",
  "Go on": "接著做", "Nothing is half done.": "沒有進行到一半的工作。", "What you start, and what others hand to you, appears here.": "你開始的工作，以及別人交給你的步驟，都會出現在這裡。",
  "The agent waits for you to approve an action": "agent 等你核准一個動作", "Something went wrong. Please have a look": "出了問題，請看一下", "Check the handoff, then it can go on": "等你確認交接內容", "The agent waits for your answer": "agent 在等你回答", "The agent is working, you can wait": "agent 正在做，你可以先做別的",
  "It is your turn": "輪到你了", "Sent back: {text}": "被退回：{text}", "Waiting for {who} to review it. Nothing for you to do.": "正在等 {who} 審核，你不用做什麼。", "Waiting for {who} to approve it. Nothing for you to do.": "正在等 {who} 核准，你不用做什麼。",
  "It has a question": "有問題要回答", "It failed: {text}": "失敗了：{text}", "Your own agent works on it ({tool})": "你自己的 agent 正在做（{tool}）", "Continue": "繼續", "View": "查看", "Correct it": "去修改",
  "Your workflow was sent back by {who}: {text}": "{who} 退回了你的工作流：{text}", "Your workflow waits for {who}": "你的工作流正在等 {who} 審核", "This workflow is not finished": "這條工作流還沒建完",
  "Free for anyone": "誰都可以接的步驟", "someone else": "其他同事", "Use my own agent instead": "改用我自己的 agent",
  "What colleagues need your word on.": "同事需要你點頭的事。", "Steps and results": "步驟和結果", "Changes to workflows": "工作流的改動",
  "No step waits for you.": "沒有等你處理的步驟", "No workflow waits for you.": "沒有等你審核的工作流", "New ones appear here by themselves.": "有新的會自動出現在這裡。",
  "{who} finished “{title}”": "{who} 完成了「{title}」", "“{title}” is about to start": "「{title}」準備開始", "“{title}” has a question": "「{title}」有問題要問", "“{title}” failed": "「{title}」失敗了", "Someone": "有人",
  "Read it here": "直接看內容", "Loading…": "讀取中…", "Download": "下載",
  "{who} wants to open a new workflow to everyone: {title}": "{who} 想開放一條新的工作流給大家用：{title}", "{who} wants to change your workflow: {title}": "{who} 想修改你的工作流：{title}", "{who} wants to change the workflow: {title}": "{who} 想修改工作流：{title}",
  "If you pass it, everyone can run it.": "通過後，同事都能執行它。", "{n} changes. Until you pass it, everyone goes on with the version from before.": "改了 {n} 個地方。通過前，大家用的還是原本的版本。",
  "What {who} says about it": "{who} 的說明", "Pass and open it": "通過並開放", "Pass and use the new version": "通過並換成新版", "Send back to {who}": "退回給 {who}", "Comment (needed to send it back) ": "意見（退回時必填）",
  "Write what has to change.": "請先寫下意見，對方才知道要改什麼。", "{id} is open to everyone now.": "{id} 已開放給大家使用。", "{id} is sent back.": "{id} 已退回。", "Try it yourself first": "先自己試跑看看",
  "Every step in detail": "每一步的細節", "changed": "改動", "new": "新增", "Steps that are taken out": "拿掉的步驟", "Not said": "沒有說明", "nobody has to": "不用審核", "approves before it starts": "開始前核准", "reviews the result": "完成後審核", "nothing": "無", "Description": "用途", "Asked for at the start": "開始時要填",
  "What you asked for": "你送出的", "Open to everyone": "大家都能用", "Only you can see it": "只有你看得到", "Waiting for {who}": "等 {who} 審核", "Sent back": "被退回", "anyone who may review": "有核准權限的同事",
  "Your version {n} is not open yet": "你的第 {n} 版還沒開放", "Try it first. Only you see a trial, all steps are yours, and nobody has to review it. What you approve in other systems really happens.": "先試跑一次。試跑只有你看得到，每一步都由你做，不用別人審核。但你在其他系統核准的動作會真的執行。",
  "Start a trial": "開始試跑", "Trial": "試跑", "Trial, only you see it": "試跑，只有你看得到", "Ask someone to review it": "請人審核", "When it does what you want, someone else looks at it. Then everyone can run it.": "確定好用之後，請另一位同事看過，大家就能執行它。",
  "{who} owns this workflow and has to agree. Until then everyone goes on with the version from before.": "這條工作流是 {who} 的，需要對方同意。通過前大家用的還是原本的版本。",
  "Who should review it?": "請誰審核？", "What is it, or what did you change?": "說明一下用途或改了什麼", "Ask for the review": "送出審核", "The review was asked for.": "已送出審核。", "Take it back": "收回", "Go on changing it": "繼續修改",
  "The trial is finished. Should everyone be able to use this workflow?": "試跑完成了。要把這條工作流開放給大家用嗎？", "Open it to everyone": "開放給大家", "Suggest a change": "提議修改",
  "Your turn: {step}": "輪到你：{step}", "{who}: {step}": "現在輪到 {who}：{step}", "{who} works on: {step}": "{who} 正在做：{step}", "{who} has to review: {step}": "等 {who} 審核：{step}", "{who} has to approve: {step}": "等 {who} 核准：{step}", "Waiting for an answer: {step}": "等人回答：{step}", "Failed: {step}": "失敗：{step}", "All steps are finished.": "全部完成。", "Whoever is free": "有空的人",
  "started by {who}": "由 {who} 開始", "Run a workflow": "執行一條工作流", "More options": "更多設定", "Technical details": "技術細節", "Number": "編號",
  "Step {i} of {n}": "第 {i} 步，共 {n} 步", "then {who} reviews it": "之後由 {who} 審核", "then {who} goes on": "之後交給 {who}", "then you go on": "之後還是由你繼續", "It has started. Now it is up to {who}.": "已經開始，現在輪到 {who}。", "you": "你",
};
const reviewing = (x) => (!x || x === OTHER ? t(x ? "someone else" : "anyone who may review") : people(x).join(t(" or ")));
const called = (w) => (w.about && w.about.title) || w.name;

/* What waits for this person. `todo` is for the review page, `turns` for the first page. */
async function waits_() {
  const [steps, changes, going] = await Promise.all([get("/tickets?" + PENDING.map((s) => "state=" + s).join("&")), get("/reviews"), me.human ? get("/runs") : []]);
  return { steps, changes, going };
}
const forReview = (d) => ({ steps: d.steps.filter((x) => !forOthers(x)), changes: d.changes.filter((x) => x.may) });
function counted(d) {
  const r = forReview(d);
  todo = r.steps.length + r.changes.length;
  turns = d.going.filter((x) => x.state !== "thinking").length;
}

/* --- the first page --- */

home.load = async () => {
  const [d, mine, free, drafts, flows] = await Promise.all([waits_(), get("/tickets?mine=true&state=ready&state=running"), get("/tickets?state=ready"), get("/designs"), get("/workflows")]);
  counted(d);
  return { ...d, mine, drafts, free: free.filter((x) => !x.assignee && !x.candidates.length), any: flows.some((w) => w.state === "active") };
};
function home(d) {
  const n = todo, now = [];
  const item = (title, line, action, more) => now.push(h("div", { class: "step" }, h("div", { class: "row" }, h("div", {}, h("b", {}, title), h("p", { class: "soft text" }, line)), h("span", { class: "push" }, action)), more));
  const link = (href, label, go) => h("a", { class: "button small-button" + (go ? " go" : ""), href }, t(label));
  const DOING = { confirming: "The agent waits for you to approve an action", problem: "Something went wrong. Please have a look", review: "Check the handoff, then it can go on", asking: "The agent waits for your answer", thinking: "The agent is working, you can wait" };
  const order = ["confirming", "problem", "review", "asking", "thinking"], name = (x) => x.case_title + "：" + x.title;
  for (const r of [...d.going].sort((a, b) => order.indexOf(a.state) - order.indexOf(b.state))) {
    const x = d.mine.find((m) => m.id === r.ticket_id);
    item(x ? name(x) : r.title, t(DOING[r.state] || "It is your turn"), link("#/run/" + r.id, r.state === "thinking" ? "View" : "Continue", r.state !== "thinking"));
  }
  const open = new Set(d.going.map((r) => r.ticket_id));
  for (const x of d.mine.filter((x) => !open.has(x.id)))
    now.push(h("div", { class: "step", "data-mine": x.id }, h("div", { class: "row" }, h("div", {}, h("a", { href: "#/cases/" + x.case_id }, h("b", {}, name(x))),
      h("p", { class: "soft text" }, x.state === "running" ? t("Your own agent works on it ({tool})", { tool: x.lease_platform || "?" }) : x.feedback ? t("Sent back: {text}", { text: x.feedback }) : t("It is your turn"), " ", x.state === "ready" && waited(x))),
      x.by === "person" ? link("#/cases/" + x.case_id, "Write down the result", true) : runButton(x)), x.state === "ready" && x.by !== "person" && ownAgent(x)));
  for (const x of d.steps.filter((x) => [x.worked_by, x.assignee, x.started_by].includes(me.name))) {
    if (["approval", "review"].includes(x.state)) { if (forOthers(x)) item(name(x), t(x.state === "review" ? "Waiting for {who} to review it. Nothing for you to do." : "Waiting for {who} to approve it. Nothing for you to do.", { who: reviewing(x.reviewer) }), link("#/cases/" + x.case_id, "View")); }
    else item(name(x), x.state === "failed" ? t("It failed: {text}", { text: x.failure || t("Nothing was written down.") }) : t("It has a question"), link("#/cases/" + x.case_id, "Continue", true));
  }
  for (const r of d.changes.filter((r) => r.asked_by === me.name && r.version === r.newest && r.state === "draft"))
    item(called(r), r.approved === false ? t("Your workflow was sent back by {who}: {text}", { who: r.decided_by, text: r.comment }) : t("Your workflow waits for {who}", { who: reviewing(r.reviewer) }), link("#/workflows/" + encodeURIComponent(r.name), r.approved === false ? "Correct it" : "View", r.approved === false));
  for (const x of d.drafts.slice(0, 3)) item(x.title || x.name || (x.description || "").slice(0, 60) || t("Untitled"), t("This workflow is not finished"), link("#/build/" + x.id, "Continue"));
  const card = (pic, head, lead, button, badge) => h("section", { class: "panel" }, icon(pic), h("h2", {}, t(head), badge), h("p", { class: "soft" }, t(lead)), h("div", { class: "actions" }, button));
  return [title(t("Build your own workflow, run it here, and review each other's work"), t("Nothing to install. The agent works with you on this page.")),
    h("div", { class: "three" },
      card("flow", "Build", "Say how you usually work. Batonlane turns it into steps, each with the right skill.", h("button", { type: "button", class: !d.any && !n && !now.length && "go", onclick: () => design(null) }, t("Build a workflow"))),
      card("run", "Run", "Pick a workflow and do it step by step with the agent. It asks before it changes anything in another system.", h("a", { class: "button" + (d.any && !n && !now.length ? " go" : ""), href: "#/workflows" }, t("Pick one to run"))),
      card("check", "Review", "See what colleagues made, and how they want to change a workflow. Pass it, or send it back.", h("a", { class: "button" + (n ? " go" : ""), href: "#/review" }, t(n ? "Start reviewing" : "Look at reviews")), n > 0 && [" ", h("span", { class: "state review" }, t("{n} wait for you", { n }))])),
    h("h2", {}, t("Go on")), now.length ? h("div", { class: "panel" }, now) : h("p", { class: "panel soft" }, t("Nothing is half done."), " ", t("What you start, and what others hand to you, appears here.")),
    d.free.length > 0 && [h("h2", {}, t("Free for anyone")), h("div", { class: "panel" }, d.free.slice(0, 10).map((x) => h("div", { class: "step row" }, h("b", {}, name(x)), waited(x), h("span", { class: "push" }, link("#/cases/" + x.case_id, "View")))))]];
}
/* For people who have an agent of their own. Everyone else never has to know the sentence. */
const ownAgent = (x) => h("details", { "data-k": "own" + x.id }, h("summary", { class: "small" }, t("Use my own agent instead")), say(t("Use Batonlane to take {id}", { id: x.id })));

/* --- the review page --- */

const SHOW = 40;
review.load = async (id) => {
  const d = await waits_(), r = forReview(d), list = r.steps.slice(0, SHOW);
  counted(d);
  const [tickets, found] = await Promise.all([
    Promise.all(list.map((x) => get("/tickets/" + x.id))),
    Promise.all([...new Set(list.map((x) => x.case_id))].map((c) => get("/cases/" + c))),
  ]);
  return { tab: id === "steps" || id === "changes" ? id : id ? "changes" : r.steps.length || !r.changes.length ? "steps" : "changes", counts: [r.steps.length, r.changes.length], changes: r.changes,
    asked: d.changes.filter((x) => x.asked_by === me.name && !x.closed_at),
    items: list.map((x, i) => ({ ...x, ...tickets[i], failure: x.failure, question: x.question, options: x.options, since: x.since, case: found.find((c) => c.id === x.case_id) })) };
};
function review(d) {
  const tab = (id, label, n) => h("a", { href: "#/review/" + id, "aria-current": d.tab === id ? "page" : null }, t(label), n > 0 && h("span", { class: "count" }, String(n)));
  const none = (text) => empty("check", t(text), t("New ones appear here by themselves."));
  return [title(t("Review"), t("What colleagues need your word on.")),
    h("nav", { class: "tabs", "aria-label": t("Review") }, tab("steps", "Steps and results", d.counts[0]), tab("changes", "Changes to workflows", d.counts[1])),
    d.tab === "steps" ? [d.counts[0] > SHOW && h("p", { class: "soft" }, t("Showing the first {n}. The rest appear as you clear these.", { n: SHOW })), d.items.length ? d.items.map(stepReview) : none("No step waits for you.")]
      : [d.changes.length ? d.changes.map(changeReview) : none("No workflow waits for you."),
        d.asked.length > 0 && [h("h2", {}, t("What you asked for")), h("div", { class: "panel" }, d.asked.map((x) => h("div", { class: "step row" }, h("a", { href: "#/workflows/" + encodeURIComponent(x.name) }, called(x)), h("span", { class: "state review" }, t("Waiting for {who}", { who: reviewing(x.reviewer) })))))]]];
}
function stepReview(x) {
  const before = x.case.tickets.filter((s) => x.needs.includes(s.id) && s.handoff), made = filesOf(x.case, x.id);
  const head = { approval: "“{title}” is about to start", review: "{who} finished “{title}”", waiting: "“{title}” has a question", failed: "“{title}” failed" }[x.state];
  return h("article", { class: "panel", "data-ticket": x.id },
    h("div", { class: "row" }, h("h3", {}, t(head, { title: x.title, who: x.worked_by || t("Someone") })), waited(x), h("a", { class: "small push", href: "#/cases/" + x.case_id }, x.case.title)),
    x.state === "review" && [h("div", { class: "quote" }, h("p", { class: "key" }, t("Result")), x.result && turnedOut(x), handoff(x.handoff)), given(x), x.deliver && h("p", { class: "small text soft" }, t("Left for the next step") + ": " + x.deliver)],
    x.state === "waiting" && h("div", { class: "quote" }, h("p", { class: "key" }, t("Question")), text(x.question)),
    x.state === "failed" && h("div", { class: "quote" }, h("p", { class: "key" }, t("Why it failed")), text(x.failure || t("Nothing was written down."))),
    files(made, x.state === "review"),
    x.state === "approval"
      ? h("div", { class: "quote" }, h("p", { class: "key" }, t("What will be done")), text(x.instructions || t("No further instructions.")))
      : x.instructions && h("details", { "data-k": "i" + x.id }, h("summary", { class: "small" }, t("What was asked for")), text(x.instructions)),
    before.length > 0 && h("details", { "data-k": "b" + x.id, open: x.state === "approval" }, h("summary", { class: "small" }, t("Finished before this")),
      before.map((b) => h("div", { class: "quote" }, h("p", { class: "key" }, b.title + (b.worked_by ? " · " + b.worked_by : "")), handoff(b.handoff), given(b), files(filesOf(x.case, b.id))))),
    decide({ ...x, back: waysBack(x.case, x) }));
}

/* --- what is different about a workflow --- */

const gates = (s) => [s.gate.before && judges(s.approvers) + "：" + t("approves before it starts"), s.gate.after && judges(s.reviewers) + "：" + t("reviews the result")].filter(Boolean).join("\n") || t("nobody has to");
const howDone = (s) => s.skill || t(s.gap ? "By hand, a skill is missing" : s.by === "person" ? "By hand" : s.by === "agent" ? "The agent itself" : "Not decided");
const FACETS = [["Title", (s) => s.title], ["How it is done", howDone], ["Who does it", (s) => who(s.assignee)], ["Who decides", gates], ["Handed on", (s) => s.deliver], ["Asked for", (s) => fieldsOf(s.asks)], ["Must be attached", (s) => s.outputs.join(", ")], ["Instructions", (s) => s.instructions],
  ["Comes after", (s, all) => s.needs.map((n) => (all.find((x) => x.key === n) || { title: n }).title).join(", ")], ["Ways this can turn out", (s) => (s.results || []).join(" / ")], ["Only done when", (s, all) => (s.only_if ? t("“{step}” ended with: {results}", { step: (all.find((x) => x.key === s.only_if.step) || { title: s.only_if.step }).title, results: s.only_if.results.join(" / ") }) : "")],
  ["Goes back to an earlier step", (s, all) => (s.rework || []).map((r) => (all.find((x) => x.key === r.to) || { title: r.to }).title + "：" + r.when).join("\n")], ["Equipment", (s) => s.resources.join(", ")]];
function changesOf(before, after) {
  const old = Object.fromEntries(before.steps.map((s) => [s.key, s]));
  const steps = Object.fromEntries(after.steps.map((s) => [s.key, old[s.key] ? FACETS.map(([label, f]) => [label, f(old[s.key], before.steps), f(s, after.steps)]).filter(([, a, b]) => a !== b) : "new"]));
  const gone = before.steps.filter((s) => !(s.key in steps));
  const whole = [["Name", (w) => w.title], ["Description", (w) => w.description], ["Asked for at the start", (w) => fieldsOf(w.fields)]].map(([label, f]) => [label, f(before), f(after)]).filter(([, a, b]) => a !== b);
  return { steps, gone, whole, n: gone.length + whole.length + Object.values(steps).reduce((n, x) => n + (x === "new" ? 1 : x.length), 0) };
}
const wasNow = (list) => h("dl", { class: "changes" }, list.map(([label, a, b]) => h("div", {}, h("dt", {}, t(label)), h("dd", { class: "text" }, h("del", {}, a || t("nothing")), " → ", h("ins", {}, b || t("nothing"))))));
function changeReview(r) {
  const c = r.before && changesOf(r.before, r.about), vars = { who: r.asked_by, title: called(r) }, path = "/workflows/" + encodeURIComponent(r.name) + "/" + r.version + "/decision";
  const box = h("textarea", { id: "say-" + r.name + "-" + r.version, maxlength: 4000 }), problem = h("div", { class: "problem", role: "alert" }), area = h("div", {});
  const send = (approve) => () => {
    if (!approve && !box.value.trim()) { problem.replaceChildren(h("p", { class: "message bad" }, t("Write what has to change."))); return box.focus(); }
    act(area, path, { approve, comment: box.value.trim() }, t(approve ? "{id} is open to everyone now." : "{id} is sent back.", { id: called(r) }));
  };
  area.append(h("label", { for: box.id }, t("Comment (needed to send it back)")), box, problem,
    h("div", { class: "actions" }, h("button", { class: "go", onclick: send(true) }, t(c ? "Pass and use the new version" : "Pass and open it")), h("button", { class: "stop", onclick: send(false) }, t("Send back to {who}", vars))));
  return h("article", { class: "panel", "data-change": r.name },
    h("div", { class: "row" }, h("h3", {}, t(!c ? "{who} wants to open a new workflow to everyone: {title}" : r.owner === me.name ? "{who} wants to change your workflow: {title}" : "{who} wants to change the workflow: {title}", vars)), waited({ since: r.asked_at })),
    h("p", { class: "soft" }, c ? t("{n} changes. Until you pass it, everyone goes on with the version from before.", { n: c.n }) : t("If you pass it, everyone can run it.")),
    r.note && h("div", { class: "quote" }, h("p", { class: "key" }, t("What {who} says about it", vars)), text(r.note)),
    c ? c.whole.length > 0 && h("div", { class: "quote" }, wasNow(c.whole)) : r.about.description && text(r.about.description),
    h("div", { class: "stage alone" }, graph("change-" + r.name + r.version, r.about.steps, { inputs: r.about.fields, diffs: c && c.steps, routes: routesOf(r.about.steps), film: () => preview(r.about.steps, r.about.fields) })),
    h("details", { open: true, "data-k": "steps" + r.name + r.version }, h("summary", {}, t("Every step in detail")), flow(r.about.steps, null, c && c.steps)),
    c && c.gone.length > 0 && h("div", { class: "quote" }, h("p", { class: "key" }, t("Steps that are taken out")), h("ul", {}, c.gone.map((s) => h("li", {}, h("del", {}, s.title))))),
    me.human && h("details", { "data-k": "try" + r.name + r.version }, h("summary", {}, t("Try it yourself first")), starter(r, true)),
    area);
}

/* --- on the page of a workflow: a version of one's own that others cannot use yet --- */

function ownVersion(w, asked, owner, discard) {
  const id = "/workflows/" + encodeURIComponent(w.name) + "/" + w.version + "/review", foreign = owner !== me.name;
  const area = h("div", {}), problem = h("div", { class: "problem", role: "alert" });
  const waiting = asked && !asked.closed_at, back = asked && asked.approved === false;
  const people = h("datalist", { id: "judge-people" });
  const who = h("input", { id: "ask-who", list: people.id, "data-keep": true, autocomplete: "off", spellcheck: "false", placeholder: t("anyone who may review"), oninput: (e) => findPeople(e.target.value, people) });
  const why = h("textarea", { id: "ask-note", rows: 2, maxlength: 4000 });
  area.append(problem, ...(waiting
    ? [h("p", {}, h("span", { class: "state review" }, t("Waiting for {who}", { who: reviewing(asked.reviewer) }))), h("div", { class: "actions" }, h("button", { type: "button", onclick: () => guard(async () => { await api("DELETE", id); await show(true); }) }, t("Take it back")))]
    : [h("p", { class: "soft" }, foreign ? t("{who} owns this workflow and has to agree. Until then everyone goes on with the version from before.", { who: owner }) : t("When it does what you want, someone else looks at it. Then everyone can run it.")),
      foreign ? "" : field(t("Who should review it?"), who), people, field(t("What is it, or what did you change?"), why),
      h("div", { class: "actions" }, h("button", { type: "button", id: "ask-review", onclick: () => act(area, id, { reviewer: who.value.trim().toLowerCase() || null, note: why.value.trim() }, t("The review was asked for.")).then(() => { who.value = ""; }) }, t("Ask for the review")))]));
  return h("section", { class: "panel own", id: "own" }, h("div", { class: "row" }, h("h2", {}, t("Your version {n} is not open yet", { n: w.version })), h("span", { class: "state" }, t("Only you can see it")),
    h("span", { class: "push row" }, h("button", { type: "button", class: "small-button", onclick: () => design(w.name, w.version) }, t("Go on changing it")), discard)),
    back && h("p", { class: "message bad" }, icon("alert"), h("span", { class: "text" }, t("Your workflow was sent back by {who}: {text}", { who: asked.decided_by, text: asked.comment }))),
    h("p", {}, t("Try it first. Only you see a trial, all steps are yours, and nobody has to review it. What you approve in other systems really happens.")),
    starter(w, true), h("h3", {}, t("Ask someone to review it")), area);
}

/* What the server says, for people who read Chinese. What is not here is shown as it came. */
const SERVER_ZH = [
  [/^the workflow '(.+)' is archived\. Restore it first$/, "工作流「$1」已封存，要先還原才能執行或修改。"], [/^the workflow '(.+)' is not archived$/, "工作流「$1」沒有封存，可能剛剛已經還原了。"], [/^archive the workflow '(.+)' before you delete it$/, "請先封存工作流「$1」，再刪除。"], [/^'(.+)' was never open to others\. Delete it instead$/, "「$1」還沒開放過，可以直接刪除。"],
  [/^a person has to decide this, on the web page$/, "這要由本人在網頁上決定。"], [/^the workflow '(.+)' was deleted$/, "工作流「$1」已刪除。"],
  [/^you wrote this version, so someone else has to review it$/, "這一版是你寫的，要由別人審核。"], [/^this workflow belongs to (.+), who has to agree to changes$/, "這條工作流是 $1 的，要改需要對方同意。"], [/^(.+) was asked to review this$/, "已經指定由 $1 審核。"],
  [/^name someone else as the reviewer$/, "請指定別人審核，不能是自己。"], [/^nobody is waiting for a review of .+$/, "這個審核已經結束了，請重新整理。"], [/^the workflow was changed since this was asked.*$/, "送審之後，工作流已經換了新版。請退回，讓對方從新版改起。"], [/^.+ was open already$/, "這一版已經開放過了。"],
  [/^this token does not have the '(.+)' scope$/, "你沒有「$1」權限。"], [/^there is already a workflow '(.+)', by (.+)\. Choose another name$/, "已經有同名的工作流「$1」，作者是 $2。請換一個名稱。"], [/^the draft changed in the meantime$/, "草稿剛剛被改過了，請再試一次。"], [/^Batonlane is still working on your last answer$/, "Batonlane 還在處理你的上一個回答。"],
  [/^You already have (\d+) steps open here.*$/, "你已經同時打開 $1 個步驟。請先完成或交還其中一個。"], [/^the agent is still working, or waits for your decision$/, "agent 還在做，或正在等你決定。"], [/^the agent is not working$/, "agent 現在沒有在執行。"], [/^these are not the actions that wait for you.*$/, "等你決定的動作已經不同了，請再看一次。"], [/^A change in another system is on its way.*$/, "正在更動其他系統，請等它完成。"], [/^there is nothing to repeat$/, "沒有可以重試的動作。"],
  [/^(\S+) is '(.+)' and has nothing to approve$/, "這一步已經有人處理了，現在不需要核准。"], [/^(\S+) is '(.+)' and has no open question$/, "這個問題已經有人回答了。"], [/^\S+ is your own work, so someone else has to decide$/, "這是你自己做的，要由別人決定。"], [/^\S+ is for (.+) to decide$/, "這要由 $1 決定。"], [/^\S+ is already held by ([^ ]+).*$/, "這一步已經由 $1 接手。"], [/^\S+ is assigned to (.+)$/, "這一步是指派給 $1 的。"], [/^cannot \S+ \S+ while it is '.+'$/, "這一步的狀態已經改變，不能這樣做。"], [/^you no longer hold .+$/, "這一步已經不在你手上了。"], [/^\S+ is '.+', not ready$/, "這一步現在還不能開始。"], [/^\S+ is not open$/, "這次執行已經結束了。"],
  [/^\S+ is not finished: nothing is attached as (.+?)\. Attach.*$/, "還不能完成：缺少檔案 $1。請先附上。"], [/^missing workflow input\(s\): (.+)$/, "請填寫：$1。"],
  [/^(?:T-\d+: )?'(.+)' has to be a number.*$/, "「$1」要填數字。"], [/^(?:T-\d+: )?'(.+)' has to be a date.*$/, "「$1」要填日期，例如 2026-12-30。"], [/^(?:T-\d+: )?'(.+)' has to be (?:some|one) of: (.+)$/, "「$1」要從這些選項裡選：$2。"], [/^(?:T-\d+: )?'(.+)' is a file: upload it.*$/, "「$1」要上傳檔案，或貼上檔案的連結。"],
  [/^'(.+)' takes files that end with (.+), not (.+)$/, "「$1」只收 $2 的檔案，$3 不符。"], [/^'(.+)': there is no uploaded file.*$/, "「$1」的檔案已經失效，請重新上傳。"], [/^\S+ is not finished: a person still has to give (.+?)\. Ask.*$/, "還不能完成：請先提供 $1。"], [/^files over (\d+) MiB must be.*$/, "檔案超過 $1 MB，請放到共用空間，再貼連結。"], [/^file is too large.*$/, "檔案太大，請放到共用空間，再貼連結。"],
  [/^.*'(.+)' is a choice, so it needs at least two options$/, "「$1」是選項，至少要有兩個選項。"], [/^.*'(.+)': accept lists endings of files.*$/, "「$1」的檔案格式要寫副檔名，例如 .pdf。"], [/^.*there are two inputs called '(.+)'$/, "有兩個欄位都叫「$1」，請改掉其中一個。"], [/^.*'(.+)' is asked for at the start and again at a step.*$/, "「$1」在開始時和步驟裡都要求了，請把其中一個改名。"],
  [/^a workflow needs a name and at least one step$/, "工作流需要名稱和至少一個步驟。"], [/^this conversation is too long.*$/, "對話太長了。請先完成，或直接在頁面上修改。"], [/^this token cannot use project '(.+)'$/, "你不能使用專案「$1」。"],
  [/^The account or the password is wrong\.$/, "帳號或密碼不正確。"], [/^Your account is fine, but you are not in a group.*$/, "帳號沒問題，但你不在可以使用 Batonlane 的群組裡。"], [/^this code does not exist.*$/, "這個代碼不存在、用過了，或已經過期。"],
  [/^\S+ is not finished: say how it turned out.*One of: (.+)$/, "還不能完成：請先選結果是哪一種（$1）。"], [/^\S+ is for one of: (.+)$/, "這一步是給 $1 其中一人做的。"], [/^you already decided about \S+\. A second.*$/, "你已經同意過了，要由第二個人決定。"], [/^\S+ cannot be skipped, because.*$/, "這一步不能跳過，因為後面要做什麼會看它的結果。"], [/^\S+ is not an earlier step of \S+$/, "不能退回到那一步。"],
  [/^there is no account called: (.+)\. A step for them.*$/, "公司裡沒有這個帳號：$1。指派給它的步驟會永遠等不到人，請先改成正確的帳號。"], [/^this step has several possible results.*$/, "請先選結果是哪一種。"], [/^only a result can be sent back.*$/, "只有做完的結果才能退回較早的步驟。"],
  [/^The model did not answer within (\S+) seconds\.$/, "語言模型在 $1 秒內沒有回答。你的流程都還在，可以再試一次。"], [/^The model server cannot be reached.*$/s, "現在連不上語言模型。你的流程都還在，請稍後再試。"],
  [/^Something went wrong inside Batonlane.*$/, "Batonlane 內部出錯了，細節在伺服器的紀錄裡。"], [/^The answer was interrupted several times.*$/, "回答中斷了好幾次，Batonlane 已停止重試。原因可能在伺服器的紀錄裡。"], [/^Your own edits and my changes do not fit together.*$/, "你剛剛的修改和我的建議互相衝突，請再說一次。"],
];
