// Host-agnostic Field rendering engine: canvas + accessible DOM overlay.
// Zero product dependencies, DOM nodes only (no HTML string injection), capability-gated via `can`.
//
// Design invariants:
//   - Proximity and solid fill vs. outline separate your moves from others'
//     moves; no band line is drawn between them.
//   - Every untrusted string is rendered via textContent; URLs are validated
//     against allowedSchemes before creating any link.
//   - Zoom, agent launch, notes, actions, and fullscreen takeover are off by
//     default and activate only when the host declares them in `can`.
//   - Coverage receipt (BRIEFING.md B6) stays visible whenever provided.

import {
  DEFAULT_ALLOWED_SCHEMES,
  DEFAULT_FIELD_MAX,
  fieldHash,
  fieldTerms,
  fieldThemes,
  safeSourceUrl,
  validateCapabilities,
} from "./adapter.js";
import { FIELD_CSS } from "./styles.js";

export { FIELD_CSS, fieldHash, fieldTerms, fieldThemes };
export const FIELD_MAX = DEFAULT_FIELD_MAX;
export const FIELD_BLUE = Object.freeze({ light: "#002FA7", dark: "#4570FF" });

const REPLY_MAX_CHARS = 2000;
const SVG_NS = "http://www.w3.org/2000/svg";

function clip(text, max) {
  const s = String(text || "").trim();
  return s.length > max ? `${s.slice(0, max - 1)}…` : s;
}

function joinNames(list) {
  if (!list || !list.length) return "";
  if (list.length === 1) return list[0];
  return `${list.slice(0, -1).join(", ")} and ${list[list.length - 1]}`;
}

/** Short hover label and detail lines for any mark (at You or zoomed scopes). */
export function fieldWords(shape) {
  const lead = shape.verb || (shape.kind === "meeting" ? "Meeting" : shape.kind === "gap" ? "Missing" : "Look");
  const short = [lead, shape.who].filter(Boolean).join(" · ");
  const where = [shape.where, shape.age].filter(Boolean).join(" · ");
  return { short, title: shape.title || "", where };
}

/**
 * Preview what pressing Enter on the center line will do before anything sends.
 * Host-neutral: only proposes agent dispatch when `canStart` is true, and host
 * notes/commands only when `canTell` is true.
 */
export function fieldIntent(text, { agents = [], pick = null, loading = false, canStart = false, canTell = false, hostName = "host" } = {}) {
  const clean = String(text || "").trim();
  if (!clean) return null;
  const noteMatch = /^(note|remember|correct|drop):\s*(.*)$/i.exec(clean);
  if (noteMatch) {
    if (!canTell) return { to: "none", go: "", says: `${hostName} does not accept notes from Field.` };
    const how = noteMatch[1].toLowerCase();
    const rest = noteMatch[2].trim();
    if (!rest) return null;
    if (how === "correct") return { to: "tell", go: "↩ correct", send: clean, says: `Sent to ${hostName} as a correction for your next read.` };
    if (how === "drop") return { to: "tell", go: "↩ drop", send: clean, says: `Sent to ${hostName} to leave this out of your next read.` };
    return { to: "tell", go: "↩ propose note", send: `remember: ${rest}`, says: `Proposed to ${hostName}. Nothing becomes durable until you approve it.` };
  }
  if (canStart) {
    let agent = null;
    let job = clean;
    const at = /^@(\S+)\s*([\s\S]*)$/.exec(clean);
    if (at) {
      const want = at[1].toLowerCase();
      agent = agents.find((a) => a.name.toLowerCase().replace(/\s+/g, "") === want)
        || agents.find((a) => a.name.toLowerCase().replace(/\s+/g, "").startsWith(want))
        || null;
      job = at[2].trim();
      if (!agent && loading) return { to: "none", go: "", says: "Looking for your agents…" };
      if (!agent) return { to: "none", go: "", says: `No agent named @${at[1]}. Available: ${agents.map((a) => a.name).join(", ") || "none"}.` };
    } else if (pick) {
      agent = agents.find((a) => a.id === pick || a.pubkey === pick) || null;
    }
    if (!agent && loading) return { to: "none", go: "", says: "Looking for your agents…" };
    if (!agent && !canTell) {
      return { to: "none", go: "", says: "Prefix with @agent to name who should start this." };
    }
    if (agent) {
      if (!job) return { to: "none", go: "", agent, says: `Type the job for ${agent.name}.` };
      const others = agents.filter((a) => a !== agent).map((a) => `@${a.name.split(/\s+/)[0]}`).slice(0, 3);
      return {
        to: "agent",
        agent,
        go: `↩ start ${agent.name}`,
        send: job,
        says: `${agent.name} picks this up through ${hostName}.${others.length ? ` Use ${others.join(" or ")} for another agent.` : ""}`,
      };
    }
  }
  if (canTell) {
    return { to: "tell", go: `↩ tell ${hostName}`, send: clean, says: `Sent to ${hostName}.` };
  }
  return { to: "none", go: "", says: "Read-only field." };
}

function makeSvg(doc, shapes) {
  const svg = doc.createElementNS(SVG_NS, "svg");
  svg.setAttribute("viewBox", "0 0 16 16");
  svg.setAttribute("width", "16");
  svg.setAttribute("height", "16");
  svg.setAttribute("aria-hidden", "true");
  for (const [tag, attrs] of shapes) {
    const el = doc.createElementNS(SVG_NS, tag);
    for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, String(v));
    svg.appendChild(el);
  }
  return svg;
}

// Static legend glyphs built via DOM nodes only.
const KEY_ROWS = [
  ["first", "Ring: do this first", [
    ["circle", { cx: 8, cy: 8, r: 6.6, fill: "none", stroke: "currentColor", "stroke-width": 1 }],
    ["circle", { cx: 8, cy: 8, r: 3.6, fill: "currentColor" }],
  ]],
  ["fill", "Solid: your move", [
    ["circle", { cx: 8, cy: 8, r: 4.6, fill: "currentColor" }],
  ]],
  ["line", "Outline: someone else's move", [
    ["circle", { cx: 8, cy: 8, r: 4.6, fill: "none", stroke: "currentColor", "stroke-width": 1.4 }],
  ]],
  ["blue", "Blue: you watch this", [
    ["circle", { cx: 8, cy: 8, r: 5, fill: "var(--field-blue)" }],
  ]],
  null,
  ["ask", "Circle: a person", [
    ["circle", { cx: 8, cy: 8, r: 4.6, fill: "none", stroke: "currentColor", "stroke-width": 1.4 }],
  ]],
  ["look", "Square: something to read", [
    ["rect", { x: 3.5, y: 3.5, width: 9, height: 9, fill: "none", stroke: "currentColor", "stroke-width": 1.4 }],
  ]],
  ["time", "Bar: a meeting", [
    ["rect", { x: 1.5, y: 5, width: 13, height: 6, rx: 3, fill: "none", stroke: "currentColor", "stroke-width": 1.4 }],
  ]],
  ["stuck", "Triangle: stuck or missing", [
    ["path", { d: "M8 2.5 L13.5 12.5 L2.5 12.5 Z", fill: "none", stroke: "currentColor", "stroke-width": 1.4, "stroke-linejoin": "miter" }],
  ]],
  ["move", "Orbit: work under way", [
    ["path", { d: "M2 11 Q7 3 13 6", fill: "none", stroke: "currentColor", "stroke-width": 1.2 }],
    ["circle", { cx: 13, cy: 6, r: 1.8, fill: "currentColor" }],
  ]],
];

/**
 * Mount the Field interface inside `el`.
 *
 * Options:
 *   preview?: boolean          — still frame, no interactive listeners
 *   can?: { act, tell, start, zoom, fullscreen }
 *   levels?: string[]          — scope names when can.zoom is true (index 0 is You)
 *   hostName?: string          — label for host buttons/messages
 *   allowedSchemes?: string[]  — URL scheme allowlist for Open links
 */
