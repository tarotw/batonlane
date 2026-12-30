"use strict";
/* A workflow as a graph that moves: every person has a lane, and the baton goes along the lines from one step to the next.
   Uses h, t, icon and who from index.html and builder.js. Like there: textContent only, never innerHTML.

   What moves is something that happened or, in the preview, something that will happen in this order. Nothing moves only
   to look busy. There is no library in here, because Batonlane also runs where a browser cannot reach the internet. */

Object.assign(BUILDER_ZH, {
  "Start": "開始", "End": "結束", "Graph": "流程圖", "List": "清單", "Graph of the workflow": "工作流的流程圖", "Show it as": "顯示方式",
  "Zoom in": "放大", "Zoom out": "縮小", "Fit": "看全圖", "Turn the graph": "換方向", "Show how it flows": "播放流程", "Replay this run": "重播過程", "Play": "播放", "Pause": "暫停", "One back": "上一格", "One on": "下一格", "Stop playing": "結束播放", "Position": "播放位置",
  "Click to add a step, or drag to the step that comes next": "點一下加一步，或拖到接下來的步驟", "Add a step here": "在這裡加一步", "Remove this connection": "移除這條連線", "It would go round in a circle.": "這樣會繞成一圈，不能接。",
  "asks for {list}": "提供 {list}", "{who} approves": "{who} 核准", "{who} reviews": "{who} 審核", "Hands on: {what}": "交付：{what}", "time {n}": "第 {n} 次", "back {n} times": "退回 {n} 次",
  "This only shows the order. Nothing is run.": "這裡只示範順序，不會真的執行。", "{who} starts it.": "由{who}開始。", "{who} works on “{step}”.": "{who} 進行「{step}」。", "{who} works on “{step}” with {skill}.": "{who} 用 {skill} 進行「{step}」。", "“{step}” waits until {who} approves it.": "「{step}」要先等 {who} 核准。", "“{step}” waits until {who} reviews it.": "「{step}」等 {who} 審核。",
  "{who} hands “{what}” to {to}.": "{who} 把「{what}」交給 {to}。", "“{step}” is finished.": "「{step}」完成。", "That is all: {n} steps, {k} handovers, {g} decisions by people.": "走完了：{n} 個步驟、交棒 {k} 次、由人把關 {g} 次。", "{who} takes over: {step}": "改由 {who} 做：{step}", "the result": "結果", "back: {when}": "退回：{when}", "Can turn out as: {list}": "可能的結果：{list}", "If “{when}”: “{step}” sends it back to “{to}”, and it goes on from there.": "如果「{when}」：「{step}」會退回「{to}」，從那裡重做。", "Only if “{step}” ended with: {results}.": "「{step}」的結果是「{results}」時才做。",
});

const FINISHED = ["done", "skipped", "unused"], NEEDS_PERSON = ["approval", "review", "waiting", "failed"];
const calm = matchMedia("(prefers-reduced-motion: reduce)");
const SIZES = { big: { w: 228, h: 66, down: 56, across: 76, beside: 34, pad: 20 }, small: { w: 172, h: 46, down: 30, across: 40, beside: 12, pad: 10 } };
const CAP = { w: 152, h: 38 }, HEAD = 40; // the start and the end; the row with the names of the lanes

/* --- where everything goes --- */

/* Steps that can run at the same time share a level. Levels follow the direction of the flow, lanes lie across it. A
   line that passes a level takes a free channel there, so it never runs through a step. */
function arrange(steps, dir, small, plain, loops = []) {
  const S = SIZES[small ? "small" : "big"], down = dir === "down";
  const M = down ? S.h : S.w, C = down ? S.w : S.h, gap = S[dir], capM = small ? 14 : down ? CAP.h : CAP.w, capC = small ? 14 : down ? CAP.w : CAP.h;
  const top = !plain && !down ? 30 : 0; // the name of a lane stands in the lane when the lanes lie flat
  const level = {}, byKey = {};
  for (const s of steps) { byKey[s.key] = s; level[s.key] = Math.max(-1, ...s.needs.map((n) => level[n] ?? -1)) + 1; }
  const levels = Math.max(0, ...steps.map((s) => level[s.key] + 1)), order = [...steps].sort((a, b) => level[a.key] - level[b.key]);
  const lanes = new Map();
  for (const s of order) { const l = plain ? "" : laneOf(s); if (!lanes.has(l)) lanes.set(l, { key: l, cells: {}, n: 0 }); const x = lanes.get(l); x.n++; (x.cells[level[s.key]] ||= []).push(s); }
  let at = 0;
  loops = loops.filter((x) => x.from in byKey && x.to in byKey);
  for (const l of lanes.values()) { l.span = Math.max(...Object.values(l.cells).map((c) => c.length)); l.at = at; const own = new Set(loops.filter((x) => [x.from, x.to].some((k) => (plain ? "" : laneOf(byKey[k])) === l.key)).map((x) => x.from + "<" + x.to)); l.side = own.size ? 54 + 24 * Math.min(3, own.size - 1) : 0; l.size = l.span * C + (l.span - 1) * S.beside + 2 * S.pad + top + l.side; at += l.size; } // room for the way back
  const m = {}, c = {}, main = (i) => capM + gap + i * (M + gap);
  const middle = (keys) => keys.reduce((n, k) => n + c[k] + C / 2, 0) / keys.length;
  for (let i = 0; i < levels; i++) for (const l of lanes.values()) {
    const cell = l.cells[i];
    if (!cell) continue;
    const pull = new Map(cell.map((s, j) => [s, s.needs.length ? middle(s.needs.filter((n) => n in c)) : j]));
    cell.sort((a, b) => pull.get(a) - pull.get(b));
    const free = l.size - l.side - 2 * S.pad - top - cell.length * C - (cell.length - 1) * S.beside;
    cell.forEach((s, j) => { m[s.key] = main(i); c[s.key] = l.at + S.pad + top + free / 2 + j * (C + S.beside); });
  }
  const xy = (a, b) => (down ? { x: b, y: a } : { x: a, y: b });
  const roots = steps.filter((s) => !s.needs.length).map((s) => s.key), used = new Set(steps.flatMap((s) => s.needs)), leaves = steps.filter((s) => !used.has(s.key)).map((s) => s.key);
  const inLane = (keys) => keys.filter((k) => plain || laneOf(byKey[k]) === laneOf(byKey[keys[0]]));
  const startC = roots.length ? middle(inLane(roots)) : 0, endC = leaves.length ? middle(inLane(leaves)) : 0, endM = main(levels);
  const taken = [], edges = [];
  const link = (id, from, to, l1, l2, m1, c1, m2, c2) => {
    let far = null;
    if (l2 - l1 > 1) {
      const walls = steps.filter((s) => level[s.key] > l1 && level[s.key] < l2).map((s) => [c[s.key] - 12, c[s.key] + C + 12]);
      const open = (x) => !walls.some(([a, b]) => x > a && x < b) && !taken.some((y) => Math.abs(y.c - x) < 12 && y.to !== to && y.from !== from && y.l1 < l2 && y.l2 > l1);
      const tries = [c1, c2, ...walls.flatMap(([a, b]) => [a, a - 12, a - 24, b, b + 12, b + 24])].filter(open);
      const x = tries.sort((a, b) => Math.abs(a - c1) + Math.abs(a - c2) - Math.abs(b - c1) - Math.abs(b - c2))[0] ?? Math.min(...walls.map(([a]) => a)) - 12 * taken.length;
      taken.push({ c: x, from, to, l1, l2 });
      far = [xy(main(l1 + 1) - 4, x), xy(main(l2 - 1) + M + 4, x)];
    }
    const a = xy(m1, c1), b = xy(m2 - 7, c2);
    edges.push({ id, from, to, far: !!far, p: [a, ...(far || [a, b]), b] });
  };
  for (const k of roots) link(">" + k, null, k, -1, level[k], capM, startC, m[k], c[k] + C / 2);
  for (const s of steps) for (const n of s.needs) if (n in m) link(n + ">" + s.key, n, s.key, level[n], level[s.key], m[n] + M, c[n] + C / 2, m[s.key], c[s.key] + C / 2);
  for (const k of leaves) link(k + ">", k, null, level[k], levels, m[k] + M, c[k] + C / 2, endM, endC);
  for (const s of steps) if (used.has(s.key) && stops(s, steps).length) link(s.key + ">", s.key, null, level[s.key], levels, m[s.key] + M, c[s.key] + C / 2, endM, endC);
  const cross = [0, at, ...taken.flatMap((x) => [x.c - 10, x.c + 10])], low = Math.min(...cross), high = Math.max(...cross), long = endM + capM;
  return { nodes: Object.fromEntries(steps.map((s) => [s.key, xy(m[s.key], c[s.key])])), caps: { start: xy(0, startC - capC / 2), end: xy(endM, endC - capC / 2) },
    lanes: [...lanes.values()].map(({ key, at, size, n }) => ({ key, at, size, n })), edges, level, x: down ? low : 0, y: down ? 0 : low, w: down ? high - low : long, h: down ? long : high - low };
}
/* The results after which nothing is done any more, although other results lead on. */
const stops = (s, steps) => { const next = steps.filter((x) => x.needs.includes(s.key)); return next.length ? (s.results || []).filter((r) => next.every((x) => x.only_if?.step === s.key && !x.only_if.results.includes(r))) : []; };
const laneOf = (s) => s.lane ?? s.assignee ?? "";

