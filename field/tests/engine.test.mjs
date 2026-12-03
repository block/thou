import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { frameFromBriefing, validateBriefing } from "../adapter.js";
import * as engineMod from "../engine.js";
const { fieldIntent, mountField } = engineMod;

const here = dirname(fileURLToPath(import.meta.url));
const rawBundle = JSON.parse(readFileSync(join(here, "../fixtures/briefing.json"), "utf8"));
const fixture = validateBriefing(rawBundle.briefing, {
  requestId: rawBundle.requestId,
  now: Date.parse(rawBundle.now),
  memory: rawBundle.memory,
  contextEntries: rawBundle.contextEntries,
  sourceEvidence: rawBundle.sourceEvidence,
  sourceCoverage: rawBundle.sourceCoverage,
  allowedSchemes: ["https:", "http:"],
});

function createMockDom() {
  const listeners = new Map();
  class ClassList {
    constructor(el) { this.el = el; this.set = new Set(); }
    add(...names) { for (const n of names) if (n) this.set.add(n); this._sync(); }
    remove(...names) { for (const n of names) this.set.delete(n); this._sync(); }
    toggle(n, force) {
      const on = force === undefined ? !this.set.has(n) : !!force;
      if (on) this.set.add(n); else this.set.delete(n);
      this._sync();
      return on;
    }
    contains(n) { return this.set.has(n); }
    _sync() { this.el._className = [...this.set].join(" "); }
  }
  class Node {
    constructor(tag, doc) {
      this.tagName = tag;
      this.ownerDocument = doc;
      this.children = [];
      this.parentNode = null;
      this.style = { setProperty(k, v) { this[k] = v; } };
      this.attrs = new Map();
      this.listeners = new Map();
      this.classList = new ClassList(this);
      this.hidden = false;
      this.readOnly = false;
      this.value = "";
      this.placeholder = "";
      this.href = "";
      this.clientWidth = 1000;
      this.clientHeight = 800;
      this.offsetWidth = 120;
      this.offsetHeight = 24;
      this._text = "";
      this.isConnected = true;
    }
    get className() { return this._className || ""; }
    set className(v) {
      this.classList.set = new Set(String(v || "").split(/\s+/).filter(Boolean));
      this._className = String(v || "");
    }
    get textContent() {
      if (this.children.length) return this.children.map((c) => c.textContent).join("");
      return this._text;
    }
    set textContent(v) {
      this.children = [];
      this._text = String(v ?? "");
    }
    get childElementCount() { return this.children.filter((c) => c.tagName !== "#text").length; }
    appendChild(child) {
      if (child.parentNode) child.parentNode.removeChild(child);
      child.parentNode = this;
      this.children.push(child);
      return child;
    }
    removeChild(child) {
      const i = this.children.indexOf(child);
      if (i >= 0) this.children.splice(i, 1);
      child.parentNode = null;
    }
    remove() { if (this.parentNode) this.parentNode.removeChild(this); }
    append(...items) {
      for (const item of items) {
        this.appendChild(typeof item === "string" ? this.ownerDocument.createTextNode(item) : item);
      }
    }
    replaceChildren(...items) { this.children = []; this.append(...items); }
    setAttribute(k, v) { this.attrs.set(k, String(v)); }
    getAttribute(k) { return this.attrs.get(k) ?? null; }
    addEventListener(type, fn) {
      if (!this.listeners.has(type)) this.listeners.set(type, []);
      this.listeners.get(type).push(fn);
    }
    removeEventListener(type, fn) {
      const list = this.listeners.get(type);
      if (list) this.listeners.set(type, list.filter((f) => f !== fn));
    }
    dispatch(type, event = {}) {
      const e = { stopPropagation() {}, preventDefault() {}, target: this, ...event };
      for (const fn of this.listeners.get(type) || []) fn(e);
      return e;
    }
    focus() { this.ownerDocument.activeElement = this; }
    contains(node) {
      if (node === this) return true;
      return this.children.some((c) => c.contains(node));
    }
    getBoundingClientRect() { return { left: 0, top: 0, right: this.offsetWidth, bottom: this.offsetHeight, width: this.offsetWidth, height: this.offsetHeight }; }
    querySelectorAll(sel) {
      const out = [];
      const match = (n) => {
        if (sel.startsWith(".")) return n.classList.contains(sel.slice(1));
        return n.tagName.toLowerCase() === sel.toLowerCase();
      };
      const walk = (n) => {
        for (const c of n.children) {
          if (match(c)) out.push(c);
          walk(c);
        }
      };
      walk(this);
      return out;
    }
    querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
  }

  const canvasLog = { dashes: [], texts: [] };
  const mockCtx = {
    setTransform() {},
    fillRect() {},
    strokeRect() {},
    beginPath() {},
    closePath() {},
    moveTo() {},
    lineTo() {},
    arc() {},
    rect() {},
    roundRect() {},
    fill() {},
    stroke() {},
    save() {},
    restore() {},
    measureText(t) { return { width: String(t).length * 7 }; },
    setLineDash(d) { canvasLog.dashes.push([...d]); },
    fillText(t) { canvasLog.texts.push(String(t)); },
    strokeText() {},
  };

  const win = {
    devicePixelRatio: 1,
    performance: { now: () => 1000 },
    getComputedStyle() { return { getPropertyValue: () => "" }; },
    addEventListener(type, fn) {
      if (!listeners.has(type)) listeners.set(type, []);
      listeners.get(type).push(fn);
    },
    removeEventListener(type, fn) {
      const list = listeners.get(type);
      if (list) listeners.set(type, list.filter((f) => f !== fn));
    },
  };
  const doc = {
    defaultView: win,
    hidden: false,
    activeElement: null,
    documentElement: null,
    body: null,
    createElement(tag) {
      const n = new Node(tag, doc);
      if (tag === "canvas") n.getContext = () => mockCtx;
      return n;
    },
    createElementNS(_ns, tag) { return new Node(tag, doc); },
    createTextNode(text) { const n = new Node("#text", doc); n._text = String(text); return n; },
    addEventListener() {},
    removeEventListener() {},
  };
  doc.documentElement = new Node("html", doc);
  doc.body = new Node("body", doc);
  const root = doc.createElement("div");
  doc.body.appendChild(root);
  return { doc, win, root, canvasLog };
}

