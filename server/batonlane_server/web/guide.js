"use strict";
/* How to run workflows from OpenCode, Claude Code or Codex: the page about it, and the sentence to say on other pages.
   Uses h, t, api, get, say, guard and icon from the other files. Like there: textContent only, never innerHTML. */

Object.assign(BUILDER_ZH, {
  "Use your own agent": "從自己的 agent 執行", "Which tool do you use?": "你用哪個工具？",
  "Run workflows in the coding agent on your computer, with the files and tools you have there. You need this if a skill runs scripts, and it is a matter of taste otherwise: everything can change hands between the web page and your agent.": "在你電腦上的 coding agent 裡執行工作流，直接使用電腦裡的檔案和工具。skill 需要執行 script 時一定要這樣做，其他時候看你習慣：同一件工作可以在網頁和你的 agent 之間換手。",
  "You do not want to install anything?": "不想安裝任何東西？", "Run a workflow on the web page": "直接在網頁執行工作流",
  "Set it up once, about two minutes": "只需設定一次，大約兩分鐘", "This computer is set up already? Go on with step 3.": "這台電腦設定過了？直接看第 3 步。",
  "Install the skill": "安裝 skill", "Paste this into a terminal on your computer. It needs Python 3.9 or newer. After an update of Batonlane, run it again.": "在你電腦的終端機貼上這一行，需要 Python 3.9 以上。Batonlane 更新後請再執行一次。",
  "On Windows, in PowerShell": "Windows，請用 PowerShell", "On macOS or Linux": "macOS 或 Linux",
  "Connect it to your account": "連接你的帳號", "The command shows a link and a code. Open the link, compare the code, and confirm.": "指令會顯示一個連結和一組代碼。打開連結，核對代碼後確認。",
  "Connected: {list}": "已連接：{list}", "Not connected yet. This changes by itself when it has worked.": "還沒有連接。成功後這裡會自動更新。",
  "Start a new session and try it": "開一個新的對話試試看", "Open {tool} in the folder with the files for your work, and say:": "在放工作檔案的資料夾裡打開 {tool}，跟它說：",
  "Or type /batonlane. It shows what waits for you, which workflows you can start, and what you can say.": "也可以輸入 /batonlane，它會列出輪到你的事、可以開始的工作流，以及你可以怎麼說。",
  "What should I work on next?": "接下來做什麼？", "It has to be a new session: skills are read when it starts.": "一定要開新的對話，因為 skill 是啟動時讀取的。",
  "Every day": "平常怎麼用", "Start a workflow": "開始一條工作流", "Choose one, and say this to your agent. It asks for what is missing.": "選一條，把這句話貼給你的 agent。缺少的資料它會問你。", "No workflow is open to everyone yet.": "目前還沒有開放的工作流。",
  "Take over a step that waits for you": "接手輪到你的步驟", "Nothing waits for you right now. Such steps appear here and on the first page.": "目前沒有輪到你的步驟。有的話會出現在這裡和首頁。",
  "While you work": "執行的過程中", "What you want": "你想做的事", "What you say": "跟 agent 說",
  "Give it a file": "給它一個檔案", "The log is in ./logs/run1.txt": "log 在 ./logs/run1.txt", "Keep a result": "留下成果", "Attach report.xlsx to this step": "把 report.xlsx 附到這一步",
  "You are stuck": "卡住了", "Ask Batonlane what to do about this error": "問問 Batonlane 這個錯誤怎麼處理", "Someone else has to decide": "要別人決定", "Ask my manager which version to test": "問主管要測哪一個版本",
  "Finish the step": "完成這一步", "This step is done. Show me the handoff first": "這一步做完了，先給我看交接內容", "Hand it to a colleague": "交給同事", "Hand this step to bob": "把這一步交給 bob",
  "It takes hours": "要等好幾個小時", "Look at the result again in two hours": "兩小時後再來看結果", "An earlier step was wrong": "前面的步驟有錯", "The plan misses a case. Send it back": "計畫漏了一項，退回去重做", "You closed the session": "對話關掉了", "Go on with T-12": "繼續 T-12",
  "What happens then": "接下來會怎樣", "The agent takes the step, reads what earlier steps left, and uses the skill that belongs to it.": "agent 領走這一步，讀前面留下的交接，並使用這一步指定的 skill。", "It attaches the results and writes a handoff. You can read both on the web page, under Runs.": "它附上成果並寫好交接。兩者都可以在網頁的「執行」看到。", "It says who goes on. If it is you, just go on in the same session.": "它會告訴你接下來輪到誰。如果是你，在同一個對話繼續就好。",
  "Approving and reviewing is only possible here on the web page. No agent can do it for you.": "核准和審核只能在網頁上做，agent 不能代替你。", "To the reviews": "前往審核",
  "To take a step from your agent to the web page, press “Bring it here” on the step. The other way round, tell your agent to take it over.": "要把 agent 手上的步驟移到網頁，在那一步按「移到這裡執行」。反過來，跟你的 agent 說要接手即可。",
  "If something does not work": "遇到問題", "“not logged in”": "出現「not logged in」", "Do step 2 again.": "重做第 2 步。", "The agent does not use Batonlane": "agent 沒有用 Batonlane", "Start a new session, and say “Use the batonlane-tickets skill”.": "開新的對話，並說「用 batonlane-tickets skill」。",
  "“you no longer hold T-12”": "出現「you no longer hold T-12」", "Someone else has the step, or you took it over elsewhere. Look at it under Runs.": "這一步已經在別人手上，或你在別處接手了。請到「執行」查看。", "“Nothing to do right now”": "出現「Nothing to do right now」", "An earlier step is not finished, or waits for a person. Under Runs you see which one.": "前面的步驟還沒完成，或正在等人處理。到「執行」可以看到是哪一步。",
  "A certificate error": "憑證錯誤", "Set SSL_CERT_FILE to the file with your company's CA. Your administrator knows it. Do not turn the check off.": "把 SSL_CERT_FILE 設成公司 CA 憑證檔的路徑，可以問管理員。不要關掉檢查。",
  "{tool} asks about every command": "{tool} 每個指令都要你確認", "Allow this one script in opencode.json. The last rule that fits counts:": "在 opencode.json 放行這一支程式。以最後一條符合的規則為準：", "The installer prints two rules. Add them to permissions.allow in ~/.claude/settings.json.": "安裝程式會印出兩條規則，把它們加進 ~/.claude/settings.json 的 permissions.allow。",
  "Allow the connection first": "先放行網路", "Codex blocks the network. Add this to ~/.codex/config.toml, and take out sandbox_mode if it is there:": "Codex 預設擋網路。把這段加進 ~/.codex/config.toml，如果裡面有 sandbox_mode 要刪掉：", "Codex cannot reach localhost or a bare IP address. It needs a server with a name.": "Codex 連不到 localhost 和 IP 位址，server 要有網域名稱。",
  "Run it from OpenCode or another agent of your own": "從 OpenCode 或其他自己的 agent 執行", "Paste this into a new session in your agent. It fills in what you enter above; a file is given as its path on your computer.": "把這句話貼到 agent 的新對話。你在上面填的內容會一起帶入，檔案請給它在你電腦上的路徑。",
  "Use Batonlane to start the workflow {name}": "用 Batonlane 開始工作流 {name}", "{label}: {value}": "{label}：{value}", ", ": "，", "(path of the file)": "（檔案路徑）",
  "Your agent is not connected yet.": "你的 agent 還沒有連接。", "Set it up first, about two minutes": "先設定，大約兩分鐘", "How this works": "怎麼使用", "Go on in your own agent": "在自己的 agent 裡繼續", "Use Batonlane to go on with {id}": "用 Batonlane 繼續 {id}",
  "Do you work in OpenCode, Claude Code or Codex? You can run the same workflows from there.": "平常用 OpenCode、Claude Code 或 Codex？同樣的工作流也可以從那裡執行。", "See how": "看怎麼做",
  "It is connected. Go back to your agent, and then to step 3 below.": "已連接。先回到剛才的終端機看到登入成功，再做下面的第 3 步。",
});