function path(e, down) {
  const curve = (a, b) => { const k = down ? Math.max(20, Math.abs(b.y - a.y) / 2) : Math.max(20, Math.abs(b.x - a.x) / 2);
    return down ? `C${a.x} ${a.y + k} ${b.x} ${b.y - k} ${b.x} ${b.y}` : `C${a.x + k} ${a.y} ${b.x - k} ${b.y} ${b.x} ${b.y}`; };
  const [s, a, b, z] = e.p;
  return `M${s.x} ${s.y}` + (e.far ? curve(s, a) + `L${b.x} ${b.y}` + curve(b, z) : curve(s, z));
}
const svg = (tag, props, ...inner) => { const e = document.createElementNS("http://www.w3.org/2000/svg", tag); for (const [k, v] of Object.entries(props)) e.setAttribute(k, v); e.append(...inner); return e; };
const mix = (a, b, k) => a + (b - a) * k, ease = (k) => (k < .5 ? 4 * k ** 3 : 1 - (-2 * k + 2) ** 3 / 2);

/* --- the graph on the page --- */

const GRAPHS = new Map();
/* The same graph is used again while it stays on the page, so that a change is seen as a movement and not as a new picture. */
function graph(id, steps, opts) {
  for (const [k, g] of GRAPHS) if (!g.el.isConnected) { g.gone(); GRAPHS.delete(k); }
  let g = GRAPHS.get(id);
  if (g) g.set(steps, opts); else GRAPHS.set(id, (g = newGraph(steps, opts)));
  return g.el;
}

/* opts: small, plain (no lanes), full (fills the page), select(key), selected, inputs, starter, diffs, loops, film() for
   the player with its label, and edit: { connect, cut, insert, assign } for the builder. */