test("engine source never uses innerHTML, does not export FIELD_LEVELS, and draws no inner dashed circle", () => {
  const src = readFileSync(join(here, "../engine.js"), "utf8");
  assert.equal(src.includes("innerHTML"), false, "engine.js must not use innerHTML");
  assert.equal("FIELD_LEVELS" in engineMod, false, "levels must come only from the host, not engine exports");

  const { root, canvasLog } = createMockDom();
  const field = mountField(root, { preview: true });
  field.update(frameFromBriefing(fixture), {}, {});
  field.renderOnce();

  // No dashed band line ([2, 6]) and no floating "your move" text on canvas.
  assert.equal(canvasLog.dashes.some((d) => d[0] === 2 && d[1] === 6), false);
  assert.equal(canvasLog.texts.includes("your move"), false);
  // Key glyphs have no dashed circle either.
  const keySvgs = root.querySelectorAll("circle");
  assert.equal(keySvgs.some((c) => c.getAttribute("stroke-dasharray")), false);
  field.destroy();
});

test("capability gating: zoom is off by default, and enabled zoom supports hover on company marks", () => {
  const { root } = createMockDom();
  const field = mountField(root, { can: { zoom: false } });
  field.update(frameFromBriefing(fixture), {}, { can: { zoom: false } });

  const zoomBar = root.querySelector(".thou-field-zoom");
  assert.equal(zoomBar.hidden, true);
  field.zoom(2);
  assert.equal(field.zoom(), 0, "zoom() stays at 0 when can.zoom is false");

  let requestedScope = null;
  const companyFrame = {
    focus: "Company (host view)",
    shapes: [{
      id: "wide:ch1:agent1", kind: "agent", form: "look", verb: "Working", who: "Scout",
      title: "Drafting release checklist in #launch", where: "#launch", age: "5m",
      url: "https://example.test/c/launch/1", group: "source:#launch", watch: true,
      yours: false, next: true, wide: true, rank: 0, of: 1,
    }],
    groups: [{ id: "source:#launch", name: "#launch", watch: true }],
    orbits: [],
    coverage: { checked: ["open channels"], partial: [], missed: [], receipt: "Host open view (Company): open channels only, 1 read, none closed." },
  };
  field.update(
    frameFromBriefing(fixture),
    { zoom: (name) => { requestedScope = name; } },
    { can: { zoom: true }, levels: ["You", "Team", "Org", "Company"], wide: { company: companyFrame } },
  );
  assert.equal(zoomBar.hidden, false);
  field.zoom(3);
  assert.equal(field.zoom(), 3);
  assert.equal(requestedScope, "Company");

  // Outer scopes strip watch/next (only You is composed against aims) and show scope receipt.
  assert.equal(field.shapes().every((s) => s.watch === false && s.next === false), true);
  assert.match(root.querySelector(".thou-field-receipt").textContent, /Host open view \(Company\): open channels only/);

  // Hovering a company mark populates the hover label with who, title, and where.
  field.hoverItem("wide:ch1:agent1");
  const hoverNode = root.querySelector(".thou-field-label");
  assert.match(hoverNode.textContent, /Working · Scout/);
  assert.match(hoverNode.textContent, /Drafting release checklist/);
  assert.match(hoverNode.textContent, /#launch · 5m/);

  // Fail closed: zooming to a wide level whose coverage is null (no receipt) draws zero shapes.
  const noReceiptTeam = {
    focus: "Team (host view)",
    shapes: [{ id: "wide:team1", kind: "review", form: "look", title: "Should not draw", where: "#team", group: "source:#team", yours: false, next: false }],
    groups: [{ id: "source:#team", name: "#team" }],
    orbits: [],
    coverage: null,
  };
  field.update(
    frameFromBriefing(fixture),
    {},
    { can: { zoom: true }, levels: ["You", "Team", "Org", "Company"], wide: { team: noReceiptTeam, company: companyFrame } },
  );
  field.zoom(1);
  assert.equal(field.shapes().length, 0, "wide level without a coverage receipt must fail closed and draw zero shapes");
  assert.equal(root.querySelector(".thou-field-receipt-text").textContent, "Team view has no coverage receipt.");

  // Loading wide level uses plain "Loading…" with no host-specific product phrasing.
  field.zoom(2);
  assert.equal(field.shapes().length, 0);
  assert.equal(root.querySelector(".thou-field-receipt-text").textContent, "Loading…");
  field.destroy();
});

test("B6 in engine: missing shapes survive the 5-mark cap and unlinked blind spots open as text without a link", () => {
  const { root } = createMockDom();
  const field = mountField(root, { can: { act: true } });
  const shapes = [
    ...[1, 2, 3, 4, 5].map((n) => ({
      id: `y${n}`, kind: "review", form: "look", title: `Yours ${n}`, where: "Tracker",
      url: `https://example.test/y${n}`, group: "source:Tracker", yours: true, next: n === 1, missing: false,
    })),
    {
      id: "gap-calendar", kind: "gap", form: "stuck", title: "Calendar was not read", where: "Calendar",
      url: null, open: null, group: "source:Calendar", yours: false, next: false, missing: true,
      detail: { why: "Calendar connector was unavailable." },
    },
  ];
  field.update({
    focus: null,
    shapes,
    groups: [{ id: "source:Tracker", name: "Tracker" }, { id: "source:Calendar", name: "Calendar" }],
    orbits: [],
    coverage: { checked: ["Tracker"], partial: [], missed: ["Calendar"], receipt: "Read: Tracker. Not read: Calendar." },
  });
  assert.equal(field.shapes().length, 6, "missing shape must not be sliced off by FIELD_MAX");
  assert.equal(field.shapes().some((s) => s.id === "gap-calendar"), true);

  field.openItem("gap-calendar");
  assert.equal(root.querySelector(".thou-field-body").textContent, "Calendar was not read");
  assert.equal(root.querySelector(".thou-field-note").textContent, "Calendar connector was unavailable.");
  assert.equal(root.querySelector(".thou-field-actions").querySelectorAll("a").length, 0, "unlinked blind spot must not render a link");
  field.destroy();
});

test("openItem exposes classic host link, invokes openItem handler, and blocks unsafe URLs", () => {
  const { root } = createMockDom();
  let opened = null;
  const field = mountField(root, { can: { act: true }, allowedSchemes: ["https:", "custom:"] });
  const frame = frameFromBriefing(fixture);
  field.update(frame, { openItem: (item) => { opened = item.url; }, act: () => true }, { can: { act: true } });

  field.openItem("pull-beta-cut");
  const actions = root.querySelector(".thou-field-actions");
  const links = actions.querySelectorAll("a");
  assert.equal(links.length, 1);
  assert.equal(links[0].href, "https://example.test/chat/sync-beta-cut");
  links[0].dispatch("click");
  assert.equal(opened, "https://example.test/chat/sync-beta-cut");

  // Unsafe URL in a raw frame is never rendered as a link.
  field.update({
    focus: null,
    shapes: [{ id: "u1", kind: "reply", form: "ask", title: "Bad", where: "X", url: "javascript:alert(1)", group: "g", yours: true, next: false }],
    groups: [{ id: "g", name: "X" }],
    orbits: [],
    coverage: null,
  }, {}, { can: { act: false } });
  field.openItem("u1");
  assert.equal(root.querySelector(".thou-field-actions").querySelectorAll("a").length, 0);
  field.destroy();
});

test("B6 receipt + H1.5 memory-off notice stay visible and fieldIntent requires explicit agent + checkRule", async () => {
  const { root } = createMockDom();
  let textOpened = false;
  let startCalled = false;
  const field = mountField(root, { can: { start: true }, hostName: "Host" });
  const baseFrame = frameFromBriefing(fixture);
  field.update(
    { ...baseFrame, memory: "off" },
    {
      onReadAsText: () => { textOpened = true; },
      checkRule: () => ({ allowed: false, reason: "Blocked by rules.md stop rule." }),
      start: () => { startCalled = true; return { sent: true }; },
    },
    { can: { start: true }, agents: [{ id: "a1", name: "Scout" }, { id: "a2", name: "Pixel" }] },
  );

  const receipt = root.querySelector(".thou-field-receipt");
  assert.equal(receipt.hidden, false);
  assert.match(receipt.textContent, /Memory is off — aims and watches were not read\./);
  assert.match(receipt.textContent, /Calendar \(unavailable/);
  root.querySelector(".thou-field-receipt-btn").dispatch("click");
  assert.equal(textOpened, true);

  const agents = [{ id: "a1", name: "Scout" }, { id: "a2", name: "Pixel" }];
  // Never auto-selects agents[0] when user did not name @agent or select a pick.
  const implicit = fieldIntent("write the recap", { agents, canStart: true, hostName: "Host" });
  assert.equal(implicit.to, "none");
  assert.match(implicit.says, /@agent/);

  const withStart = fieldIntent("@scout write the recap", { agents, canStart: true, hostName: "Host" });
  assert.equal(withStart.to, "agent");
  assert.equal(withStart.agent.name, "Scout");
  assert.equal(withStart.go, "↩ start Scout");

  // Pressing Enter on visible @scout text invokes checkRule and blocks start when denied (H8.2/H8.7).
  const input = root.querySelector(".thou-field-input");
  input.value = "@scout write the recap";
  input.dispatch("keydown", { key: "Enter" });
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(startCalled, false);

  // Missing checkRule also fails closed and never invokes start unchecked.
  field.update(
    baseFrame,
    { start: () => { startCalled = true; return { sent: true }; } },
    { can: { start: true }, agents },
  );
  input.value = "@scout write the recap";
  input.dispatch("keydown", { key: "Enter" });
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(startCalled, false);

  const withoutStart = fieldIntent("@scout write the recap", { agents, canStart: false, canTell: false });
  assert.equal(withoutStart.to, "none");
  field.destroy();
});