const TOOLS = { opencode: "OpenCode", claude: "Claude Code", codex: "Codex" };
let tool = localStorage.getItem("batonlane.tool") in TOOLS ? localStorage.getItem("batonlane.tool") : "opencode";
const SCRIPT = "skills/batonlane-tickets/scripts/batonlane.py";
const windows = /Windows/.test(navigator.userAgent);

/* The sentence that starts a workflow. `told` has what the person entered already, by the name of the field. */
function startSentence(w, told = {}) {
  const parts = w.about.fields.map(asked).filter((a) => a.required || told[a.name]).map((a) => t("{label}: {value}", { label: a.name, value: told[a.name] || (a.type === "file" ? t("(path of the file)") : "…") }));
  return [t("Use Batonlane to start the workflow {name}", { name: w.name }), ...parts].join(t(", "));
}
const setUpFirst = (connected) => h("p", { class: "small" }, connected ? "" : t("Your agent is not connected yet.") + " ", h("a", { href: "#/agents" }, t(connected ? "How this works" : "Set it up first, about two minutes")));

/* On the page of a workflow, next to the button that starts it here. */
function startElsewhere(w, form, connected) {
  const box = h("div", {}), draw = () => box.replaceChildren(say(startSentence(w, form.told())));
  draw();
  return { node: h("details", { class: "elsewhere", "data-k": "own-" + w.name }, h("summary", {}, t("Run it from OpenCode or another agent of your own")),
    h("p", { class: "soft small" }, t("Paste this into a new session in your agent. It fills in what you enter above; a file is given as its path on your computer.")), box, setUpFirst(connected)), draw };
}
/* On a step. It is open where the step cannot be done on the page, because then it is the only way. */
function ownAgent(x) {
  const running = x.state === "running";
  if (running && (x.lease_owner !== me.name || [WEB, "dashboard"].includes(x.lease_platform))) return null;
  return h("details", { "data-k": "own" + x.id, open: !running && !!x.not_here }, h("summary", { class: "small" }, t(running ? "Go on in your own agent" : "Use my own agent instead")),
    say(t(running ? "Use Batonlane to go on with {id}" : "Use Batonlane to take {id}", { id: x.id })), h("p", { class: "small" }, h("a", { href: "#/agents" }, t("How this works"))));
}