function newGraph(first, options) {
  let steps = [], o = {}, plan = null, dir = "down", chosen = null, moved = false, gliding = 0, film = null, trip = 0, holding = null, hideCut = 0, late = false;
  const now = { nodes: {}, edges: {}, lanes: {}, caps: {}, view: null }; // what is drawn at this moment
  const nodes = new Map(), lines = new Map(), heads = new Map(), loops = new Map();
  const back = h("div", { class: "g-lanes", "aria-hidden": "true" }), sheet = svg("svg", { class: "g-lines", "aria-hidden": "true" }), names = h("div", { class: "g-names" });
  const wire = svg("path", { class: "g-wire" }), start = h("div", { class: "g-cap start" }), end = h("div", { class: "g-cap end" }), cut = h("div", { class: "g-cut", hidden: true }), batons = h("div", { class: "g-batons", "aria-hidden": "true" }), cards = h("div", { class: "g-cards" });
  const world = h("div", { class: "g-world" }, sheet, start, end, cards, cut, batons), tools = h("div", { class: "g-tools" }), player = h("div", { class: "g-player" }), foot = h("div", { class: "g-foot" }, player, tools);
  const el = h("div", { class: "graph", role: "group", "aria-label": t("Graph of the workflow") }, back, world, names, foot);
  const S = () => SIZES[o.small ? "small" : "big"];

  /* --- the view --- */
  const room = () => ({ w: el.clientWidth, h: el.clientHeight, top: !o.plain && dir === "down" ? HEAD : 0, foot: o.small || !steps.length ? 0 : film ? 92 : 47 });
  function zoomFor(p, r) { const pad = o.small ? 8 : 20; return Math.min((r.w - 2 * pad) / p.w, (r.h - r.top - r.foot - 2 * pad) / p.h, o.small ? 1 : 1.1); }
  function fitted() {
    const r = room(), least = o.small ? .8 : .6, best = zoomFor(plan, r), z = Math.max(least, best);
    const inner = r.h - r.top - r.foot, v = { z, x: (r.w - plan.w * z) / 2 - plan.x * z, y: r.top + (inner - plan.h * z) / 2 - plan.y * z };
    if (best < least) { // it does not fit, so show the part that matters now
      const k = (o.selected in plan.nodes && o.selected) || (steps.find((s) => ["running", ...NEEDS_PERSON, "ready"].includes(shownState(s))) || {}).key, at = k && plan.nodes[k];
      const place = (size, all, low, c) => (all * z <= size ? null : Math.min(20, Math.max(size - all * z - 20, c === null ? 20 : size / 2 - (c - low) * z)));
      const x = place(r.w, plan.w, plan.x, at ? at.x + S().w / 2 : null), y = place(inner, plan.h, plan.y, at ? at.y + S().h / 2 : null);
      if (x !== null) v.x = x - plan.x * z;
      if (y !== null) v.y = r.top + y - plan.y * z;
    }
    return v;
  }
  function look() {
    const { x, y, z } = now.view, down = dir === "down";
    world.style.transform = `translate(${x}px, ${y}px) scale(${z})`;
    el.style.backgroundPosition = `${x}px ${y}px`;
    el.style.backgroundSize = `${22 * z}px ${22 * z}px`;
    for (const [k, { band, name }] of heads) {
      const l = now.lanes[k];
      const at = (down ? x : y) + l.at * z, size = l.size * z;
      for (const e of [band, name]) { e.style.left = down ? at + "px" : ""; e.style.width = down ? size + "px" : ""; e.style.top = down ? "" : at + "px"; e.style.height = down || e === name ? "" : size + "px"; }
    }
    const shown = tools.querySelector(".g-zoom");
    if (shown) shown.textContent = Math.round(z * 100) + "%";
  }
  function zoom(by, px = el.clientWidth / 2, py = el.clientHeight / 2) {
    const v = now.view, z = Math.min(1.8, Math.max(.3, v.z * by)), k = z / v.z;
    now.view = { z, x: px - (px - v.x) * k, y: py - (py - v.y) * k };
    moved = true;
    look();
  }

  /* --- drawing one moment --- */
  function draw() {
    const down = dir === "down", s = S();
    for (const [k, n] of nodes) { const p = now.nodes[k]; n.el.style.transform = `translate(${p.x}px, ${p.y}px)`; }
    start.style.transform = `translate(${now.caps.start.x}px, ${now.caps.start.y}px)`;
    end.style.transform = `translate(${now.caps.end.x}px, ${now.caps.end.y}px)`;
    for (const [id, l] of lines) {
      const e = now.edges[id], d = path(e, down), z = e.p[3];
      for (const p of l.paths) p.setAttribute("d", d);
      l.head.setAttribute("d", down ? `M${z.x - 5} ${z.y - 1}L${z.x} ${z.y + 6}L${z.x + 5} ${z.y - 1}z` : `M${z.x - 1} ${z.y - 5}L${z.x + 6} ${z.y}L${z.x - 1} ${z.y + 5}z`);
    }
    let nth = 0;
    for (const [, l] of loops) { // on the outer side of the steps, from the later one to the earlier one
      const a = now.nodes[l.from], b = now.nodes[l.to];
      if (!a || !b) continue;
      const far = 52 + 24 * (nth++ % 4);
      const p = down ? { x: a.x + s.w, y: a.y + s.h * .4 } : { x: a.x + s.w * .4, y: a.y + s.h }, q = down ? { x: b.x + s.w + 7, y: b.y + s.h * .6 } : { x: b.x + s.w * .6, y: b.y + s.h + 7 };
      const out = down ? Math.max(p.x, q.x) + far : Math.max(p.y, q.y) + far;
      l.path.setAttribute("d", down ? `M${p.x} ${p.y}C${out} ${p.y} ${out} ${q.y} ${q.x} ${q.y}` : `M${p.x} ${p.y}C${p.x} ${out} ${q.x} ${out} ${q.x} ${q.y}`);
      l.head.setAttribute("d", down ? `M${q.x + 1} ${q.y - 5}L${q.x - 6} ${q.y}L${q.x + 1} ${q.y + 5}z` : `M${q.x - 5} ${q.y + 1}L${q.x} ${q.y - 6}L${q.x + 5} ${q.y + 1}z`);
      const mid = l.path.getPointAtLength(l.path.getTotalLength() / 2);
      l.tag.style.transform = `translate(${mid.x}px, ${mid.y}px) translate(-50%, -50%)`;
    }
    for (const l of lines.values()) if (l.when) { const at = l.line.getPointAtLength(l.line.getTotalLength() * .5); l.when.style.transform = `translate(${at.x}px, ${at.y}px) translate(-50%, -50%)`; }
    look();
  }
  /* From what is drawn now to the plan. */
  function glide(ms) {
    const mine = ++gliding, from = structuredClone(now), view = moved && now.view ? now.view : fitted();
    const goal = { nodes: plan.nodes, caps: plan.caps, edges: Object.fromEntries(plan.edges.map((e) => [e.id, e])), lanes: Object.fromEntries(plan.lanes.map((l) => [l.key, l])), view };
    const point = (a, b, k) => ({ x: mix(a.x, b.x, k), y: mix(a.y, b.y, k) });
    const frame = (k) => {
      now.nodes = Object.fromEntries(Object.entries(goal.nodes).map(([id, p]) => [id, point(from.nodes[id] || p, p, k)]));
      now.caps = { start: point(from.caps.start || goal.caps.start, goal.caps.start, k), end: point(from.caps.end || goal.caps.end, goal.caps.end, k) };
      now.lanes = Object.fromEntries(Object.entries(goal.lanes).map(([id, l]) => { const f = from.lanes[id] || l; return [id, { at: mix(f.at, l.at, k), size: mix(f.size, l.size, k) }]; }));
      now.edges = Object.fromEntries(plan.edges.map((e) => {
        const f = from.edges[e.id], follow = (key, cap, p, i) => { // a new line hangs on its two steps while they still move
          const end = key ? [now.nodes[key], goal.nodes[key]] : [now.caps[cap], goal.caps[cap]];
          return { x: p.x + end[0].x - end[1].x, y: p.y + end[0].y - end[1].y };
        };
        return [e.id, { far: e.far, p: f && f.far === e.far ? e.p.map((p, i) => point(f.p[i], p, k)) : [follow(e.from, "start", e.p[0]), e.p[1], e.p[2], follow(e.to, "end", e.p[3])] }];
      }));
      if (from.view && !(moved && gliding !== mine)) { if (!moved) now.view = { x: mix(from.view.x, view.x, k), y: mix(from.view.y, view.y, k), z: mix(from.view.z, view.z, k) }; } else now.view = view;
      draw();
    };
    if (!ms || calm.matches || !from.view) return frame(1);
    const began = performance.now();
    frame(0);
    const tick = (time) => { if (mine !== gliding) return; const k = Math.min(1, Math.max(0, (time - began) / ms)); frame(ease(k)); if (k < 1) requestAnimationFrame(tick); };
    requestAnimationFrame(tick);
  }
  function replan(ms) {
    late = !el.clientWidth || !el.clientHeight; // not on the page yet, or it has no room at this moment
    if (late) return;
    if (o.small) dir = "across";
    else if (chosen) dir = chosen;
    else if (o.dir) dir = o.dir;
    else { const r = room(), z = (d) => zoomFor(arrange(steps, d, false, o.plain, ways()), r); dir = z("across") * 1.15 >= Math.min(1, z("down")) ? "across" : "down"; }
    if (el.dataset.dir !== dir) { el.dataset.dir = dir; for (const k of ["edges", "caps", "lanes"]) now[k] = {}; }
    plan = arrange(steps, dir, o.small, o.plain, o.small ? [] : ways());
    if (o.small) el.style.height = Math.round(Math.min(200, plan.h * Math.min(1, Math.max(.8, (el.clientWidth - 16) / plan.w))) + 26) + "px";
    const has = (map, keys, off) => { for (const [k, x] of map) if (!keys.has(k)) { off(x); map.delete(k); } };
    has(nodes, new Set(steps.map((s) => s.key)), (n) => n.el.remove());
    for (const s of steps) if (!nodes.has(s.key)) {
      const near = s.needs.map((n) => now.nodes[n]).find(Boolean); // a new step comes out of the one before it
      if (near && now.view) now.nodes[s.key] = near;
      nodes.set(s.key, newNode(s.key));
    }
    steps.forEach((s, i) => { const e = nodes.get(s.key).el; if (cards.children[i] !== e) cards.insertBefore(e, cards.children[i] || null); }); // the order for the Tab key
    has(lines, new Set(plan.edges.map((e) => e.id)), (l) => { l.g.remove(); l.when?.remove(); });
    for (const e of plan.edges) if (!lines.has(e.id)) lines.set(e.id, newLine(e));
    has(heads, new Set(plan.lanes.map((l) => l.key)), (x) => { x.band.remove(); x.name.remove(); });
    for (const l of plan.lanes) {
      if (!heads.has(l.key)) { const x = { band: h("div", { class: "g-lane" }), name: h("div", { class: "g-name" }) }; heads.set(l.key, x); back.append(x.band); names.append(x.name); }
    }
    glide(ms);
  }

  /* --- steps and lines --- */
  function newNode(key) {
    const button = h("button", { type: "button", class: "node", "data-step": key, onclick: () => { if (dragged) { dragged = false; return; } if (o.select) o.select(key); } });
    const n = { el: h("div", { onanimationend: (e) => e.currentTarget.classList.remove("fresh"), class: "g-node" + (now.view && !calm.matches ? " fresh" : "") }, button), button, face: "" };
    button.addEventListener("pointerdown", (e) => dragStep(e, key, n));
    button.addEventListener("focus", () => { if (button.matches(":focus-visible")) bring(key); });
    if (o.edit) n.el.append(h("button", { type: "button", class: "g-port", title: t("Click to add a step, or drag to the step that comes next"), "aria-label": t("Add a step after this"), onpointerdown: (e) => dragLine(e, key), onclick: () => { if (dragged) { dragged = false; return; } o.edit.insert(key); } }, icon("plus", true)));
    return n;
  }
  function newLine(e) {
    const line = svg("path", { class: "line" }), trail = svg("path", { class: "trail" }), flow = svg("path", { class: "stream" }), hit = svg("path", { class: "hit" }), head = svg("path", { class: "head" });
    const g = svg("g", { class: "g-line", "data-edge": e.id }, line, trail, flow, head, ...(o.edit ? [hit] : []));
    if (o.edit) { hit.addEventListener("pointerenter", () => showCut(e.id)); hit.addEventListener("pointerleave", leaveCut); }
    sheet.append(g);
    return { g, line, trail, head, paths: [line, trail, flow, hit] };
  }
  const ways = () => [...(o.routes || []), ...(o.loops || [])];
  const shownState = (s) => (film ? film.frames[film.i].states[s.key] : holding && s.key in holding ? holding[s.key] : s.state);
  const judge = (list) => (list?.length ? list.map((r) => (r === OTHER ? t("someone else") : people(r).join("/"))).join(" › ") : t("anyone who may approve"));
  function face(s, state) {
    const number = steps.indexOf(s) + 1, round = film ? film.frames[film.i].rounds?.[s.key] : s.round;
    const no = h("span", { class: "no" }, state === "done" ? icon("check", true) : String(number));
    if (o.small) return [no, h("span", { class: "g-words" }, h("b", {}, s.title), h("small", {}, [s.person, state && state !== "done" && state !== "blocked" && t(state)].filter(Boolean).join(" · ")))];
    const how = s.skill ? h("span", { class: "chip skill" }, s.skill) : s.gap || s.by || !("by" in s) ? h("span", { class: "chip" + (s.gap ? " gap" : "") }, t(s.gap ? "By hand, a skill is missing" : s.by === "person" ? "By hand" : "The agent itself")) : h("span", { class: "chip open" }, t("Not decided"));
    const diff = o.diffs && o.diffs[s.key];
    return [no, h("span", { class: "g-words" }, h("b", { title: s.title }, s.title), h("span", { class: "g-how" }, state && !["blocked", ...FINISHED].includes(state) ? h("span", { class: "state " + state }, t(state)) : how,
      s.outputs?.length > 0 && h("span", { class: "g-clip", title: t("Must be attached: {list}", { list: s.outputs.join(", ") }) }, icon("clip", true), String(s.outputs.length)),
      s.results?.length > 0 && h("span", { class: "g-clip", title: t("Can turn out as: {list}", { list: s.results.join(" / ") }) }, icon("flow", true), s.result && state !== "blocked" ? s.result : String(s.results.length)))),
      s.gate.before && h("span", { class: "g-gate before" + (state === "approval" ? " here" : state && !["blocked"].includes(state) ? " passed" : "") }, icon("gate", true), h("span", {}, t("{who} approves", { who: judge(s.approvers) }))),
      s.gate.after && h("span", { class: "g-gate after" + (state === "review" ? " here" : state === "done" ? " passed" : "") }, icon("gate", true), h("span", {}, t("{who} reviews", { who: judge(s.reviewers) }))),
      s.deliver && h("span", { class: "g-pack", title: t("Hands on: {what}", { what: s.deliver }) }, icon("baton", true), h("span", {}, s.deliver)),
      (round > 1 || (diff && diff.length)) && h("span", { class: "g-mark" }, round > 1 ? t("time {n}", { n: round }) : t(diff === "new" ? "new" : "changed"))];
  }
  /* Colours and words. Where things are is not touched here. */
  function paint() {
    if (!plan) return;
    const states = Object.fromEntries(steps.map((s) => [s.key, shownState(s)])), holds = new Set();
    el.classList.toggle("playing", !!film);
    el.classList.toggle("running", Object.values(states).some(Boolean));
    for (const s of steps) {
      const n = nodes.get(s.key), state = states[s.key], key = JSON.stringify([lang, s, state, steps.indexOf(s), o.diffs?.[s.key], film?.frames[film.i].rounds?.[s.key]]);
      if (!n) continue;
      if (n.face !== key) {
        const talk = !film && n.face && !s.state && !o.small; // something about this step was just decided
        n.face = key;
        n.button.replaceChildren(...face(s, state).filter(Boolean));
        n.button.setAttribute("aria-label", [steps.indexOf(s) + 1 + ". " + s.title, state && t(state), s.person || who(s.assignee)].filter(Boolean).join(", "));
        if (talk && !calm.matches) n.button.animate([{ boxShadow: "0 0 0 0 var(--accent)" }, { boxShadow: "0 0 0 10px transparent" }], { duration: 900, easing: "ease-out" });
      }
      n.button.className = "node " + (state || "") + (s.key === o.selected ? " selected" : "") + (s.key === o.now ? " now" : "") + (o.diffs?.[s.key]?.length ? " differs" : "") + (o.open?.has(s.key) ? " unsure" : "") + (o.select ? "" : " still");
      n.button.setAttribute("aria-pressed", String(s.key === o.selected));
      if (o.now === s.key) n.button.setAttribute("aria-current", "step"); else n.button.removeAttribute("aria-current");
      if (state === "running" || state === "ready") holds.add(laneOf(s));
    }
    const lane = Object.fromEntries(steps.map((s) => [s.key, laneOf(s)])), begun = Object.values(states).some((x) => x);
    let fresh = false;
    for (const e of plan.edges) {
      const l = lines.get(e.id), to = states[e.to], one = steps.find((s) => s.key === e.from), asked = one && steps.find((s) => s.key === e.to)?.only_if;
      const on = o.small || !one ? [] : e.to ? (asked?.step === e.from ? asked.results : []) : stops(one, steps), only = on.join(" / ");
      const other = !e.to && only && one.result && !on.includes(one.result); // it ended in another way, and goes on
      const passed = to !== "unused" && !other && (e.from ? ["done", "skipped"].includes(states[e.from]) : begun);
      if (only && !l.when) { l.when = h("span", { class: "g-when" }); batons.before(l.when); fresh = true; } else if (!only && l.when) { l.when.remove(); l.when = null; }
      if (only && l.when.textContent !== only) { l.when.textContent = only; l.when.title = only; }
      l.g.setAttribute("class", "g-line" + (only ? " only" : "") + (e.from && e.to && lane[e.from] !== lane[e.to] ? " hand" : "") + (passed ? " passed" : "") + (passed && to === "running" ? " fed" : ""));
    }
    for (const l of plan.lanes) {
      const { band, name } = heads.get(l.key), label = l.key ? who(l.key) : t("Not decided"), key = lang + label + holds.has(l.key);
      band.className = "g-lane" + (l.key ? "" : " nobody") + (holds.has(l.key) ? " holds" : "");
      band.hidden = name.hidden = !!o.plain;
      if (name.dataset.key !== key) { name.dataset.key = key; name.className = "g-name" + (holds.has(l.key) ? " holds" : "") + (l.key ? "" : " nobody"); name.replaceChildren(h("span", { class: "avatar" }, l.key.startsWith("@") ? icon("agent", true) : l.key ? l.key.slice(0, 2) : "?"), h("b", {}, label), holds.has(l.key) ? icon("baton", true) : ""); }
    }
    const words = o.inputs?.length ? t("asks for {list}", { list: o.inputs.map(calledField).join(", ") }) : "";
    const said = [icon("run", true), h("span", {}, h("b", {}, t("Start")), words && h("small", { title: words }, words))];
    start.replaceChildren(...(o.small ? [] : o.begin ? [h("button", { type: "button", class: "g-begin", id: "g-begin", title: t("Edit the fields"), "aria-label": t("Given at the start") + ": " + t("Edit the fields"), onclick: () => o.begin() }, said)] : said));
    end.replaceChildren(...(o.small ? [] : [icon("flag", true), h("b", {}, t("End"))]));
    start.classList.toggle("passed", begun);
    end.classList.toggle("passed", steps.length > 0 && begun && steps.every((s) => FINISHED.includes(states[s.key])));
    const shown = (o.loops || []).slice(0, film ? film.frames[film.i].loops ?? 0 : undefined), wanted = new Map();
    for (const x of o.small ? [] : o.routes || []) { const id = x.from + "<" + x.to, had = wanted.get(id); wanted.set(id, { ...x, n: 0, text: had ? had.text + " / " + x.text : x.text }); } // what can happen, and then what did
    for (const x of shown) { const id = x.from + "<" + x.to; wanted.set(id, { ...x, n: (wanted.get(id)?.n || 0) + 1 }); }
    for (const [id, l] of loops) if (!wanted.has(id)) { l.g.remove(); l.tag.remove(); loops.delete(id); }
    for (const [id, x] of wanted) {
      if (!loops.has(id)) { const p = svg("path", { class: "line" }), head = svg("path", { class: "head" }), g = svg("g", { class: "g-line loop" }, p, head), tag = h("span", { class: "g-tag" }); sheet.append(g); batons.before(tag); loops.set(id, { g, path: p, head, tag, from: x.from, to: x.to }); fresh = true; }
      loops.get(id).tag.textContent = x.n ? t("back {n} times", { n: x.n }) : t("back: {when}", { when: x.text });
      loops.get(id).tag.className = "g-tag" + (x.n ? "" : " maybe");
      loops.get(id).g.setAttribute("class", "g-line loop" + (x.n ? "" : " maybe"));
      loops.get(id).tag.title = x.text || "";
    }
    if (fresh && now.view) draw();
  }
  /* Move the view just enough to see a step. */
  function bring(key) {
    const p = plan?.nodes[key], v = now.view, r = room();
    if (!p || !v) return;
    const shift = (at, size, from, to) => (at < from ? from - at : at + size > to ? to - at - size : 0);
    const dx = shift(v.x + p.x * v.z, S().w * v.z, 20, r.w - 20), dy = shift(v.y + p.y * v.z, S().h * v.z, r.top + 20, r.h - r.foot - 10);
    if (dx || dy) { now.view = { z: v.z, x: v.x + dx, y: v.y + dy }; moved = true; look(); }
  }

  /* --- the baton --- */
  /* Carries what one step hands on along the lines. The promise says whether it arrived; a newer trip ends an older one. */
  function carry(moves, ms = 950) {
    const mine = ++trip;
    batons.replaceChildren();
    for (const l of lines.values()) l.g.classList.remove("carrying");
    if (calm.matches || document.hidden || !el.isConnected) return Promise.resolve(true);
    const going = moves.map(({ id, what, loop }) => {
      const l = loop ? loops.get(id) : lines.get(id);
      if (!l) return null;
      const p = loop ? l.path : l.line, b = h("span", { class: "baton" + (loop ? " loop" : "") }, icon("baton", true), what && h("span", {}, what));
      batons.append(b);
      l.g.classList.add("carrying");
      return { l, p, b, loop };
    }).filter(Boolean);
    if (!going.length) return Promise.resolve(true);
    return new Promise((done) => {
      const began = performance.now();
      const tick = (time) => {
        if (mine !== trip) return done(false);
        const k = ease(Math.min(1, Math.max(0, (time - began) / ms)));
        for (const { l, p, b, loop } of going) {
          const all = p.getTotalLength(), at = p.getPointAtLength(all * k);
          b.style.transform = `translate(${at.x}px, ${at.y}px) translate(-50%, -50%)`;
          if (!loop) { l.trail.style.strokeDasharray = all; l.trail.style.strokeDashoffset = all * (1 - k); }
        }
        if (time - began < ms) return requestAnimationFrame(tick);
        batons.replaceChildren();
        for (const { l } of going) l.g.classList.remove("carrying");
        done(true);
      };
      requestAnimationFrame(tick);
    });
  }
  const outOf = (key) => plan.edges.filter((e) => e.from === key).map((e) => ({ id: e.id, what: e.to && steps.find((s) => s.key === key)?.deliver }));

  /* --- playing --- */
  function play(frames, note) {
    film = { frames, i: 0, on: true, note, run: 0 };
    bar();
    if (!moved) glide(320); // the player needs some room
    go(0, false);
    roll();
  }
  async function go(i, move) {
    const f = film, next = f.frames[i], run = f.run;
    say(next);
    if (move && next.moves?.length) {
      const states = { ...f.frames[f.i].states };
      for (const m of next.moves) { const from = !m.loop && m.id.split(">")[0]; if (from) states[from] = next.states[from]; }
      f.frames.push({ ...next, states }); // who hands on is finished before the baton leaves, and a way back is there before it is taken
      const was = f.i;
      f.i = f.frames.length - 1;
      paint();
      f.frames.pop();
      f.i = was;
      const there = await carry(next.moves);
      if (film !== f || run !== f.run || !there) return false;
    } else { trip++; batons.replaceChildren(); }
    f.i = i;
    paint();
    const range = player.querySelector("input");
    if (range) { range.value = i; range.style.setProperty("--at", (100 * i) / Math.max(1, f.frames.length - 1) + "%"); }
    if (!moved && next.at && now.view) follow(next.at);
    return true;
  }
  const say = (f) => player.querySelector("p")?.replaceChildren(f.when ? h("time", {}, f.when) : "", f.say);
  function follow(key) { const was = now.view.z * plan.w > el.clientWidth || now.view.z * plan.h > el.clientHeight; if (was) { bring(key); moved = false; } }
  async function roll() {
    const f = film, run = ++f.run;
    f.on = true;
    bar();
    while (film === f && f.run === run && f.i < f.frames.length - 1) {
      await new Promise((r) => setTimeout(r, f.frames[f.i].ms || 1100));
      if (film !== f || f.run !== run || !(await go(f.i + 1, true))) return;
    }
    if (film === f && f.run === run) { f.on = false; bar(); }
  }
  function halt(i) { film.run++; film.on = false; go(Math.min(film.frames.length - 1, Math.max(0, i)), false); bar(); }
  function stop() { if (!film) return; film.run++; film = null; trip++; batons.replaceChildren(); for (const l of lines.values()) l.g.classList.remove("carrying"); bar(); paint(); if (!moved && plan) glide(320); }
  const small = (pic, label, run, props) => h("button", { type: "button", "aria-label": t(label), title: t(label), onclick: run, ...props }, icon(pic, true));
  function bar() {
    const f = film, focus = player.contains(document.activeElement) && document.activeElement.dataset.b;
    foot.hidden = !!o.small || !steps.length;
    player.hidden = o.small || (!o.film && !f) || !steps.length;
    player.classList.toggle("on", !!f);
    if (!f) player.replaceChildren(h("button", { type: "button", "data-b": "play", onclick: () => { const x = o.film(); play(x.frames, x.note); } }, icon("run", true), t(o.filmName || "Show how it flows")));
    else {
      const range = h("input", { type: "range", min: 0, max: f.frames.length - 1, value: f.i, "aria-label": t("Position"), oninput: (e) => halt(+e.target.value) });
      range.style.setProperty("--at", (100 * f.i) / Math.max(1, f.frames.length - 1) + "%");
      if (!player.querySelector("input")) player.replaceChildren(h("p", { "aria-live": "polite" }), h("div", { class: "g-keys" }));
      const keys = player.querySelector(".g-keys"), old = keys.querySelector("input");
      const first = f.on ? small("pause", "Pause", () => halt(f.i), { "data-b": "play" }) : small(f.i === f.frames.length - 1 ? "again" : "run", "Play", () => { if (f.i === f.frames.length - 1) go(0, false); roll(); }, { "data-b": "play" });
      if (old) keys.replaceChild(first, keys.firstChild); // the slider stays while someone holds it
      else keys.replaceChildren(first, small("back", "One back", () => halt(f.i - 1)), range, small("next", "One on", () => halt(f.i + 1)), small("close", "Stop playing", stop));
      if (!old && f.note) keys.append(h("span", { class: "soft small" }, f.note));
      say(f.frames[f.i]);
    }
    if (focus === "play") player.querySelector("[data-b=play]")?.focus();
  }
  function toolbar() {
    tools.hidden = !!o.small || !steps.length;
    if (tools.dataset.lang === lang) return;
    tools.dataset.lang = lang;
    tools.replaceChildren(small("minus", "Zoom out", () => zoom(1 / 1.2)), h("span", { class: "g-zoom" }), small("plus", "Zoom in", () => zoom(1.2)), small("fit", "Fit", () => { moved = false; glide(320); }), small("turn", "Turn the graph", () => { chosen = dir === "down" ? "across" : "down"; moved = false; stop(); replan(0); paint(); }));
  }

  /* --- moving things by hand --- */
  let dragged = false;
  const spot = (e) => { const r = el.getBoundingClientRect(), v = now.view; return { x: (e.clientX - r.left - v.x) / v.z, y: (e.clientY - r.top - v.y) / v.z }; };
  /* Calls back once the pointer really moves, and at the end with whether it ever did. */
  function track(e, move, done) {
    const x0 = e.clientX, y0 = e.clientY, target = e.currentTarget;
    let far = false;
    const on = (ev) => { if (ev.pointerId !== e.pointerId) return; far ||= Math.hypot(ev.clientX - x0, ev.clientY - y0) > 5; if (far) move(ev, ev.clientX - x0, ev.clientY - y0); };
    const off = (ev) => { if (ev.pointerId !== e.pointerId) return; for (const [k, f] of [["pointermove", on], ["pointerup", off], ["pointercancel", off]]) removeEventListener(k, f); done(ev, far && ev.type === "pointerup"); if (far && target.tagName === "BUTTON") { dragged = true; setTimeout(() => (dragged = false)); } };
    for (const [k, f] of [["pointermove", on], ["pointerup", off], ["pointercancel", off]]) addEventListener(k, f);
  }
  /* A step dropped in the lane of a colleague is theirs from then on. */
  function dragStep(e, key, n) {
    if (!o.edit || film || e.button) return;
    const s = steps.find((x) => x.key === key), down = dir === "down";
    let over = null, p = null;
    const ends = [];
    track(e, (ev, dx, dy) => {
      if (!p) { gliding++; p = now.nodes[key]; for (const e of plan.edges) for (const [k, i] of [[e.from, 0], [e.to, 3]]) if (k === key) ends.push([now.edges[e.id], i, now.edges[e.id].p[i]]); }
      const at = spot(ev), c = down ? at.x : at.y, by = (q) => ({ x: q.x + dx / now.view.z, y: q.y + dy / now.view.z });
      over = plan.lanes.find((l) => c >= l.at && c < l.at + l.size) || null;
      n.el.classList.add("lifted");
      now.nodes[key] = by(p);
      for (const [e, i, q] of ends) e.p[i] = by(q); // its lines come along
      draw();
      for (const [k, x] of heads) x.band.classList.toggle("target", !!over && k === over.key && k !== laneOf(s));
    }, (ev, far) => {
      n.el.classList.remove("lifted");
      for (const x of heads.values()) x.band.classList.remove("target");
      if (!far) return;
      glide(260);
      if (over && over.key !== laneOf(s)) o.edit.assign(key, over.key || null);
    });
  }
  function dragLine(e, key) {
    if (film || e.button) return;
    const s = S(), down = dir === "down", p = now.nodes[key], a = down ? { x: p.x + s.w / 2, y: p.y + s.h } : { x: p.x + s.w, y: p.y + s.h / 2 };
    let to = null;
    sheet.append(wire);
    track(e, (ev) => {
      const b = spot(ev);
      wire.setAttribute("d", path({ p: [a, a, b, b] }, down));
      const under = document.elementFromPoint(ev.clientX, ev.clientY)?.closest(".g-node");
      to = [...nodes].find(([, n]) => n.el === under)?.[0] || null;
      for (const [k, n] of nodes) n.el.classList.toggle("target", k === to && k !== key);
    }, (ev, far) => {
      wire.remove();
      for (const n of nodes.values()) n.el.classList.remove("target");
      if (far && to && to !== key) o.edit.connect(key, to);
    });
  }
  function showCut(id) {
    if (film || el.querySelector(".lifted")) return;
    clearTimeout(hideCut);
    const e = plan.edges.find((x) => x.id === id), l = lines.get(id);
    if (!e || !l) return;
    const mid = l.line.getPointAtLength(l.line.getTotalLength() * (e.far ? .5 : .62));
    cut.replaceChildren(small("plus", "Add a step here", () => { cut.hidden = true; o.edit.insert(e.from, e.to); }), ...(e.from && e.to ? [small("close", "Remove this connection", () => { cut.hidden = true; o.edit.cut(e.from, e.to); })] : []));
    cut.style.transform = `translate(${mid.x}px, ${mid.y}px) translate(-50%, -50%)`;
    cut.hidden = false;
    for (const [k, x] of lines) x.g.classList.toggle("over", k === id);
  }
  const leaveCut = () => { clearTimeout(hideCut); hideCut = setTimeout(() => { cut.hidden = true; for (const x of lines.values()) x.g.classList.remove("over"); }, 260); };
  cut.addEventListener("pointerenter", () => clearTimeout(hideCut));
  cut.addEventListener("pointerleave", leaveCut);
  el.addEventListener("pointerdown", (e) => {
    if (e.button || o.small || e.target.closest("button, input, .g-foot")) return;
    const v = now.view;
    if (!v) return;
    track(e, (ev, dx, dy) => { el.classList.add("panning"); gliding++; now.view = { ...v, x: v.x + dx, y: v.y + dy }; moved = true; look(); },
      (ev, far) => { el.classList.remove("panning"); if (!far && o.edit && o.selected) o.select(null); });
  });
  el.addEventListener("wheel", (e) => {
    if (!now.view || o.small || !(e.ctrlKey || e.metaKey || o.full)) return; // the page itself scrolls on
    e.preventDefault();
    const r = el.getBoundingClientRect();
    if (e.ctrlKey || e.metaKey) return zoom(Math.exp(-e.deltaY * .004), e.clientX - r.left, e.clientY - r.top);
    gliding++;
    now.view = { ...now.view, x: now.view.x - (e.shiftKey ? e.deltaY : e.deltaX), y: now.view.y - (e.shiftKey ? 0 : e.deltaY) };
    moved = true;
    look();
  }, { passive: false });

  /* --- new data --- */
  const form = () => JSON.stringify([steps.map((s) => [s.key, s.needs, laneOf(s), stops(s, steps).length > 0]), o.plain, ways().map((x) => [x.from, x.to])]);
  function set(list, more) {
    const before = Object.fromEntries(steps.map((s) => [s.key, s.state])), had = (o.loops || []).length, shape = form(), focus = el.contains(document.activeElement) && document.activeElement;
    steps = list; o = more;
    if (focus) queueMicrotask(() => { if (focus.isConnected && document.activeElement === document.body) focus.focus({ preventScroll: true }); });
    el.classList.toggle("bare", !steps.length);
    toolbar();
    const same = shape === form();
    if (!same && film && !o.replay) stop();
    if (!film) bar();
    if (!plan) return;
    const finished = steps.filter((s) => s.key in before && before[s.key] && !FINISHED.includes(before[s.key]) && ["done", "skipped"].includes(s.state)).map((s) => s.key), backs = (o.loops || []).slice(had);
    if (!same) replan(460);
    if (film || !(finished.length || backs.length)) { if (!film) holding = null; return paint(); }
    // Something was finished just now. The next steps change only when the baton arrives there.
    const moves = [...finished.flatMap(outOf).filter((m) => steps.find((s) => s.key === m.id.split(">").pop())?.state !== "unused"), ...backs.map((x) => ({ id: x.from + "<" + x.to, loop: true, what: x.text }))], late = new Set(backs.length ? steps.map((s) => s.key) : moves.map((m) => m.id.split(">").pop()));
    const wait = (holding = Object.fromEntries([...late].filter((k) => k in before).map((k) => [k, before[k]])));
    paint();
    carry(moves, 1200).then(() => { if (holding === wait) { holding = null; paint(); } });
  }
  const watch = new ResizeObserver(() => { if (!el.clientWidth) return; if (!plan || late || (!chosen && !o.dir && !o.small)) replan(0); else glide(0); paint(); });
  set(first, options);
  watch.observe(el);
  return { el, set, gone: () => { watch.disconnect(); film = null; gliding++; trip++; } };
}

