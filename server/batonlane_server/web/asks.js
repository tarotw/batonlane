"use strict";
/* What people fill in and upload: the fields of a workflow and of a step, to set up and to use.
   Uses h, t, api, get, note and field from the other files. Like there: textContent only, never innerHTML. */

Object.assign(BUILDER_ZH, {
  "Given at the start": "開始時要提供的資料", "Whoever starts the workflow fills these in or uploads them. Every step can use them.": "開始工作流的人要填或上傳，後面每一步都能用。",
  "Asked of whoever does this step": "做這一步的人要提供的資料", "What only exists once the work has come this far, such as a log or a measured number.": "做到這一步才會有的東西，例如 log 檔或量到的數字。",
  "Add a field": "加一個欄位", "Remove this field": "移除這個欄位", "New field": "新欄位", "What is asked for": "要提供什麼", "Kind of field": "欄位類型",
  "Line of text": "一行文字", "Longer text": "長文字", "A number": "數字", "Date": "日期", "Choice": "選項", "File": "檔案",
  "Must be given": "必填", "Several are allowed": "可以給多個", "Options, one per line": "選項，一行一個", "Formats, such as .pdf .xlsx. Empty: any": "檔案格式，例如 .pdf .xlsx，空白就是都可以", "A hint, such as where to find it": "提示，例如去哪裡找",
  "Write {{{name}}} in the instructions to use it there.": "在做法說明裡寫 {{{name}}} 就會帶入。", "Write at least two options, one per line.": "至少要寫兩個選項，一行一個。", "Yes": "是", "No": "否",
  "may be left out": "可不填", "several": "可多個", "Edit the fields": "編輯欄位", "Nothing is asked for at the start.": "開始時不用提供資料。", "{n} fields": "{n} 個欄位",
  "Choose a file": "選擇檔案", "Choose files": "選擇檔案（可多選）", "or drop it here": "或把檔案拖到這裡", "Or a link": "或貼連結", "Take out {name}": "拿掉 {name}", "Not chosen": "未選擇",
  "Please give: {list}": "請提供：{list}", "{name} is larger than {n} MB. Put it on a shared drive and give the link.": "{name} 超過 {n} MB，請放到共用空間，再貼連結。", "{name} does not fit. It takes: {list}": "{name} 的格式不符，這裡收：{list}", "Uploading…": "上傳中…",
  "Given already: {list}": "已提供：{list}", "Use the one from last time: {name}": "沿用上次的：{name}", "First, this is needed from you": "開始之前，需要你提供這些", "Still needed from you": "還需要你提供這些", "The agent begins when you have sent it.": "送出後 agent 就會開始。",
  "Send it, and begin": "送出並開始", "Send it": "送出", "Change what was given": "修改提供的資料", "What was given at this step": "這一步提供的資料", "Files given at the start": "開始時提供的檔案", "Asked for": "要提供的資料", "ticket.filled": "提供資料",
});
Object.assign(BUILDER_EN, { "ticket.filled": "Filled in" });

const KINDS = [["text", "Line of text"], ["lines", "Longer text"], ["number", "A number"], ["date", "Date"], ["choice", "Choice"], ["file", "File"]];
/* A plain name is one line of text. */
const asked = (x) => ({ label: "", type: "text", required: true, many: false, options: [], accept: [], help: "", ...(typeof x === "string" ? { name: x } : x) });
const calledField = (x) => { const a = asked(x); return a.label || a.name.replace(/_/g, " "); };
/* "Specification (File, .pdf, may be left out)" */
function described(x) {
  const a = asked(x), more = [a.type !== "text" && t(KINDS.find(([k]) => k === a.type)[1]), a.options.join(" / "), a.accept.join(" "), a.many && t("several"), !a.required && t("may be left out")].filter(Boolean);
  return calledField(a) + (more.length ? (lang === "zh" ? "（" + more.join("，") + "）" : " (" + more.join(", ") + ")") : "");
}
const fieldsOf = (list) => (list || []).map(described).join(lang === "zh" ? "、" : ", ");
/* The files of one step, or with null those from the start. One that was replaced by another is left out. */
const filesOf = (c, id) => c.artifacts.filter((a) => a.ticket_id === id && !a.replaced);

/* --- setting them up, in the builder --- */