/* --- the page --- */

agents.load = async (code) => {
  const [list, flows, mine, ask] = await Promise.all([get("/agents"), get("/workflows"), get("/tickets?mine=true&state=ready"),
    code && me.human ? get("/device/" + encodeURIComponent(code)).catch((e) => { if (e instanceof Gone) throw e; return { problem: e.message }; }) : null]);
  return { code, list, ask, flows: flows.filter((w) => w.state === "active"), mine: mine.filter((x) => x.by !== "person") };
};
function agents({ code, list, ask, flows, mine }) {
  const origin = location.origin, name = TOOLS[tool], plain = /^(localhost|[\d.]+|\[.*)$/.test(location.hostname);
  const step = (n, head, ...more) => h("div", { class: "step counted" }, h("span", { class: "no", "aria-hidden": "true" }, String(n)), h("h3", {}, head), more);
  const either = (unix, win) => [say(windows ? win : unix, true), h("details", { "data-k": "os" + unix.length }, h("summary", { class: "small" }, t(windows ? "On macOS or Linux" : "On Windows, in PowerShell")), say(windows ? unix : win, true))];
  const block = (s) => h("pre", {}, s.split("\n").map((l) => h("div", {}, l)));
  const pick = h("select", { id: "say-flow", "aria-label": t("Workflow"), onchange: () => sentence() }, flows.map((w) => h("option", { value: w.name }, called(w)))), line = h("div", { id: "say-start" });
  const sentence = () => line.replaceChildren(say(startSentence(flows.find((w) => w.name === pick.value))));
  if (flows.length) { pick.value = agents.flow && flows.some((w) => w.name === agents.flow) ? agents.flow : flows[0].name; sentence(); }
  pick.addEventListener("change", () => { agents.flow = pick.value; });
  const phrases = [["Give it a file", "The log is in ./logs/run1.txt"], ["Keep a result", "Attach report.xlsx to this step"], ["You are stuck", "Ask Batonlane what to do about this error"], ["Someone else has to decide", "Ask my manager which version to test"], ["Finish the step", "This step is done. Show me the handoff first"], ["Hand it to a colleague", "Hand this step to bob"], ["It takes hours", "Look at the result again in two hours"], ["An earlier step was wrong", "The plan misses a case. Send it back"], ["You closed the session", "Go on with T-12"]];
  const trouble = [["“not logged in”", "Do step 2 again."], ["The agent does not use Batonlane", "Start a new session, and say “Use the batonlane-tickets skill”."], ["“Nothing to do right now”", "An earlier step is not finished, or waits for a person. Under Runs you see which one."], ["“you no longer hold T-12”", "Someone else has the step, or you took it over elsewhere. Look at it under Runs."], ["A certificate error", "Set SSL_CERT_FILE to the file with your company's CA. Your administrator knows it. Do not turn the check off."]];
  return [
    title(t("Use your own agent"), t("Run workflows in the coding agent on your computer, with the files and tools you have there. You need this if a skill runs scripts, and it is a matter of taste otherwise: everything can change hands between the web page and your agent.")),
    code && !me.human && h("p", { class: "message bad" }, t("Sign in with your company account to do this.")),
    ask && ask.problem && h("p", { class: "message bad", role: "alert" }, ask.problem),
    ask && ask.connected && h("p", { class: "message plain" }, t("This agent is already connected.")),
    ask && ask.code && !ask.connected && h("section", { class: "panel" }, h("h3", {}, t("Connect this agent?")), h("p", { class: "code" }, ask.code), h("p", {}, ask.label),
      h("p", {}, t("Only confirm if you just started this yourself, and the code is the same as on your screen.")), h("p", { class: "soft" }, t("It can take steps and finish them under your name. It cannot approve anything.")),
      h("div", { class: "actions" }, h("button", { class: "go", onclick: () => guard(async () => { await api("POST", "/device/" + encodeURIComponent(ask.code) + "/confirm"); flash = t("It is connected. Go back to your agent, and then to step 3 below."); history.replaceState(null, "", "#/agents"); await show(true); }) }, t("Yes, connect it")))),
    h("p", { class: "soft" }, t("You do not want to install anything?"), " ", h("a", { href: "#/workflows" }, t("Run a workflow on the web page"))),
    h("div", { class: "g-switch tools", role: "group", "aria-label": t("Which tool do you use?") }, Object.entries(TOOLS).map(([id, label]) => h("button", { type: "button", "aria-pressed": String(tool === id), onclick: () => { tool = id; localStorage.setItem("batonlane.tool", id); show(true); } }, label))),
    h("h2", {}, t("Set it up once, about two minutes")),
    list.length > 0 && h("p", { class: "soft" }, t("This computer is set up already? Go on with step 3.")),
    h("section", { class: "panel", id: "set-up" },
      step(1, t("Install the skill"), h("p", {}, t("Paste this into a terminal on your computer. It needs Python 3.9 or newer. After an update of Batonlane, run it again.")),
        either(`curl -fsSL ${origin}/install.py | python3 -`, `irm ${origin}/install.py -OutFile install.py; python install.py`),
        tool === "codex" && [h("p", { class: "key" }, t("Allow the connection first")), plain ? h("p", {}, t("Codex cannot reach localhost or a bare IP address. It needs a server with a name."))
          : [h("p", {}, t("Codex blocks the network. Add this to ~/.codex/config.toml, and take out sandbox_mode if it is there:")), block(codexRules(location.hostname))]]),
      step(2, t("Connect it to your account"), h("p", {}, t("The command shows a link and a code. Open the link, compare the code, and confirm.")),
        either(`python3 ~/.agents/${SCRIPT} login --url ${origin}`, `python "$HOME\\.agents\\${SCRIPT.replaceAll("/", "\\")}" login --url ${origin}`),
        h("p", { id: "connected", class: list.length ? "" : "soft" }, list.length ? [icon("check", true), " ", t("Connected: {list}", { list: list.map((a) => a.label || "#" + a.id).join(", ") })] : t("Not connected yet. This changes by itself when it has worked."))),
      step(3, t("Start a new session and try it"), h("p", {}, t("Open {tool} in the folder with the files for your work, and say:", { tool: name })), say(t("What should I work on next?")),
        tool === "opencode" && h("p", {}, t("Or type /batonlane. It shows what waits for you, which workflows you can start, and what you can say.")), h("p", { class: "soft small" }, t("It has to be a new session: skills are read when it starts.")))),
    h("h2", {}, t("Every day")),
    h("section", { class: "panel" },
      h("div", { class: "step" }, h("h3", {}, t("Start a workflow")), flows.length ? [h("p", {}, t("Choose one, and say this to your agent. It asks for what is missing.")), pick, line] : h("p", { class: "soft" }, t("No workflow is open to everyone yet."))),
      h("div", { class: "step" }, h("h3", {}, t("Take over a step that waits for you")), mine.length ? mine.slice(0, 5).map((x) => h("div", { "data-take": x.id }, h("p", { class: "small" }, x.case_title + "：" + x.title), say(t("Use Batonlane to take {id}", { id: x.id })))) : h("p", { class: "soft" }, t("Nothing waits for you right now. Such steps appear here and on the first page."))),
      h("div", { class: "step" }, h("h3", {}, t("What happens then")), h("ol", {}, ["The agent takes the step, reads what earlier steps left, and uses the skill that belongs to it.", "It attaches the results and writes a handoff. You can read both on the web page, under Runs.", "It says who goes on. If it is you, just go on in the same session."].map((x) => h("li", {}, t(x)))),
        h("p", { class: "message plain" }, t("Approving and reviewing is only possible here on the web page. No agent can do it for you."), " ", h("a", { href: "#/review" }, t("To the reviews"))),
        h("p", { class: "soft small" }, t("To take a step from your agent to the web page, press “Bring it here” on the step. The other way round, tell your agent to take it over.")))),
    h("h2", {}, t("While you work")),
    h("div", { class: "panel table" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, t("What you want")), h("th", {}, t("What you say")))), h("tbody", {}, phrases.map(([a, b]) => h("tr", {}, h("td", {}, t(a)), h("td", {}, t(b))))))),
    h("h2", {}, t("If something does not work")),
    h("section", { class: "panel", id: "trouble" }, trouble.map(([a, b]) => h("div", { class: "step" }, h("b", {}, t(a)), h("p", { class: "soft" }, t(b)))),
      tool !== "codex" && h("div", { class: "step" }, h("b", {}, t("{tool} asks about every command", { tool: name })), tool === "opencode" ? [h("p", { class: "soft" }, t("Allow this one script in opencode.json. The last rule that fits counts:")), block(OPENCODE_RULES)] : h("p", { class: "soft" }, t("The installer prints two rules. Add them to permissions.allow in ~/.claude/settings.json.")))),
    h("h2", {}, t("Connected")),
    list.length ? h("ul", { class: "panel table plain list" }, list.map((a) => { const id = a.label || "#" + a.id; return h("li", { class: "row" }, icon("agent"), h("b", {}, id), h("span", { class: "small soft" }, t("until {when}", { when: when(a.expires_at) })),
      me.human && h("button", { class: "link quiet small push", "aria-label": t("Disconnect") + " " + id, onclick: () => confirm(t("Disconnect {id}? Agents there can no longer use Batonlane under your name.", { id })) && guard(async () => { await api("DELETE", "/agents/" + a.id); flash = t("{id} is disconnected.", { id }); await show(true); }) }, t("Disconnect"))); })) : h("p", { class: "panel soft" }, t("Nothing is connected yet.")),
  ];
}
const OPENCODE_RULES = `{
  "permission": {
    "bash": {
      "*": "ask",
      "python3 *batonlane-tickets/scripts/batonlane.py *": "allow"
    }
  }
}`;
const codexRules = (host) => `default_permissions = "batonlane"

[features]
network_proxy = true

[permissions.batonlane.filesystem]
":root" = "read"
"~/.batonlane" = "write"

[permissions.batonlane.filesystem.":workspace_roots"]
"." = "write"

[permissions.batonlane.network]
enabled = true
allow_local_binding = true

[permissions.batonlane.network.domains]
"${host}" = "allow"`;