/* --- films: what the player shows --- */

const names = (list) => [...new Set(list)].join(lang === "zh" ? "、" : ", ");
/* What will happen, in order, when everything goes well. */
function preview(steps, inputs) {
  const frames = [], states = Object.fromEntries(steps.map((s) => [s.key, "blocked"])), W = (s) => (s.assignee ? who(s.assignee) : t("Someone")), J = (list) => judges(list);
  const title = (key) => steps.find((s) => s.key === key)?.title || key, only = (s) => (s.only_if ? t("Only if “{step}” ended with: {results}.", { step: title(s.only_if.step), results: s.only_if.results.join(" / ") }) + (lang === "zh" ? "" : " ") : "");
  const add = (say, more) => frames.push({ states: { ...states }, say, ...more }), all = (row, state) => row.forEach((s) => (states[s.key] = state));
  const each = (row, f) => row.slice(0, 2).map(f).join(lang === "zh" ? "" : " ") + (row.length > 2 ? " …" : "");
  const line = (row) => each(row, (s) => only(s) + t(s.skill ? "{who} works on “{step}” with {skill}." : "{who} works on “{step}”.", { who: W(s), step: s.title, skill: s.skill }));
  let hands = 0, gates = 0;
  add(t("{who} starts it.", { who: t("whoever starts it") }) + (inputs?.length ? " " + t("asks for {list}", { list: inputs.map(calledField).join(", ") }) : ""));
  const levels = rows(steps);
  levels.forEach((row, i) => {
    const first = row.filter((s) => s.gate.before), last = row.filter((s) => s.gate.after), at = row[0].key;
    let moves = i ? [] : row.map((s) => ({ id: ">" + s.key }));
    if (first.length) { all(row.filter((s) => !s.gate.before), "running"); all(first, "approval"); add(each(first, (s) => t("“{step}” waits until {who} approves it.", { step: s.title, who: J(s.approvers) })), { at, moves }); moves = []; gates += first.reduce((n, s) => n + (s.approvers.length || 1), 0); }
    all(row, "running");
    add(line(row), { at, moves, ms: 1500 });
    if (last.length) { all(last, "review"); all(row.filter((s) => !s.gate.after), "done"); add(each(last, (s) => t("“{step}” waits until {who} reviews it.", { step: s.title, who: J(s.reviewers) })), { at }); gates += last.reduce((n, s) => n + (s.reviewers.length || 1), 0); }
    all(row, "done");
    const out = row.flatMap((s) => steps.filter((x) => x.needs.includes(s.key)).map((x) => [s, x])), given = out.filter(([a, b]) => a.assignee !== b.assignee);
    hands += given.length;
    const ends = row.filter((s) => !steps.some((x) => x.needs.includes(s.key)));
    add(given.length ? each([...new Set(given.map(([a]) => a))], (a) => t("{who} hands “{what}” to {to}.", { who: W(a), what: a.deliver || t("the result"), to: names(given.filter(([x]) => x === a).map(([, b]) => W(b))) })) : each(row, (s) => t("“{step}” is finished.", { step: s.title })),
      { moves: [...out.map(([a, b]) => ({ id: a.key + ">" + b.key, what: a.deliver })), ...ends.map((s) => ({ id: s.key + ">" }))], ms: 700 });
  });
  for (const r of routesOf(steps)) add(t("If “{when}”: “{step}” sends it back to “{to}”, and it goes on from there.", { when: r.text, step: title(r.from), to: title(r.to) }), { at: r.to, moves: [{ id: r.from + "<" + r.to, loop: true, what: r.text }], ms: 1500 });
  add(t("That is all: {n} steps, {k} handovers, {g} decisions by people.", { n: steps.length, k: hands, g: gates }));
  return { frames, note: t("This only shows the order. Nothing is run.") };
}