/* A name for {{name}} that nothing else has. */
function freeName(d, label, own) {
  const taken = new Set([...d.inputs, ...d.steps.flatMap((s) => s.asks || [])].filter((a) => a !== own).map((a) => asked(a).name));
  const plain = label.trim().replace(/[^\p{L}\p{N}_]+/gu, "_").replace(/^[\p{N}_]+|_+$/gu, "").slice(0, 40) || "field";
  let name = plain;
  for (let n = 2; taken.has(name); n++) name = plain + "_" + n;
  return name;
}
const usedIn = (d, name) => d.steps.some((s) => [s.title, s.instructions, s.deliver, ...(s.outputs || [])].join(" ").replace(/\s/g, "").includes("{{" + name + "}}"));
/* `edit(fn)` runs fn(list, draft) on the draft that is saved. */
function asksEditor(id, list, edit) {
  const one = (x, i) => {
    const a = asked(x), at = `${id}-${i}`, set = (fn) => edit((all, d) => { if (all[i]) fn(all[i], d); });
    const lines = (e, by) => [...new Set(e.target.value.split(by).map((o) => o.trim()).filter(Boolean))];
    const check = (key, label) => h("label", { class: "check", for: `${at}-${key}` }, h("input", { type: "checkbox", id: `${at}-${key}`, checked: a[key], onchange: (e) => { const v = e.target.checked; set((y) => { y[key] = v; }); } }), t(label));
    return h("div", { class: "ask", role: "group", "aria-label": calledField(a) },
      h("div", { class: "row" },
        h("input", { id: at + "-label", value: calledField(a), maxlength: 200, "aria-label": t("What is asked for"), placeholder: t("What is asked for"), onchange: (e) => { const v = e.target.value.trim(); if (v) set((y, d) => { if (!usedIn(d, y.name)) y.name = freeName(d, v, y); y.label = v === y.name.replace(/_/g, " ") ? "" : v; }); } }),
        h("select", { id: at + "-type", "aria-label": t("Kind of field"), onchange: (e) => { const v = e.target.value; set((y) => { y.type = v; if (v === "choice" && y.options.length < 2) y.options = [t("Yes"), t("No")]; }); } }, KINDS.map(([k, label]) => h("option", { value: k, selected: k === a.type }, t(label)))),
        h("button", { type: "button", class: "plain", "aria-label": t("Remove this field"), title: t("Remove this field"), onclick: () => edit((all) => all.splice(i, 1)) }, icon("close", true))),
      a.type === "choice" && h("textarea", { id: at + "-options", rows: Math.max(2, a.options.length), "aria-label": t("Options, one per line"), onchange: (e) => { const v = lines(e, "\n"); if (v.length < 2) return note(t("Write at least two options, one per line."), true); set((y) => { y.options = v; }); } }, a.options.join("\n")),
      a.type === "file" && h("input", { id: at + "-accept", value: a.accept.join(" "), "aria-label": t("Formats, such as .pdf .xlsx. Empty: any"), placeholder: t("Formats, such as .pdf .xlsx. Empty: any"), onchange: (e) => { const v = lines(e, /[\s,，、]+/); set((y) => { y.accept = v; }); } }),
      h("input", { id: at + "-help", value: a.help, maxlength: 500, "aria-label": t("A hint, such as where to find it"), placeholder: t("A hint, such as where to find it"), onchange: (e) => { const v = e.target.value.trim(); set((y) => { y.help = v; }); } }),
      h("div", { class: "row" }, check("required", "Must be given"), ["choice", "file"].includes(a.type) && check("many", "Several are allowed")),
      id === "in" && h("p", { class: "soft small" }, t("Write {{{name}}} in the instructions to use it there.", { name: a.name })));
  };
  return h("div", { class: "asks", id }, (list || []).map(one),
    h("button", { type: "button", class: "link small", id: id + "-more", onclick: () => edit((all, d) => { all.push(asked({ name: freeName(d, t("New field")), type: "file" })); }) }, icon("plus", true), t("Add a field")));
}

/* --- filling them in --- */

/* { nodes, read }: `read` uploads what was chosen and gives the values, or throws with what is missing.
   had: values that are there already. last: files from an earlier try, which can be used again. */