export function mountField(el, options = {}) {
  const preview = !!options.preview;
  let cap = validateCapabilities(options.can);
  let levels = cap.zoom && Array.isArray(options.levels) && options.levels.length >= 2
    ? [...options.levels]
    : ["You"];
  const hostName = String(options.hostName || "host");
  let allowedSchemes = Array.isArray(options.allowedSchemes) && options.allowedSchemes.length
    ? [...options.allowedSchemes]
    : [...DEFAULT_ALLOWED_SCHEMES];
  let urlValidators = options.urlValidators && typeof options.urlValidators === "object"
    ? { ...options.urlValidators }
    : null;

  const doc = el.ownerDocument;
  const win = doc.defaultView || globalThis;
  let W = 0, H = 0, dpr = 1, raf = 0, last = 0, gone = false;
  let model = { focus: null, shapes: [], groups: [], orbits: [], coverage: null, quiet: null, stale: null };
  let base = model;
  let slots = new Map();
  let seat = new Map();
  let handlers = {};
  let flags = {};
  const shapes = new Map();
  let arcs = [];
  let needles = [];
  let focal = [{ x: 0, y: 0, t: 0 }, { x: 0, y: 0, t: 0 }];
  let pulses = [];
  let open = null, hovered = null, pointer = null, kbd = false, shown = "", run = null, said = null, saidAt = 0, ticked = 0;
  let swirl = 0, drift = 1;
  let poked = 0, drawn = 0;
  const poke = () => { poked = win.performance ? win.performance.now() : Date.now(); };
  const nowMs = () => (win.performance ? win.performance.now() : Date.now());
  const still = !!(win.matchMedia && win.matchMedia("(prefers-reduced-motion: reduce)").matches);
  const aside = new Set();
  const launched = [];
  let full = false;
  let level = 0, zoomDir = 0, zoomAt = 0, wheelSum = 0, wheelAt = 0;
  let ink = "#000000", paper = "#ffffff", faint = "#666666", blue = FIELD_BLUE.light, mono = "ui-monospace, monospace", dark = false;

  const stage = doc.createElement("div");
  stage.className = "thou-field-stage";
  el.appendChild(stage);

  const make = (tag, className, parent = stage) => {
    const node = doc.createElement(tag);
    if (className) node.className = className;
    parent.appendChild(node);
    return node;
  };

  const canvas = make("canvas", "thou-field-canvas");
  let g = null;
  try { g = canvas.getContext("2d"); } catch { g = null; }
  const nextFrame = (fn) => (win.requestAnimationFrame ? win.requestAnimationFrame(fn) : 0);

  const hover = make("div", "thou-field-label");
  const focusLine = make("div", "thou-field-focus");
  const question = make("div", "thou-field-q");
  const source = make("div", "thou-field-src", question);
  const body = make("div", "thou-field-body", question);
  const note = make("div", "thou-field-note", question);
  note.hidden = true;
  const input = preview ? null : make("input", "thou-field-input");
  const ahead = preview ? null : make("div", "thou-field-ahead");
  const where = preview ? null : make("div", "thou-field-where");
  const actions = make("div", "thou-field-actions");
  const quiet = make("div", "thou-field-quiet");
  const staleLine = preview ? null : make("div", "thou-field-stale");
  if (staleLine) staleLine.setAttribute("role", "status");

  const grow = preview ? null : make("button", "thou-field-grow");
  const exit = preview ? null : make("button", "thou-field-exit");
  if (grow && exit) {
    grow.type = "button";
    grow.append("Full screen ", Object.assign(doc.createElement("kbd"), { textContent: "⌘⌥F" }));
    exit.type = "button";
    exit.append(`Back to ${hostName} `, Object.assign(doc.createElement("kbd"), { textContent: "esc" }));
    grow.hidden = !cap.fullscreen;
    exit.hidden = !cap.fullscreen;
  }

  const key = preview ? null : make("div", "thou-field-key");
  const keyRow = new Map();
  if (key) {
    key.setAttribute("aria-hidden", "true");
    for (const entry of KEY_ROWS) {
      if (!entry) { make("div", "thou-field-key-gap", key); continue; }
      const [id, text, glyph] = entry;
      const row = make("div", "thou-field-key-row", key);
      row.appendChild(makeSvg(doc, glyph));
      row.append(doc.createTextNode(text));
      keyRow.set(id, row);
    }
  }
  let keyLit = "";
  function lightKey(item) {
    const want = item ? [item.next ? "first" : "", item.yours ? "fill" : "line", item.form, item.watch ? "blue" : ""].filter(Boolean) : [];
    const sig = want.join(",");
    if (!key || sig === keyLit) return;
    keyLit = sig;
    key.classList.toggle("lit", want.length > 0);
    for (const [id, row] of keyRow) row.classList.toggle("on", want.includes(id));
  }

  // Zoom bar: created and shown only when host declares `can.zoom`.
  const zoom = preview ? null : make("div", "thou-field-zoom");
  function buildZoomBar() {
    if (!zoom) return;
    zoom.replaceChildren();
    zoom.hidden = !cap.zoom;
    if (!cap.zoom) return;
    zoom.setAttribute("role", "group");
    zoom.setAttribute("aria-label", `Scope: ${levels.join(", ")}`);
    levels.forEach((name, i) => {
      const b = make("button", "thou-field-zoom-b", zoom);
      b.type = "button";
      b.textContent = name;
      b.addEventListener("click", (event) => {
        event.stopPropagation();
        setLevel(i);
        if (input) input.focus({ preventScroll: true });
      });
    });
    make("span", "thou-field-zoom-hint", zoom).textContent = "scroll to zoom";
    paintZoom();
  }
  buildZoomBar();

  // Persistent B6 coverage receipt + optional Read as text toggle.
  const receiptBar = preview ? null : make("div", "thou-field-receipt");
  const receiptBtn = preview ? null : make("button", "thou-field-receipt-btn", receiptBar);
  const receiptText = preview ? null : make("span", "thou-field-receipt-text", receiptBar);
  if (receiptBar && receiptBtn) {
    receiptBar.hidden = true;
    receiptBtn.type = "button";
    receiptBtn.textContent = "Read as text";
    receiptBtn.hidden = true;
    receiptBtn.addEventListener("click", (event) => {
      event.stopPropagation();
      if (handlers.onReadAsText) handlers.onReadAsText();
    });
  }

  if (input) {
    input.type = "text";
    input.spellcheck = false;
    input.autocomplete = "off";
    input.maxLength = REPLY_MAX_CHARS;
    syncInputMode();
  }
  function syncInputMode() {
    if (!input) return;
    const writable = cap.start || cap.tell;
    input.readOnly = !writable;
    const hint = cap.start
      ? "Start an agent on something…"
      : cap.tell
        ? `Write to ${hostName}…`
        : "Tab moves between marks · Enter opens one";
    input.placeholder = hint;
    input.setAttribute("aria-label", hint);
  }

  if (preview) el.setAttribute("aria-hidden", "true");
  const told = preview ? null : make("div", "thou-field-h");
  if (told) { told.setAttribute("role", "status"); told.setAttribute("aria-live", "polite"); }
  let toldText = "";
  function say(text) {
    if (!told || !text || text === toldText) return;
    toldText = text;
    told.textContent = text;
  }
  function spoken(n) {
    const words = fieldWords(n);
    const group = (model.groups || []).find((x) => x.id === n.group);
    return [words.short, n.title, group && group.name, words.where, n.next ? "do this first" : n.yours ? "your move" : "someone else's move", n.watch ? "you watch this" : ""].filter(Boolean).join(". ");
  }

  function remScale() {
    try { return (parseFloat(win.getComputedStyle(doc.documentElement).fontSize) || 16) / 16; } catch { return 1; }
  }
  function colours() {
    try {
      const css = win.getComputedStyle(el);
      for (const name of ["--paper", "--ink-strong", "--ink", "--ink2", "--ink3", "--font-sans", "--font-mono", "--rule"]) {
        const val = css.getPropertyValue(name);
        if (val) stage.style.setProperty(name, val);
      }
      ink = css.getPropertyValue("--ink-strong").trim() || "#000000";
      paper = css.getPropertyValue("--paper").trim() || "#ffffff";
      faint = css.getPropertyValue("--ink3").trim() || "#666666";
      mono = css.getPropertyValue("--font-mono").trim() || mono;
    } catch {}
    dark = /^#(?:0|1|2)/.test(paper) || paper === "black" || paper === "rgb(0, 0, 0)";
    blue = dark ? FIELD_BLUE.dark : FIELD_BLUE.light;
    stage.style.setProperty("--field-blue", blue);
  }

  const CR = () => Math.max(120, Math.min(W, H) / 2 - 58);
  const RX = () => CR() * 0.86;
  const RY = () => CR() * 0.86;
  const fieldBox = () => {
    const w = Math.min(440, W * 0.6, CR() * 1.15);
    const h = 44 * remScale();
    return { x: (W - w) / 2, y: H / 2 - h / 2, w, h };
  };
  const clearX = () => fieldBox().w / 2 + 56;
  const clearY = () => Math.min(140, H * 0.16);
  const inner = (t) => 1 / Math.sqrt(Math.pow(Math.cos(t) / clearX(), 2) + Math.pow(Math.sin(t) / clearY(), 2));
  const outer = () => CR() * 0.9;
  const radiusAt = (t, f) => { const a = inner(t) + 16, b = outer(); return a + (b - a) * f; };
  // Spatial band threshold only; it is never drawn.
  const BAND = 0.4;

  const edgeQ = (x, y) => Math.hypot((x - W / 2) / CR(), (y - H / 2) / CR());
  const edgeAt = (t) => ({ x: W / 2 + CR() * Math.cos(t), y: H / 2 + CR() * Math.sin(t) });
  const edgeNear = (x, y) => Math.abs(edgeQ(x, y) - 1) * CR() < 12;

  function layout() {
    dpr = win.devicePixelRatio || 1;
    W = stage.clientWidth || 800;
    H = stage.clientHeight || 600;
    canvas.width = Math.round(W * dpr);
    canvas.height = Math.round(H * dpr);
    if (g && g.setTransform) g.setTransform(dpr, 0, 0, dpr, 0, 0);
    const f = fieldBox();
    if (input) Object.assign(input.style, { left: `${f.x}px`, top: `${f.y}px`, width: `${f.w}px` });
    Object.assign(focusLine.style, { left: `${f.x}px`, bottom: `${H - f.y + 12}px`, width: `${f.w}px` });
    Object.assign(question.style, { left: `${f.x}px`, width: `${f.w}px`, bottom: `${H - f.y + 22}px` });
    Object.assign(actions.style, { left: `${f.x}px`, top: `${f.y + f.h + 18}px` });
    Object.assign(quiet.style, { left: `${f.x}px`, top: `${f.y + f.h + 18}px`, width: `${f.w}px` });
    const S = 26;
    needles = [];
    for (let y = S / 2; y < H; y += S) for (let x = S / 2; x < W; x += S) needles.push({ x, y, a: Math.atan2(H / 2 - y, W / 2 - x), v: 0 });
    for (const s of shapes.values()) place(s, false);
    relax();
    for (const s of shapes.values()) { s.x = s.tx; s.y = s.ty; }
    for (const a of arcs) a.k = a.tk;
    aim(true);
  }

  function slotsFor(visible) {
    const best = new Map();
    for (const n of visible) {
      const b = best.get(n.group) || { rank: n.rank ?? 0, watch: !!n.watch, n: 0 };
      b.n++;
      best.set(n.group, b);
    }
    const order = [...best.keys()].sort((x, y) => (best.get(y).watch - best.get(x).watch) || best.get(x).rank - best.get(y).rank);
    const weight = (id) => 1 + Math.sqrt(best.get(id).n);
    const total = order.reduce((sum, id) => sum + weight(id), 0) || 1;
    const next = new Map();
    let at = order.length ? -Math.PI / 2 - (weight(order[0]) / total) * Math.PI : 0;
    for (const id of order) {
      const w = (weight(id) / total) * Math.PI * 2;
      next.set(id, { theta: at + w / 2, width: w });
      at += w;
    }
    slots = next;
    const rows = new Map();
    for (const n of [...visible].sort((a, b) => (a.rank ?? 0) - (b.rank ?? 0))) {
      const k = `${n.group}|${n.yours ? 1 : 0}`;
      if (!rows.has(k)) rows.set(k, []);
      rows.get(k).push(n.id);
    }
    seat = new Map();
    for (const [k, ids] of rows) {
      const slot = next.get(k.slice(0, k.lastIndexOf("|")));
      if (!slot) continue;
      const per = Math.max(1, Math.floor((slot.width * 0.8 * outer() * 0.7) / 44));
      ids.forEach((id, i) => {
        const row = Math.floor(i / per), inRow = Math.min(per, ids.length - row * per), j = i - row * per;
        seat.set(id, { u: inRow > 1 ? j / (inRow - 1) - 0.5 : 0, row });
      });
    }
  }

  function place(s, snap) {
    const n = s.item;
    const slot = slots.get(n.group) || { theta: 0, width: 1 };
    const st = seat.get(n.id) || { u: 0, row: 0 };
    const t = slot.theta + st.u * slot.width * 0.78;
    const rank = n.rank ?? 0;
    const of = Math.max(1, (n.of ?? 1) - 1);
    const f = n.yours
      ? Math.min(BAND - 0.08, 0.06 + 0.13 * st.row)
      : Math.min(1, BAND + 0.16 + 0.2 * st.row + 0.12 * (rank / of));
    const r = radiusAt(t, f);
    s.tx = W / 2 + Math.cos(t) * r;
    s.ty = H / 2 + Math.sin(t) * r;
    s.tr = n.next ? 12 : n.wide ? 7 + 0.9 * Math.min(4, n.size || 1) : 9;
    if (snap) { s.x = s.tx; s.y = s.ty; }
  }

  function relax() {
    const list = [...shapes.values()].filter((s) => !s.gone);
    for (let k = 0; k < 30; k++) {
      for (let i = 0; i < list.length; i++) {
        for (let j = i + 1; j < list.length; j++) {
          const a = list[i], c = list[j];
          const dx = c.tx - a.tx, dy = c.ty - a.ty, d = Math.hypot(dx, dy) || 1;
          const min = a.tr + c.tr + (a.item.group === c.item.group ? 18 : 30);
          if (d < min) {
            const p = (min - d) / 2, ux = dx / d, uy = dy / d;
            a.tx -= ux * p; a.ty -= uy * p; c.tx += ux * p; c.ty += uy * p;
          }
        }
      }
      for (const s of list) {
        const ta = Math.atan2(s.ty - H / 2, s.tx - W / 2), rin = inner(ta) + 8, rr = Math.hypot(s.tx - W / 2, s.ty - H / 2);
        if (rr < rin) { s.tx = W / 2 + Math.cos(ta) * rin; s.ty = H / 2 + Math.sin(ta) * rin; }
        const q = edgeQ(s.tx, s.ty);
        if (q > 0.9) { s.tx = W / 2 + (s.tx - W / 2) * (0.9 / q); s.ty = H / 2 + (s.ty - H / 2) * (0.9 / q); }
        s.tx = Math.max(40, Math.min(W - 40, s.tx));
        s.ty = Math.max(40, Math.min(H - 40, s.ty));
      }
    }
  }

  function aim(snap) {
    const next = open ? null : [...shapes.values()].find((s) => !s.gone && s.item.next);
    const f = fieldBox();
    const target = next ? { x: next.ax ?? next.tx, y: next.ay ?? next.ty } : { x: f.x + (open ? f.w / 2 : 0), y: f.y + f.h / 2 };
    const cur = focal[1];
    if (snap) { focal = [{ ...target, t: 0 }, { ...target, t: 0 }]; return; }
    if (Math.hypot(cur.x - target.x, cur.y - target.y) < 2) return;
    focal = [cur, { ...target, t: nowMs() }];
  }

  function paintZoom() {
    if (!zoom || !cap.zoom) return;
    [...zoom.querySelectorAll("button")].forEach((b, i) => {
      b.classList.toggle("on", i === level);
      b.setAttribute("aria-pressed", String(i === level));
    });
  }

  function show() {
    if (!cap.zoom || !level) { setModel(base); return; }
    const keyName = levels[level].toLowerCase();
    const wide = flags.wide || {};
    const at = wide[keyName];
    const scopeName = levels[level] || "Scope";
    if (!at) {
      setModel({
        focus: `${scopeName} (host view)`,
        shapes: [],
        groups: [],
        orbits: base.orbits || [],
        wide: true,
        coverage: {
          checked: [],
          partial: [],
          missed: [],
          receipt: "Loading…",
        },
        quiet: wide.error || "Loading…",
        stale: null,
      });
      return;
    }
    const scopeReceipt = typeof at.coverage?.receipt === "string" ? at.coverage.receipt.trim() : "";
    if (!scopeReceipt) {
      // Fail closed: never draw a wide host level without its own coverage receipt.
      setModel({
        focus: `${scopeName} (host view)`,
        shapes: [],
        groups: [],
        orbits: [],
        wide: true,
        quiet: `${scopeName} view has no coverage receipt.`,
        coverage: {
          checked: [],
          partial: [],
          missed: [],
          receipt: `${scopeName} view has no coverage receipt.`,
        },
        stale: null,
      });
      return;
    }
    // Outer host scopes are live host views, not composed against personal aims/watches.
    const wideShapes = (at.shapes || []).map((item) => ({ ...item, watch: false, next: false, wide: true }));
    const wideGroups = (at.groups || []).map((group) => ({ ...group, watch: false }));
    setModel({
      focus: at.focus || `${scopeName} (host view)`,
      shapes: wideShapes,
      groups: wideGroups,
      orbits: at.orbits || base.orbits || [],
      wide: true,
      quiet: at.quiet || null,
      coverage: { ...(at.coverage || { checked: [], partial: [], missed: [] }), receipt: scopeReceipt },
      stale: null,
    });
  }

  function setLevel(i) {
    if (!cap.zoom) return;
    const to = Math.max(0, Math.min(levels.length - 1, i));
    if (to === level) return;
    zoomDir = to > level ? 1 : -1;
    zoomAt = nowMs();
    level = to;
    if (open) closeItem();
    setHover(null);
    pulses.push({ x: W / 2, y: H / 2, t: zoomAt, ink: faint, zoom: zoomDir });
    if (level && handlers.zoom) handlers.zoom(levels[level], level);
    show();
    zoomDir = 0;
    paintZoom();
    say(level ? `${levels[level]} view.` : "You: your own read.");
  }

  function setModel(next) {
    model = next || { focus: null, shapes: [], groups: [], orbits: [], coverage: null, quiet: null, stale: null };
    poke();
    const rawShapes = Array.isArray(model.shapes) ? model.shapes : [];
    const left = rawShapes.filter((n) => !aside.has(n.id));
    const isMissing = (n) => n.missing === true || n.kind === "gap";
    const limit = Number.isInteger(model.max) && model.max > 0 ? model.max : FIELD_MAX;
    // B6: brevity never cuts blind spots; missing marks never count toward the cap.
    const visible = model.wide
      ? left
      : [
          ...left.filter((n) => !isMissing(n)).slice(0, limit),
          ...left.filter((n) => isMissing(n)),
        ];
    // Strict B5 / Experiment 0011: never promote another mark into `next` when
    // the briefing's lead move is absent or set aside.
    const ids = new Set(visible.map((n) => n.id));
    slotsFor(visible);
    for (const s of shapes.values()) {
      if (!ids.has(s.item.id) && !s.gone) { s.gone = nowMs(); s.zoom = zoomDir; }
    }
    for (const n of visible) {
      let s = shapes.get(n.id);
      if (!s) {
        s = { item: n, x: 0, y: 0, r: 0, born: nowMs() };
        shapes.set(n.id, s);
        place(s, preview);
        if (!preview) {
          const theta = Math.atan2(s.ty - H / 2, s.tx - W / 2);
          const k = zoomDir < 0 ? 0.08 : 0.7;
          s.x = W / 2 + Math.cos(theta) * W * k;
          s.y = H / 2 + Math.sin(theta) * H * k;
        } else {
          s.r = s.tr;
        }
      } else {
        s.item = n; s.gone = 0; s.zoom = 0; place(s, false);
      }
    }
    relax();
    if (preview) for (const s of shapes.values()) { s.x = s.tx; s.y = s.ty; }

    const wanted = [...(model.orbits || [])];
    for (const l of launched) if (Date.now() - l.at < 30 * 60000) wanted.push(l);
    arcs = wanted.map((o, at) => {
      const prev = arcs.find((a) => a.id === o.id);
      const tk = 0.56 + 0.17 * (o.tier || 0) + (fieldHash(o.id) - 0.5) * 0.1;
      return {
        ...o,
        tk,
        k: prev ? prev.k : tk,
        ph: prev ? prev.ph : fieldHash(o.id) * Math.PI * 2 + at * 0.4,
        speed: o.preparing ? 0.16 : 0.05 + 0.012 * (2 - Math.min(o.tier || 0, 2)),
        span: o.preparing ? 0.9 : 0.34,
        born: prev ? prev.born : nowMs() - (preview ? 2000 : 0),
        ease: prev ? prev.ease : 1,
      };
    });

    if (open && !ids.has(open)) closeItem();
    focusLine.textContent = model.focus || "";
    if (staleLine) {
      staleLine.textContent = model.stale || "";
      staleLine.classList.toggle("on", !!model.stale && !model.wide);
    }
    if (receiptBar && receiptText && receiptBtn) {
      const baseReceipt = model.coverage?.receipt || "";
      const memPrefix = !model.wide && model.memory === "off"
        ? "Memory is off — aims and watches were not read. "
        : "";
      const text = `${memPrefix}${baseReceipt}`.trim();
      receiptText.textContent = text;
      receiptBtn.hidden = !handlers.onReadAsText;
      receiptBar.hidden = !text && !handlers.onReadAsText;
    }
    status();
    aim(preview);
  }

  function line(className, text) {
    const node = doc.createElement("div");
    node.className = className;
    node.textContent = text;
    return node;
  }

  function label(id, detail) {
    const keySig = `${id}${detail ? ":d" : ""}`;
    if (shown === keySig) return;
    shown = keySig;
    hover.replaceChildren();
    if (id === "edge") {
      const c = model.coverage;
      if (!c) return;
      hover.append(line("thou-field-l1", "Coverage"));
      if (c.checked?.length) hover.append(line("thou-field-l2", `Read ${joinNames(c.checked)}`));
      if (c.partial?.length) hover.append(line("thou-field-l2", `Partly ${joinNames(c.partial)}`));
      if (c.missed?.length) hover.append(line("thou-field-l2", `Not read ${joinNames(c.missed)}`));
      if (c.note) hover.append(line("thou-field-l2", c.note));
      return;
    }
    if (id.startsWith("work:")) {
      const a = arcs.find((x) => x.id === id);
      if (!a) return;
      hover.append(line("thou-field-l1", a.launch ? `${a.name} is on it` : a.title || "Work under way"));
      if (detail) {
        if (a.title) hover.append(line("thou-field-l2", clip(a.title, 110)));
        if (a.launch) hover.append(line("thou-field-l3", `Click to open in ${hostName}`));
      }
      return;
    }
    const s = shapes.get(id);
    if (!s) return;
    const words = fieldWords(s.item);
    hover.append(line("thou-field-l1", words.short || words.where || "Item"));
    if (!detail) return;
    if (words.title) hover.append(line("thou-field-l2", clip(words.title, 110)));
    if (words.where) hover.append(line("thou-field-l3", words.where));
  }

  function position(node, x, y, r) {
    const w = node.offsetWidth || 200, h = node.offsetHeight || 20, gap = r + 16, f = fieldBox();
    const sides = [
      { l: x + gap, t: y - 10, align: "left" },
      { l: x - gap - w, t: y - 10, align: "right" },
      { l: x - w / 2, t: y + gap - 4, align: "center" },
      { l: x - w / 2, t: y - gap - h + 4, align: "center" },
    ];
    let best = sides[0], bestCost = Infinity;
    for (const [i, c] of sides.entries()) {
      const R = { l: c.l - 8, r: c.l + w + 8, t: c.t - 8, b: c.t + h + 8 };
      let cost = i * 0.5;
      if (R.l < 8 || R.r > W - 8 || R.t < 8 || R.b > H - 8) cost += 100;
      if (R.r > f.x - 20 && R.l < f.x + f.w + 20 && R.b > f.y - 60 && R.t < f.y + f.h + 20) cost += 50;
      if (cost < bestCost) { bestCost = cost; best = c; }
    }
    node.style.left = `${Math.round(best.l)}px`;
    node.style.top = `${Math.round(best.t)}px`;
    node.style.textAlign = best.align;
  }

  function status() {
    const text = input && !input.readOnly ? input.value.trim() : "";
    let message = "";
    if (said && nowMs() - saidAt < (said.includes("\n") ? 60000 : 9000)) message = said;
    else if (!open && !text && model.quiet) message = model.quiet;
    quiet.textContent = message;
    quiet.classList.toggle("long", message.includes("\n"));
    const reply = !!said && message === said;
    quiet.classList.toggle("on", !!message && (!open || reply));
    focusLine.classList.toggle("on", !!model.focus && !open);
    if (!ahead || !where || !input) return;
    const intent = text
      ? fieldIntent(text, {
        agents: flags.agents || [],
        pick: flags.pick,
        loading: !!flags.agentsLoading,
        canStart: cap.start,
        canTell: cap.tell,
        hostName,
      })
      : null;
    const go = intent ? intent.go : "";
    ahead.textContent = go;
    ahead.classList.toggle("on", !!go);
    where.textContent = intent ? intent.says : "";
    where.classList.toggle("on", !!intent);
    const f = fieldBox();
    const w = go ? ahead.offsetWidth : 0;
    Object.assign(ahead.style, { left: `${f.x + f.w - w}px`, top: `${f.y}px` });
    Object.assign(where.style, { left: `${f.x}px`, top: `${f.y + f.h + 10}px`, width: `${f.w}px` });
    input.style.paddingRight = go ? `${w + 16}px` : "0";
    const below = intent ? where.offsetHeight + 22 : 18;
    actions.style.top = `${f.y + f.h + below}px`;
    quiet.style.top = `${f.y + f.h + below + (open && actions.childElementCount ? actions.offsetHeight + 12 : 0)}px`;
  }

  function makeBtn(markStyle, text, runFn, hint) {
    const b = doc.createElement("button");
    b.type = "button";
    b.className = markStyle === "first" ? "thou-field-act first" : "thou-field-act";
    b.append(doc.createTextNode(text));
    if (hint) b.append(Object.assign(doc.createElement("kbd"), { textContent: hint }));
    b.addEventListener("click", (event) => {
      event.stopPropagation();
      runFn(event);
      if (input) input.focus({ preventScroll: true });
    });
    return b;
  }

  function openLink(item) {
    const validUrl = safeSourceUrl(item.url, allowedSchemes, urlValidators);
    if (!validUrl) return null;
    const a = doc.createElement("a");
    a.className = "thou-field-act";
    a.href = validUrl;
    if (validUrl.startsWith("http:") || validUrl.startsWith("https:")) {
      a.target = "_blank";
      a.rel = "noopener noreferrer";
    }
    a.append(doc.createTextNode(item.open || `Open in ${item.where || hostName}`));
    a.addEventListener("click", (event) => {
      event.stopPropagation();
      if (handlers.openItem) handlers.openItem(item, event);
    });
    return a;
  }

  function openItem(id) {
    const s = shapes.get(id);
    if (!s) return;
    open = id;
    said = null;
    setHover(null);
    const n = s.item;
    const words = fieldWords(n);
    source.textContent = [words.short, words.where].filter(Boolean).join(" · ");
    body.textContent = n.title || "";
    const detailText = typeof n.detail?.why === "string" && n.detail.why.trim()
      ? n.detail.why.trim()
      : (typeof n.detail?.change === "string" ? n.detail.change.trim() : "");
    note.textContent = detailText;
    note.hidden = !detailText;
    question.classList.add("on");
    actions.replaceChildren();
    const actionableLead = !!n.next && !n.promoted && cap.act && typeof handlers.act === "function";
    if (actionableLead) {
      actions.append(
        makeBtn("first", "Done", () => mark("acted"), "⌘↩"),
        makeBtn("look", "Later", () => mark("deferred")),
        makeBtn("stuck", "Ignore", () => mark("dismissed")),
      );
    }
    const link = openLink(n);
    if (link) actions.append(link);
    if (!actionableLead) actions.append(makeBtn("none", n.wide ? "Hide" : "Set aside", () => setAside(n.id)));
    actions.classList.add("on");
    say(`Open: ${spoken(n)}. Esc closes it.`);
    if (input) input.focus({ preventScroll: true });
    status();
    aim();
  }

  function closeItem() {
    open = null;
    question.classList.remove("on");
    actions.classList.remove("on");
    status();
    aim();
  }

  function mark(verb) {
    const s = open && shapes.get(open);
    if (!s || !cap.act || !handlers.act || !s.item.next || s.item.promoted) return;
    if (flags.busy) { say("Busy for a moment. Try again when it finishes."); return; }
    const id = s.item.id;
    aside.add(id);
    absorb(s, false);
    setModel(model);
    Promise.resolve(handlers.act(s.item, verb)).then((ok) => {
      if (ok === false && aside.delete(id) && model) setModel(model);
    }, () => { if (aside.delete(id) && model) setModel(model); });
  }

  function setAside(id) {
    const s = shapes.get(id);
    if (!s) return;
    aside.add(id);
    absorb(s, true);
    setModel(model);
  }

  function absorb(s, away = false) {
    s.gone = nowMs();
    s.away = away;
    const f = fieldBox();
    if (!away) pulses.push({ x: f.x - 28, y: f.y + f.h / 2, t: nowMs(), ink: blue });
    closeItem();
  }

  function setHover(id) {
    hovered = id;
    canvas.style.cursor = id ? "pointer" : "";
    if (!id) { hover.classList.remove("on"); hover.style.opacity = "0"; shown = ""; }
  }

  const REACH_FIELD = 64;
  const NOTICE_FIELD = 190;
  function arcHead(a) {
    const cx = W / 2, cy = H / 2, rx = RX() * a.k, ry = RY() * a.k;
    return { x: cx + Math.cos(a.ph) * rx, y: cy + Math.sin(a.ph) * ry, t: a.ph, rx, ry, cx, cy, dir: 1, pace: 1 };
  }
  const ease = (x) => 1 - Math.pow(1 - Math.min(1, Math.max(0, x)), 3);
  const wrap = (x) => Math.atan2(Math.sin(x), Math.cos(x));

  function hit(x, y) {
    let best = null, bd = Infinity;
    for (const s of shapes.values()) {
      if (s.gone) continue;
      const d = Math.hypot(s.x - x, s.y - y);
      if (d < Math.max(s.r + 12, REACH_FIELD) && d < bd) { best = s.item.id; bd = d; }
    }
    if (best) return best;
    for (const a of arcs) { const p = arcHead(a); if (Math.hypot(p.x - x, p.y - y) < 28) return a.id; }
    if (model.coverage && edgeNear(x, y)) return "edge";
    return null;
  }

  const local = (event) => { const r = stage.getBoundingClientRect(); return { x: event.clientX - r.left, y: event.clientY - r.top }; };
  function onMove(event) { pointer = local(event); kbd = false; }
  function onLeave() { pointer = null; if (!kbd) setHover(null); }

  function setFull(on) {
    if (preview || !cap.fullscreen || on === full) return;
    full = on;
    stage.classList.toggle("thou-field-full", on);
    (on ? doc.body : el).appendChild(stage);
    pointer = null;
    setHover(null);
    layout();
    if (on && input) input.focus({ preventScroll: true });
  }

  const isToggleKey = (event) => cap.fullscreen && event.metaKey && event.altKey && !event.ctrlKey && (event.code === "KeyF" || event.key === "f" || event.key === "ƒ");
  function back() {
    if (open) closeItem();
    else if (input && !input.readOnly && input.value) { input.value = ""; status(); }
    else if (said) { said = null; status(); }
    else if (cap.zoom && level) setLevel(0);
    else if (cap.fullscreen && full) setFull(false);
  }

  function onWindowKey(event) {
    if (!el.isConnected) return;
    poke();
    if (isToggleKey(event)) {
      event.preventDefault();
      event.stopPropagation();
      setFull(!full);
      return;
    }
    if (event.key === "Escape" && !event.isComposing && (full || stage.contains(doc.activeElement))) {
      event.preventDefault();
      event.stopPropagation();
      back();
    }
  }

  function onClick(event) {
    const p = local(event);
    const id = hit(p.x, p.y);
    if (id && id.startsWith("work:")) openArc(id);
    else if (id && id !== "edge") openItem(id);
    else if (!id && open) closeItem();
    if (input) setTimeout(() => input.focus({ preventScroll: true }), 0);
  }

  function openArc(id) {
    const a = arcs.find((x) => x.id === id);
    if (!a || !a.launch || !handlers.openChat) return false;
    handlers.openChat(a.launch);
    return true;
  }

  function cycle(dir) {
    const marks = [...shapes.values()]
      .filter((s) => !s.gone)
      .sort((a, b) => Math.atan2(a.ty - H / 2, a.tx - W / 2) - Math.atan2(b.ty - H / 2, b.tx - W / 2))
      .map((s) => ({ id: s.item.id, words: spoken(s.item) }));
    const openableArcs = arcs.filter((a) => a.launch && handlers.openChat)
      .map((a) => ({ id: a.id, words: `${a.name} is on it: ${a.title}` }));
    const list = [...marks, ...openableArcs];
    if (!list.length) return false;
    const at = list.findIndex((x) => x.id === hovered);
    const pick = at < 0 ? (dir > 0 ? 0 : list.length - 1) : at + dir;
    if (pick < 0 || pick >= list.length) { kbd = false; setHover(null); return false; }
    kbd = true;
    setHover(list[pick].id);
    label(list[pick].id, true);
    say(`${pick + 1} of ${list.length}. ${list[pick].words}. Enter opens it.`);
    return true;
  }

  async function submitLine(typed) {
    const intent = fieldIntent(typed, {
      agents: flags.agents || [],
      pick: flags.pick,
      loading: !!flags.agentsLoading,
      canStart: cap.start,
      canTell: cap.tell,
      hostName,
    });
    if (!intent || intent.to === "none") return;
    if (intent.to === "agent") {
      if (!cap.start || !handlers.start) return;
      if (typeof handlers.checkRule !== "function") {
        said = "Cannot start: host did not supply a rules.md checkRule gate.";
        saidAt = nowMs();
        status();
        return;
      }
      let gate;
      try {
        gate = await handlers.checkRule("start", { agent: intent.agent, text: intent.send });
      } catch {
        gate = { allowed: false, reason: "Rule check failed; nothing was sent." };
      }
      if (gate === false || (gate && gate.allowed === false)) {
        said = (gate && gate.reason) || "Blocked by rules.md; nothing was sent.";
        saidAt = nowMs();
        status();
        return;
      }
      input.value = "";
      status();
      const f = fieldBox();
      pulses.push({ x: f.x + f.w / 2, y: f.y + f.h / 2, t: nowMs(), ink: blue });
      const result = await handlers.start(intent.send, intent.agent);
      if (result && result.sent) {
        launched.unshift({ id: `work:launch:${Date.now()}`, launch: result.target || null, title: intent.send, name: intent.agent.name, tier: 0, at: Date.now() });
        launched.length = Math.min(launched.length, 4);
        said = `Sent to ${intent.agent.name}.`;
        setModel(model);
      } else {
        if (!input.value) input.value = typed;
        said = (result && result.error) || "Nothing was sent.";
      }
      saidAt = nowMs();
      status();
      return;
    }
    if (intent.to === "tell" && cap.tell && handlers.tell && !flags.busy) {
      input.value = "";
      status();
      const f = fieldBox();
      pulses.push({ x: f.x + f.w / 2, y: f.y + f.h / 2, t: nowMs(), ink: blue });
      let ok = false;
      try { ok = await handlers.tell(intent.send); } catch { ok = false; }
      if (ok === false && !input.value) { input.value = typed; status(); }
    }
  }

  function onKey(event) {
    if (cap.zoom && (!input || !input.value) && !event.metaKey && !event.ctrlKey && !event.altKey
        && (event.key === "-" || event.key === "_" || event.key === "+" || event.key === "=")) {
      event.preventDefault();
      setLevel(level + (event.key === "-" || event.key === "_" ? 1 : -1));
      return;
    }
    if (event.key === "Tab" && !open && (!input || !input.value)) {
      if (cycle(event.shiftKey ? -1 : 1)) event.preventDefault();
      return;
    }
    if (event.key === "Enter" && !event.isComposing) {
      event.preventDefault();
      const text = input && !input.readOnly ? input.value.trim() : "";
      if (open) {
        const s = shapes.get(open);
        if (event.metaKey) {
          if (s && s.item.next && !s.item.promoted && cap.act) mark("acted");
        } else if (text && (cap.start || cap.tell)) {
          void submitLine(text);
        }
        return;
      }
      if (text && (cap.start || cap.tell)) { void submitLine(text); return; }
      if (hovered && hovered.startsWith("work:") && openArc(hovered)) return;
      const next = [...shapes.values()].find((s) => !s.gone && s.item.next);
      const id = hovered && shapes.has(hovered) ? hovered : next ? next.item.id : null;
      if (id) openItem(id);
    }
  }

  function onWheel(event) {
    if (!cap.zoom) return;
    const box = event.target && event.target.closest && event.target.closest(".thou-field-quiet.long");
    if (box && box.scrollHeight > box.clientHeight) return;
    event.preventDefault();
    const t = nowMs();
    if (t - wheelAt > 260) wheelSum = 0;
    wheelAt = t;
    wheelSum += event.deltaY * (event.ctrlKey ? 4 : 1);
    if (Math.abs(wheelSum) > 70 && t - zoomAt > 650) {
      setLevel(level + Math.sign(wheelSum));
      wheelSum = 0;
    }
  }

  function drawShape(s, now) {
    const n = s.item, r = Math.max(0.01, s.r * (s.g || 1));
    const dim = !!open && open !== n.id;
    const isOpen = open === n.id;
    const tone = n.watch ? blue : ink;
    const lit = n.yours || isOpen;
    g.globalAlpha = dim ? (n.watch ? 0.4 : 0.22) : s.away || s.zoom ? Math.max(0, 1 - (now - s.gone) / (s.zoom ? 550 : 400)) : 1;
    g.lineWidth = 1.5;
    g.strokeStyle = tone;
    g.fillStyle = tone;
    if (n.form === "ask") {
      g.beginPath();
      g.arc(s.x, s.y, r, 0, Math.PI * 2);
      if (lit) g.fill();
      else { g.fillStyle = paper; g.fill(); g.stroke(); }
    } else if (n.form === "look") {
      const q = r * 0.86;
      if (lit) g.fillRect(s.x - q, s.y - q, q * 2, q * 2);
      else { g.fillStyle = paper; g.fillRect(s.x - q, s.y - q, q * 2, q * 2); g.strokeRect(s.x - q, s.y - q, q * 2, q * 2); }
    } else if (n.form === "time") {
      const w = r * 1.5, h = r * 0.62;
      g.beginPath();
      if (g.roundRect) g.roundRect(s.x - w, s.y - h, w * 2, h * 2, h);
      else g.rect(s.x - w, s.y - h, w * 2, h * 2);
      if (lit) g.fill();
      else { g.fillStyle = paper; g.fill(); g.stroke(); }
    } else {
      const q = r * 1.25;
      g.beginPath();
      g.moveTo(s.x, s.y - q);
      g.lineTo(s.x + q * 0.95, s.y + q * 0.7);
      g.lineTo(s.x - q * 0.95, s.y + q * 0.7);
      g.closePath();
      if (lit) g.fill();
      else { g.fillStyle = paper; g.fill(); g.lineJoin = "miter"; g.stroke(); }
    }
    if (n.next && !open) {
      g.beginPath();
      g.arc(s.x, s.y, r + 6, 0, Math.PI * 2);
      g.lineWidth = 2;
      g.strokeStyle = tone;
      g.stroke();
    }
    if (hovered === n.id && !open) {
      const R = r + (n.next ? 11 : 7);
      g.beginPath();
      g.arc(s.x, s.y, R, 0, Math.PI * 2);
      g.lineWidth = 5;
      g.strokeStyle = paper;
      g.stroke();
      g.beginPath();
      g.arc(s.x, s.y, R, 0, Math.PI * 2);
      g.lineWidth = kbd ? 2 : 1.5;
      g.strokeStyle = ink;
      g.stroke();
    }
    g.globalAlpha = 1;
  }

  function frame(now) {
    if (gone) return;
    if (!preview) raf = doc.hidden ? 0 : nextFrame(frame);
    if (!W || !H || !g) return;
    if (!preview && now - poked > 1500 && now - drawn < (still ? 250 : 33)) return;
    drawn = now;
    const dt = preview ? 1 : Math.min(50, now - (last || now)) / 16.67;
    last = now;
    if (!preview && now - ticked > 1000) { ticked = now; status(); }
    const f = fieldBox();
    g.fillStyle = paper;
    g.fillRect(0, 0, W, H);

    const busy = !!(open || hovered || kbd || (input && !input.readOnly && input.value));
    drift += ((preview || still || busy ? 0 : 1) - drift) * (1 - Math.pow(1 - (busy ? 0.25 : 0.03), dt));
    const ms = dt * 16.67 * drift;
    swirl += ms * ((Math.PI * 2) / 14000);
    const live = [];
    for (const [id, s] of shapes) {
      if (s.gone && now - s.gone > 600) { shapes.delete(id); continue; }
      let tx = s.tx, ty = s.ty;
      if (!s.gone) {
        if (!s.item.yours) {
          const ph = fieldHash(s.item.id) * Math.PI * 2;
          const slot = slots.get(s.item.group) || { width: 1 };
          const a = Math.sin(swirl + ph) * Math.min(0.12, slot.width * 0.12), co = Math.cos(a), sn = Math.sin(a);
          const dx = tx - W / 2, dy = ty - H / 2;
          tx = W / 2 + dx * co - dy * sn;
          ty = H / 2 + dx * sn + dy * co;
        }
        s.ax = tx; s.ay = ty;
      }
      if (open === id) { tx = f.x - 30; ty = f.y + f.h / 2; }
      else if (s.gone && s.zoom) { const k = s.zoom > 0 ? 0.15 : 2.4; tx = W / 2 + (s.x - W / 2) * k; ty = H / 2 + (s.y - H / 2) * k; }
      else if (s.gone && !s.away) { tx = f.x - 28; ty = f.y + f.h / 2; }
      const k = still ? 1 : 1 - Math.pow(1 - 0.08, dt);
      if (!preview) { s.x += (tx - s.x) * k; s.y += (ty - s.y) * k; }
      const tr = s.gone ? 0 : open === id ? 9 : s.tr;
      if (!preview) s.r += (tr - s.r) * k;
      live.push(s);
    }

    const hulls = new Map();
    g.font = `12px ${mono}`;
    for (const s of live) {
      if (s.gone || open === s.item.id) continue;
      if (!hulls.has(s.item.group)) {
        const named = (model.groups || []).find((x) => x.id === s.item.group);
        const slot = slots.get(s.item.group) || { theta: 0, width: 0.5 };
        hulls.set(s.item.group, { id: s.item.group, watch: !!s.item.watch, name: clip(named ? named.name : "", 34), theta: slot.theta, width: slot.width });
      }
    }
    for (const h of hulls.values()) {
      const c = Math.cos(h.theta), sn = Math.sin(h.theta), R = CR() + 14;
      const room = c > 0.3 ? W - 16 - (W / 2 + c * R) : c < -0.3 ? W / 2 + c * R - 16 : W - 32;
      const tail = h.watch ? " · you watch this" : "";
      let name = h.name;
      h.label = name + tail;
      h.tw = g.measureText ? g.measureText(h.label).width : h.label.length * 7;
      while (h.tw > room && name.length > 6) {
        name = clip(name, name.length - 3);
        h.label = name + tail;
        h.tw = g.measureText ? g.measureText(h.label).width : h.label.length * 7;
      }
      h.lx = W / 2 + c * R - (c < -0.3 ? h.tw : c > 0.3 ? 0 : h.tw / 2);
      h.ly = H / 2 + sn * R + (sn > 0.3 ? 10 : sn < -0.3 ? 0 : 4);
      h.lx = Math.max(8, Math.min(W - h.tw - 8, h.lx));
      h.ly = Math.max(20, Math.min(H - 8, h.ly));
    }

    // Hover works on every mark at every scope (including zoomed-out company marks).
    let near = null, nd = Infinity;
    if (pointer && !open && !kbd) {
      for (const s of live) {
        if (s.gone) continue;
        const d = Math.hypot(s.x - pointer.x, s.y - pointer.y);
        if (d < nd) { nd = d; near = s; }
      }
    }
    let other = null;
    if (pointer && !open && !kbd && !(near && nd < REACH_FIELD)) {
      const id = hit(pointer.x, pointer.y);
      if (id && !shapes.has(id)) other = id;
    }
    if (!open && !kbd && !preview) {
      const id = other || (near && nd < Math.max(REACH_FIELD, near.r + 12) ? near.item.id : null);
      if (id !== hovered) setHover(id);
    }
    const prox = kbd ? 1 : near ? Math.max(0, Math.min(1, (NOTICE_FIELD - nd) / (NOTICE_FIELD - REACH_FIELD))) : 0;
    for (const s of live) {
      const want = s.gone ? 1 : (kbd ? hovered === s.item.id : s === near) && !open ? 1 + 0.32 * prox * prox : 1;
      s.g = (s.g || 1) + (want - (s.g || 1)) * (1 - Math.pow(1 - 0.18, dt));
    }
    const typing = !!(input && !input.readOnly && input.value);
    const labelled = preview || open || (typing && !kbd) ? null : hovered ? hovered : prox > 0 && near ? near.item.id : null;
    lightKey(open && shapes.get(open) ? shapes.get(open).item : labelled && shapes.has(labelled) && (labelled === hovered || prox > 0.5) ? shapes.get(labelled).item : null);
    if (labelled) {
      label(labelled, labelled === hovered);
      const ls = shapes.get(labelled);
      if (ls) position(hover, ls.x, ls.y, ls.r * (ls.g || 1));
      else if (labelled.startsWith("work:")) { const a = arcs.find((x) => x.id === labelled); if (a) { const p = arcHead(a); position(hover, p.x, p.y, 8); } }
      else if (labelled === "edge" && pointer) position(hover, pointer.x, pointer.y, 6);
      hover.style.opacity = String(labelled === hovered ? 1 : Math.min(1, prox * 1.6));
    } else if (hover.style.opacity !== "0") {
      hover.style.opacity = "0";
      shown = "";
    }

    const rects = [];
    const pad = 14;
    const box = stage.getBoundingClientRect();
    const add = (node, on) => {
      if (!node || !on) return;
      const r = node.getBoundingClientRect();
      if (r.width) rects.push({ l: r.left - box.left - pad, r: r.right - box.left + pad, t: r.top - box.top - pad, b: r.bottom - box.top + pad });
    };
    add(hover, +hover.style.opacity > 0.02);
    add(question, !!open);
    add(actions, !!open);
    if (ahead) add(ahead, ahead.classList.contains("on"));
    add(quiet, quiet.classList.contains("on"));
    if (where) add(where, where.classList.contains("on"));
    add(focusLine, focusLine.classList.contains("on"));
    rects.push({ l: f.x - 24, r: f.x + f.w + 24, t: f.y - 18, b: f.y + f.h + 18 });
    if (zoom) add(zoom, cap.zoom);
    if (key) add(key, true);
    if (receiptBar) add(receiptBar, !receiptBar.hidden);
    for (const h of hulls.values()) rects.push({ l: h.lx - 4, r: h.lx + h.tw + 4, t: h.ly - 12, b: h.ly + 4 });

    for (const a of arcs) {
      const reading = hovered === a.id;
      a.ease += ((reading ? 0 : 1) - a.ease) * (1 - Math.pow(1 - 0.2, dt));
      if (!preview && !still) a.ph += ((a.speed * dt * 16.67) / 1000) * a.ease;
      a.k += (a.tk - a.k) * (1 - Math.pow(1 - 0.02, dt));
    }
    const lanes = open ? [] : arcs.map((a) => {
      const head = arcHead(a);
      return { t: head.t, rx: head.rx, ry: head.ry, cx: head.cx, cy: head.cy, dir: head.dir, span: Math.max(0.02, a.span * head.pace * ease((now - a.born) / 1200)) };
    });

    const lead = open ? null : live.find((s) => !s.gone && s.item.next);
    if (lead && now - focal[1].t > 2500) { focal[0] = { x: lead.x, y: lead.y, t: 0 }; focal[1] = { x: lead.x, y: lead.y, t: focal[1].t }; }
    const [prev, cur] = focal;
    g.beginPath();
    for (const p of needles) {
      const d = Math.hypot(cur.x - p.x, cur.y - p.y);
      const F = still || now - cur.t > d / 1.6 ? cur : prev;
      let target = Math.atan2(F.y - p.y, F.x - p.x);
      let room = 1;
      for (const q of rects) {
        const dx = Math.max(q.l - p.x, 0, p.x - q.r), dy = Math.max(q.t - p.y, 0, p.y - q.b);
        const e = Math.hypot(dx, dy);
        if (e === 0) { room = 0; break; }
        if (e < 16) room = Math.min(room, e / 16);
      }
      if (room === 0) continue;
      let comb = 0, cx = 0, cy = 0;
      for (const ln of lanes) {
        const ex = (p.x - ln.cx) / ln.rx, ey = (p.y - ln.cy) / ln.ry, q = Math.hypot(ex, ey);
        const off = Math.abs(q - 1) * Math.min(ln.rx, ln.ry);
        if (off >= 72) continue;
        const t = Math.atan2(ey, ex);
        const back = (((ln.dir * (ln.t - t)) % (Math.PI * 2)) + Math.PI * 2) % (Math.PI * 2);
        if (back > ln.span + 0.05) continue;
        const along = 1 - back / (ln.span + 0.05);
        if (off < 15) comb = -1;
        const w = Math.pow(1 - (off - 15) / 57, 1.5) * along;
        if (w > comb) { comb = w; cx = -Math.sin(t) * ln.ry; cy = Math.cos(t) * ln.rx; }
      }
      if (comb < 0) continue;
      let sx = Math.cos(target), sy = Math.sin(target);
      if (pointer && !open) {
        const dc = Math.hypot(pointer.x - p.x, pointer.y - p.y);
        if (dc < 220 && dc > 4) { const w = Math.pow(1 - dc / 220, 2) * 2.2; sx += ((pointer.x - p.x) / dc) * w; sy += ((pointer.y - p.y) / dc) * w; }
      }
      let hidden = false;
      for (const s of live) {
        const dx = p.x - s.x, dy = p.y - s.y, ds = Math.hypot(dx, dy);
        const sr = s.r * (s.g || 1);
        if (ds < sr + 9) { hidden = true; break; }
        const w = Math.exp(-(ds - sr) / (sr * 1.6 + 10)) * 1.4;
        if (w > 0.02) { const ta = Math.atan2(dy, dx) + Math.PI / 2; sx += Math.cos(ta) * w; sy += Math.sin(ta) * w; }
      }
      if (hidden) continue;
      if (comb > 0) { const m = Math.hypot(cx, cy) || 1; sx += (cx / m) * comb * 8; sy += (cy / m) * comb * 8; }
      target = Math.atan2(sy, sx);
      if (preview || still) p.a = target;
      else {
        p.v += wrap(target - p.a) * 0.055 * dt;
        p.v *= Math.pow(0.86, dt);
        p.a += p.v * dt;
      }
      const L = (still ? 4.6 : 4.6 + 1.1 * Math.sin(now / 900 - d / 110)) * room;
      const c = Math.cos(p.a) * L, sn = Math.sin(p.a) * L;
      g.moveTo(p.x - c, p.y - sn);
      g.lineTo(p.x + c, p.y + sn);
    }
    g.globalAlpha = dark ? 0.35 : 0.45;
    g.strokeStyle = ink;
    g.lineWidth = 1;
    g.lineCap = "butt";
    g.stroke();
    g.globalAlpha = 1;

    // Theme labels + blue watched horizon arc at the outer rim.
    g.save();
    g.font = `12px ${mono}`;
    const words = (text, x, y) => {
      g.lineWidth = 4; g.lineJoin = "round"; g.strokeStyle = paper;
      if (g.strokeText) g.strokeText(text, x, y);
      if (g.fillText) g.fillText(text, x, y);
    };
    for (const h of hulls.values()) {
      const talking = labelled && shapes.has(labelled) && shapes.get(labelled).item.group === h.id;
      if (h.watch) {
        g.globalAlpha = open ? 0.45 : 0.9;
        g.strokeStyle = blue;
        g.lineWidth = 2.5;
        g.beginPath();
        g.arc(W / 2, H / 2, CR(), h.theta - h.width * 0.45, h.theta + h.width * 0.45);
        g.stroke();
      }
      g.globalAlpha = open ? 0.4 : 1;
      g.fillStyle = h.watch ? blue : talking ? ink : faint;
      words(h.label, h.lx, h.ly);
    }
    g.restore();

    // Outer coverage edge: solid for read, dotted for partial, open for unread.
    const c = model.coverage;
    if (c) {
      const sources = [
        ...(c.checked || []).map((n) => [n, "read"]),
        ...(c.partial || []).map((n) => [n, "part"]),
        ...(c.missed || []).map((n) => [n, "miss"]),
      ];
      const each = (Math.PI * 2) / Math.max(1, sources.length);
      const lit = hovered === "edge";
      g.save();
      g.globalAlpha = open ? 0.25 : lit ? 1 : 0.6;
      g.strokeStyle = faint;
      g.lineWidth = lit ? 1.4 : 1;
      sources.forEach(([, how], i) => {
        if (how === "miss") return;
        const t0 = -Math.PI / 2 + i * each + 0.06, t1 = t0 + each - 0.12;
        if (g.setLineDash) g.setLineDash(how === "part" ? [2, 5] : []);
        g.beginPath();
        for (let k = 0; k <= 48; k++) {
          const p = edgeAt(t0 + ((t1 - t0) * k) / 48);
          if (k) g.lineTo(p.x, p.y); else g.moveTo(p.x, p.y);
        }
        g.stroke();
      });
      g.restore();
    }

    for (const a of arcs) {
      const head = arcHead(a), rx = head.rx, ry = head.ry;
      const growAmt = ease((now - a.born) / 1200);
      const span = a.span * growAmt * head.pace;
      const N = 32;
      for (let i = 0; i < N; i++) {
        const t0 = head.t - head.dir * span * (i / N), t1 = head.t - head.dir * span * ((i + 1) / N);
        g.beginPath();
        g.moveTo(head.cx + Math.cos(t0) * rx, head.cy + Math.sin(t0) * ry);
        g.lineTo(head.cx + Math.cos(t1) * rx, head.cy + Math.sin(t1) * ry);
        g.globalAlpha = (open ? 0.25 : 1) * (1 - i / N);
        g.lineWidth = hovered === a.id ? 2 : 1.3;
        g.strokeStyle = ink;
        g.stroke();
      }
      g.globalAlpha = open ? 0.25 : 1;
      g.beginPath();
      g.arc(head.x, head.y, (hovered === a.id ? 4 : 3) * growAmt, 0, Math.PI * 2);
      g.fillStyle = a.watch || a.launch ? blue : ink;
      g.fill();
      g.globalAlpha = 1;
    }

    pulses = still ? [] : pulses.filter((p) => now - p.t < 1400);
    for (const p of pulses) {
      const u = (now - p.t) / 1400;
      g.beginPath();
      const R = Math.hypot(W, H) * 0.5;
      g.arc(p.x, p.y, p.zoom > 0 ? 8 + (1 - ease(u)) * R : p.zoom < 0 ? 8 + ease(u) * R : 8 + ease(u) * 90, 0, Math.PI * 2);
      g.lineWidth = 1.4 * (1 - u);
      g.strokeStyle = p.ink;
      g.stroke();
    }

    for (const s of live) drawShape(s, now);
    if (!live.some((s) => !s.gone) && !open) {
      g.beginPath();
      g.arc(f.x - 30, f.y + f.h / 2, 4, 0, Math.PI * 2);
      g.fillStyle = blue;
      g.fill();
    }
  }

  const sizer = typeof win.ResizeObserver === "function"
    ? new win.ResizeObserver(() => { layout(); poke(); if (preview) frame(nowMs()); })
    : null;
  if (sizer) sizer.observe(stage);
  const onShown = () => { if (!doc.hidden && !raf && !gone && !preview) { poke(); last = 0; raf = nextFrame(frame); } };

  if (!preview) {
    for (const type of ["pointermove", "pointerdown", "pointerleave", "keydown", "input", "wheel", "focusin", "focusout"]) {
      stage.addEventListener(type, poke, { capture: true, passive: true });
    }
    doc.addEventListener("visibilitychange", onShown);
    canvas.addEventListener("pointermove", onMove);
    canvas.addEventListener("pointerleave", onLeave);
    canvas.addEventListener("click", onClick);
    stage.addEventListener("wheel", onWheel, { passive: false });
    if (grow) grow.addEventListener("click", () => setFull(true));
    if (exit) exit.addEventListener("click", () => setFull(false));
    if (input) {
      input.addEventListener("keydown", onKey);
      input.addEventListener("input", () => status());
    }
    win.addEventListener("keydown", onWindowKey, true);
  }

  let themer = null;
  if (!preview && typeof win.MutationObserver === "function") {
    themer = new win.MutationObserver(() => { colours(); poke(); });
    themer.observe(doc.documentElement, { attributes: true, attributeFilter: ["class", "data-color-mode", "data-theme", "style"] });
    if (doc.body) themer.observe(doc.body, { attributes: true, attributeFilter: ["class", "data-color-mode", "data-theme"] });
  }

  colours();
  layout();
  if (!preview) raf = nextFrame(frame);

  return {
    update(next, nextHandlers, nextFlags) {
      poke();
      handlers = nextHandlers || {};
      flags = nextFlags || {};
      if (flags.can) {
        cap = validateCapabilities(flags.can);
        levels = cap.zoom && Array.isArray(flags.levels) && flags.levels.length >= 2 ? [...flags.levels] : ["You"];
        if (!cap.zoom) level = 0;
        if (grow && exit) { grow.hidden = !cap.fullscreen; exit.hidden = !cap.fullscreen; }
        buildZoomBar();
        syncInputMode();
      }
      if (Array.isArray(flags.allowedSchemes) && flags.allowedSchemes.length) {
        allowedSchemes = [...flags.allowedSchemes];
      }
      if (flags.urlValidators && typeof flags.urlValidators === "object") {
        urlValidators = { ...flags.urlValidators };
      }
      if (flags.run !== run) { run = flags.run; aside.clear(); }
      colours();
      base = next;
      if (cap.zoom && level && handlers.zoom) handlers.zoom(levels[level], level);
      show();
      paintZoom();
      if (preview) frame(nowMs());
    },
    renderOnce() { frame(nowMs()); },
    openItem(id) { openItem(id); },
    closeItem() { closeItem(); },
    hoverItem(id) { setHover(id); if (id) label(id, true); },
    focus() { if (input) input.focus({ preventScroll: true }); },
    zoom(i) { return i === undefined ? level : setLevel(i); },
    shapes() { return [...shapes.values()].filter((s) => !s.gone).map((s) => ({ id: s.item.id, x: s.x, y: s.y, next: !!s.item.next, watch: !!s.item.watch, form: s.item.form, yours: !!s.item.yours })); },
    orbits() { return arcs.map((a) => { const head = arcHead(a); return { id: a.id, x: head.x, y: head.y }; }); },
    destroy() {
      gone = true;
      if (win.cancelAnimationFrame) win.cancelAnimationFrame(raf);
      doc.removeEventListener("visibilitychange", onShown);
      win.removeEventListener("keydown", onWindowKey, true);
      if (sizer) sizer.disconnect();
      if (themer) themer.disconnect();
      stage.remove();
      el.replaceChildren();
    },
  };
}