/* The ways back that a workflow foresees. */
const routesOf = (steps) => steps.flatMap((s) => (s.rework || []).map((r) => ({ from: s.key, to: r.to, text: r.when })));
/* The steps of a run without replaced ones. A step that was done again stays in its old place. */
function current(c) {
  const place = {};
  c.tickets.forEach((x, i) => (place[x.key] ??= i));
  return c.tickets.filter((x) => x.state !== "superseded").sort((a, b) => place[a.key] - place[b.key]);
}
/* The steps of a run as the graph wants them. A step that was sent back is still the same step, for the next time. */
function runSteps(c) {
  const keys = Object.fromEntries(c.tickets.map((x) => [x.id, x.key])), rounds = {};
  for (const x of c.tickets) rounds[x.key] = (rounds[x.key] || 0) + 1;
  return current(c).map((x) => {
    const holder = x.lease_owner || x.worked_by || x.assignee;
    return { key: x.key, title: x.title, needs: x.needs.map((n) => keys[n]), assignee: x.assignee, lane: holder || x.candidates.join(", ") || ANYONE, person: holder || whose(x), skill: x.skill, by: x.by || "agent", deliver: x.deliver, outputs: x.outputs, gate: { before: x.gate_before, after: x.gate_after }, approvers: x.approvers, reviewers: x.reviewers, results: x.results, result: x.result, only_if: x.only_if_step && { step: x.only_if_step, results: x.only_if_results }, rework: x.routes, state: shownAs(x), round: rounds[x.key], id: x.id };
  });
}
/* Which step sent the work back to which one. */
function runLoops(c, log) {
  const keys = Object.fromEntries(c.tickets.map((x) => [x.id, x.key]));
  return log.filter((e) => e.type === "ticket.rework").map((e) => ({ from: keys[e.ticket_id], to: keys[e.data.back_to], text: e.data.reason }));
}
/* What did happen, from the history. Long waits are cut short, the times are shown. */
function replay(c, log) {
  const steps = runSteps(c), keys = Object.fromEntries(c.tickets.map((x) => [x.id, x.key])), titles = Object.fromEntries(steps.map((s) => [s.key, s.title])), states = Object.fromEntries(steps.map((s) => [s.key, "blocked"])), rounds = Object.fromEntries(steps.map((s) => [s.key, 1]));
  const frames = [], out = (key) => { const s = steps.find((x) => x.key === key), next = steps.filter((x) => x.needs.includes(key)); return next.length ? next.map((x) => ({ id: key + ">" + x.key, what: s.deliver })) : [{ id: key + ">" }]; };
  let loops = 0;
  const NEW = { "ticket.ready": "ready", "ticket.approval": "approval", "ticket.claimed": "running", "ticket.review": "review", "ticket.done": "done", "ticket.question": "waiting", "ticket.released": "ready", "ticket.retry": "ready", "ticket.failed": "failed", "ticket.answered": "ready", "ticket.skip": "skipped", "ticket.unused": "unused" };
  for (const e of log) {
    const key = keys[e.ticket_id];
    let next = NEW[e.type], moves = [];
    if (e.type === "ticket.approved") next = e.data.next ? states[key] : e.data.gate === "before" ? "ready" : "done"; // with `next`, someone else decides after that
    if (e.type === "ticket.rejected") next = e.data.gate === "before" ? "failed" : "ready";
    if (e.type === "ticket.rework") {
      const again = Object.keys(e.data.new || {}).map((id) => keys[id]);
      for (const k of again) { states[k] = "blocked"; rounds[k]++; }
      for (const s of steps) if (["ready", "approval"].includes(states[s.key]) && s.needs.some((n) => again.includes(n))) states[s.key] = "blocked";
      const after = (k) => steps.filter((s) => s.needs.includes(k)).flatMap((s) => [s.key, ...after(s.key)]);
      for (const k of after(keys[e.data.back_to])) if (states[k] === "unused") states[k] = "blocked";
      loops++;
      moves = [{ id: key + "<" + keys[e.data.back_to], loop: true, what: e.data.reason }];
    } else if (next && key) { if (["done", "skipped"].includes(next)) moves = out(key); states[key] = next; } else if (!["case.created", "case.done", "case.cancelled"].includes(e.type)) continue;
    if (e.type === "ticket.ready" && frames.length) { frames[frames.length - 1].states[key] = "ready"; continue; } // it is ready once the baton arrives
    const more = e.type === "ticket.rework" || e.type === "ticket.rejected" ? e.data.reason || e.data.comment : "";
    frames.push({ states: { ...states }, rounds: { ...rounds }, loops, moves, at: key, when: when(e.at), say: [t(e.type), key && titles[key]].filter(Boolean).join(lang === "zh" ? "：" : ": ") + " · " + e.actor + (more ? " · " + more : ""), ms: e.type === "ticket.claimed" ? 1000 : 650 });
  }
  if (frames.length) Object.assign(frames[frames.length - 1], { states: Object.fromEntries(steps.map((s) => [s.key, s.state])), rounds: Object.fromEntries(steps.map((s) => [s.key, s.round])) });
  return { frames };
}

/* --- graph or list --- */

let view = localStorage.getItem("batonlane.view") === "list" ? "list" : "graph";
const viewSwitch = (redraw) => h("div", { class: "g-switch", role: "group", "aria-label": t("Show it as") }, [["graph", "Graph", "flow"], ["list", "List", "list"]].map(([id, label, pic]) =>
  h("button", { type: "button", "aria-pressed": String(view === id), onclick: () => { view = id; localStorage.setItem("batonlane.view", id); redraw(); } }, icon(pic, true), t(label))));