function askForm(list, at, { had = {}, last = [] } = {}) {
  const fields = list.map((x, i) => {
    const a = asked(x), id = `${at}-${i}`, hint = a.help;
    const label = calledField(a) + (a.required ? "" : lang === "zh" ? "（可不填）" : " (" + t("may be left out") + ")");
    if (a.type === "file") return { a, ...fileField(a, id, label, had[a.name], last.filter((f) => f.input === a.name)) };
    const old = had[a.name] ?? "";
    if (a.type === "choice" && a.many) {
      const on = String(old).split(", "), boxes = a.options.map((o, n) => h("input", { type: "checkbox", id: `${id}-${n}`, value: o, checked: on.includes(o) }));
      return { a, node: h("fieldset", { class: "results" }, h("legend", {}, label), boxes.map((b) => h("label", { class: "check", for: b.id }, b, b.value)), hint && h("p", { class: "soft small" }, hint)), value: () => boxes.filter((b) => b.checked).map((b) => b.value) };
    }
    const more = { id, "data-keep": true, required: a.required };
    const input = a.type === "lines" ? h("textarea", { ...more, rows: 4 }, String(old))
      : a.type === "choice" ? h("select", more, h("option", { value: "" }, t("Not chosen")), a.options.map((o) => h("option", { value: o, selected: o === old }, o)))
      : h("input", { ...more, type: a.type, step: a.type === "number" && "any", value: old });
    return { a, node: field(label, input, hint), value: () => input.value.trim() };
  });
  return {
    nodes: fields.length > 0 && h("div", { class: "fields" }, fields.map((f) => f.node)),
    async read() {
      const now = fields.map((f) => [f, f.value()]), none = (v) => !v || !v.length;
      const missing = now.filter(([{ a }, v]) => a.required && none(v) && !(a.type === "file" && had[a.name]));
      if (missing.length) throw new Error(t("Please give: {list}", { list: missing.map(([{ a }]) => calledField(a)).join(lang === "zh" ? "、" : ", ") }));
      const values = {};
      for (const [{ a }, v] of now) {
        if (none(v)) { if (a.type !== "file" && had[a.name]) values[a.name] = ""; continue; }
        values[a.name] = a.type !== "file" ? v : [];
        if (a.type === "file") for (const f of v) values[a.name].push(f instanceof File ? (await (await api("PUT", "/uploads/" + encodeURIComponent(f.name), f)).json()).id : f);
      }
      return values;
    },
    /* What was entered, by the name of the field, for a sentence to an agent. A page does not know where a file lies. */
    told: () => Object.fromEntries(fields.filter(({ a }) => a.type !== "file").map(({ a, value }) => [a.name, [value()].flat().join(", ").replace(/\s+/g, " ").slice(0, 300)])),
    /* For the title of what is started: short values, and files by their names. */
    words: () => fields.flatMap(({ a, value }) => (a.type === "lines" ? [] : [value()].flat().map((v) => (v instanceof File ? v.name : v)))).filter(Boolean),
  };
}
function tooLarge(f) {
  return f.size > me.max_file && t("{name} is larger than {n} MB. Put it on a shared drive and give the link.", { name: f.name, n: Math.floor(me.max_file / 1048576) });
}
function fileField(a, id, label, had, last) {
  let chosen = [];
  const problem = h("div", { role: "alert" }), shown = h("ul", { class: "plain chosen" });
  const link = h("input", { type: "text", id: id + "-link", "data-keep": true, placeholder: t("Or a link") + "  https://…", "aria-label": calledField(a) + ": " + t("Or a link") });
  const input = h("input", { type: "file", id, class: "unseen", multiple: a.many, accept: a.accept.join(",") || null, onchange: () => add([...input.files]) });
  const again = last.map((f, n) => h("input", { type: "checkbox", id: `${id}-last-${n}`, value: f.id }));
  function add(list) {
    problem.replaceChildren();
    for (const f of list) {
      const wrong = tooLarge(f) || (a.accept.length && !a.accept.some((x) => f.name.toLowerCase().endsWith(x)) && t("{name} does not fit. It takes: {list}", { name: f.name, list: a.accept.join(" ") }));
      if (wrong) problem.replaceChildren(h("p", { class: "message bad" }, wrong));
      else chosen = a.many ? [...chosen.filter((x) => x.name !== f.name), f] : [f];
    }
    draw();
  }
  function draw() {
    shown.replaceChildren(...chosen.map((f) => h("li", { class: "row" }, h("span", { class: "text" }, f.name), h("span", { class: "soft small" }, sized(f.size)),
      h("button", { type: "button", class: "plain", "aria-label": t("Take out {name}", { name: f.name }), title: t("Take out {name}", { name: f.name }), onclick: () => { chosen = chosen.filter((x) => x !== f); draw(); } }, icon("close", true)))));
    if (!chosen.length) input.value = "";
  }
  const box = h("div", { class: "drop",
    ondragover: (e) => { e.preventDefault(); box.classList.add("over"); }, ondragleave: () => box.classList.remove("over"),
    ondrop: (e) => { e.preventDefault(); box.classList.remove("over"); add([...e.dataTransfer.files].slice(0, a.many ? undefined : 1)); } },
    input, h("button", { type: "button", class: "small-button", onclick: () => input.click() }, t(a.many ? "Choose files" : "Choose a file")), h("span", { class: "soft small" }, t("or drop it here"), a.accept.length > 0 && " · " + a.accept.join(" ")), shown, link);
  const node = h("div", { class: "filefield" }, h("label", { for: id }, label), a.help && h("p", { class: "soft small" }, a.help), had && h("p", { class: "small" }, t("Given already: {list}", { list: had })),
    again.map((x, n) => h("label", { class: "check", for: x.id }, x, t("Use the one from last time: {name}", { name: last[n].name }))), box, problem);
  return { node, value: () => { const all = [...chosen, ...link.value.trim().split(/\s+(?=\S+:\/\/|\\\\)/).filter(Boolean), ...again.filter((x) => x.checked).map((x) => x.value)]; return a.many ? all : all.slice(0, 1); } };
}
const sized = (n) => (n < 1024 ? n + " B" : n < 1048576 ? Math.round(n / 1024) + " KB" : (n / 1048576).toFixed(1) + " MB");

/* What was filled in at a step, for whoever looks at it. */
function given(x) {
  const list = (x.asks || []).map(asked).filter((a) => a.name in (x.answers || {}));
  return list.length > 0 && h("div", { class: "quote" }, h("p", { class: "key" }, t("What was given at this step")), h("dl", { class: "args" }, list.map((a) => h("div", {}, h("dt", {}, calledField(a)), h("dd", { class: "text" }, String(x.answers[a.name]))))));
}
const lacks = (x) => (x.asks || []).map(asked).some((a) => a.required && !(a.name in (x.answers || {})));
