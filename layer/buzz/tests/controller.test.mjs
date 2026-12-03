// Synthetic session/native fixtures only: no real stores, network, or providers.
// Run: node --test layer/buzz/tests/controller.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { createController } from "../controller.js";
import { projectBriefing } from "../briefing.js";

const NOW = Date.UTC(2026, 11, 1, 12);
const VIEWER = "a".repeat(64);
const AGENT = "b".repeat(64);
const AUTHOR = "c".repeat(64);
const OTHER = "d".repeat(64);
const DM = "12345678-1234-1234-1234-123456789abc";
const SOURCE_CHANNEL = "87654321-4321-4321-4321-abcdef123456";
const ROOT = "/synthetic/thou-store";
const clone = (value) => JSON.parse(JSON.stringify(value));
const flush = () => new Promise((resolve) => setImmediate(resolve));
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
function deferred() {
  let resolve, reject;
  const promise = new Promise((a, b) => { resolve = a; reject = b; });
  return { promise, resolve, reject };
}
function emitter() {
  const listeners = new Set();
  return { listeners, subscribe(fn) { listeners.add(fn); return () => listeners.delete(fn); },
    emit() { for (const fn of [...listeners]) fn(); } };
}
function event(n = 1, overrides = {}) {
  return { kind: 9, id: n.toString(16).padStart(64, "0"), pubkey: AUTHOR,
    tags: [["h", SOURCE_CHANNEL], ["p", VIEWER]], created_at: Math.floor(NOW / 1000) - n,
    content: `SOURCE_HEADER_${n}\nBODY_MUST_NOT_BE_READ_${n}`, ...overrides };
}
function fixture(t, options = {}) {
  const f = {
    clock: NOW, serial: 0, memory: "on", revision: "revision-1", token: "token-1", events: [event()],
    entries: [{ id: "person:me.md", path: "me.md", kind: "person", text: "PERSONAL_CONTEXT_CANARY\r\n" },
      { id: "watch:one", path: "watches.md", kind: "watch", text: "- WATCH_CONTEXT_CANARY\r\n" }],
    proposals: [{ id: "20261201T120000Z-ab12", target: "me.md", body: "EXACT_PROPOSAL_CANARY\r\n" }],
    nativeCalls: [], reads: [], opens: [], sends: [], outbox: [], tools: new Map(), removed: [],
    agent: { pubkey: AGENT, key: `${AGENT}@synthetic.example.test`, owner: VIEWER, relay: "https://synthetic.example.test" },
    nativeHook: null, readHook: null, openHook: null, sendHook: null,
  };
  const choices = { ...emitter(), selectable: [{ pubkey: AGENT, managed: true, managedName: "Fictional managed agent" },
    { pubkey: OTHER, managed: false, name: "Unmanaged agent" }, { pubkey: VIEWER, managed: true }],
    snapshot() { return { selectable: this.selectable }; } };
  const channelEvents = emitter();
  f.channelRows = new Map([[SOURCE_CHANNEL, { id: SOURCE_CHANNEL, name: "Source channel", visibility: "private",
    private: true, channelType: "stream", members: [VIEWER, AUTHOR], viewerRole: "member" }]]);
  f.channels = { get: (id) => f.channelRows.get(id), list: () => ({ status: "ready", channels: [...f.channelRows.values()] }),
    subscribeList: channelEvents.subscribe, emit: channelEvents.emit, listeners: channelEvents.listeners };
  const session = {
    viewer: VIEWER, agentChoices: choices, channels: f.channels,
    async read(filters) { f.reads.push(clone(filters)); return f.readHook ? f.readHook(filters) : clone(f.events); },
    directMessages: { async open(pubkeys, signal) {
      f.opens.push({ pubkeys: [...pubkeys], signal });
      return f.openHook ? f.openHook(pubkeys, signal) : DM;
    }, delivered() { assert.fail("directMessages.delivered is side-effectful and forbidden"); } },
    messages: { send(channel, text, pubkeys) {
      f.sends.push({ channel, text, pubkeys: [...pubkeys] });
      const id = (9000 + f.sends.length).toString(16).padStart(64, "0");
      f.outbox.push({ id, delivery: "sending", channel, text });
      const value = f.sendHook?.(channel, text, pubkeys);
      return value === undefined ? id : value;
    }, retry() { assert.fail("No outbox retry is allowed"); } },
  };
  f.relayState = { status: "ready", session, origin: "https://synthetic.example.test", scope: "scope-1", generation: 1 };
  f.session = session;
  f.choices = choices;
  f.relay = { ...emitter(), snapshot: () => f.relayState };
  f.nativeData = (op, payload) => {
    if (["start", "policy", "decide"].includes(op)) {
      if (op === "policy") f.memory = payload.state;
      if (op === "start") f.memory = "on";
      f.revision += "-changed";
      f.token += "-changed";
    }
    const data = { root: payload.root ?? ROOT, memory: f.memory, revision: f.revision, notices: [] };
    if (op === "context") Object.assign(data, { context_token: f.token, entries: f.memory === "on" ? clone(f.entries) : [] });
    if (op === "pending") Object.assign(data, { proposals: f.memory === "on" ? clone(f.proposals) : [], invalid: [] });
    if (["start", "policy", "decide"].includes(op)) Object.assign(data, { journal: [] });
    if (op === "decide") Object.assign(data, { status: payload.decision === "accept" ? "accepted" : "refused", applied: payload.decision === "accept" ? "added" : null });
    return data;
  };
  f.envelope = (op, payload = { root: ROOT }) => JSON.stringify({ ok: true, data: f.nativeData(op, payload) });
  f.ctx = {
    relay: f.relay,
    host: { async runCommand(name, input) {
      assert.match(name, /^thou-(status|context|pending|decide|start|policy)$/);
      assert.equal(typeof input, "string");
      const op = name.slice(5), payload = JSON.parse(input);
      f.nativeCalls.push({ op, payload });
      if (f.nativeHook) {
        const result = await f.nativeHook(op, payload);
        if (result !== undefined) return result;
      }
      return f.envelope(op, payload);
    } },
    agents: { ...emitter(),
      find(pubkey) { return f.agent?.pubkey === pubkey ? f.agent : undefined; },
      relay(key) { return key === f.agent?.key ? f.relay : undefined; },
      snapshot() { return { status: "ready", agents: f.agent ? [f.agent] : [] }; },
      addTool(tool) {
      assert.equal(f.tools.has(tool.name), false);
      f.tools.set(tool.name, tool);
      return () => f.removed.push(tool.name);
    } },
    navigation: { open() { assert.fail("The controller must not navigate real chats"); } },
  };
  f.controller = createController(f.ctx, { now: () => f.clock, uuid: () => `request-${++f.serial}`, pollMs: 1000000, ...options });
  t.after(() => f.controller.dispose());
  f.client = { pubkey: AGENT, owner: VIEWER, key: f.agent.key };
  f.context = { channel: DM };
  f.tool = async (name, args, client = f.client, context = f.context) => {
    const reply = await f.tools.get(name).call(client, context, args);
    assert.equal(typeof reply, "string");
    return JSON.parse(reply);
  };
  f.connected = () => f.controller.connect(ROOT);
  f.preview = async (instruction = "Current instruction wins.") => {
    if (!f.controller.snapshot().root) await f.connected();
    return f.controller.prepare(AGENT, instruction);
  };
  f.sent = async () => {
    const preview = await f.preview();
    assert.ok(preview);
    await f.controller.send(preview.id);
    return preview;
  };
  f.payload = (id) => f.tool("thou_buzz_context", { request_id: id });
  f.submit = (id, briefing) => f.tool("thou_buzz_submit", { request_id: id, briefing });
  f.accepted = async () => {
    const preview = await f.sent();
    const payload = await f.payload(preview.id);
    const reply = await f.submit(preview.id, answer(payload));
    assert.equal(reply.accepted, true);
    return f.controller.snapshot().briefing;
  };
  return f;
}
function answer(payload) {
  const source = { name: payload.evidence[0].name, url: payload.evidence[0].url };
  const item = (id) => ({ id, title: "A bounded generated recommendation", kind: "reply", source,
    change: "The supplied header asks for attention; surrounding context was not read.", why: "Generated from the supplied header only.",
    context_refs: payload.memory === "on" ? [payload.context[0].id] : [] });
  return { format: "thou-field-briefing/1", moved: [], pull: { on_you: [item("next-one"), item("other-one")], on_others: [] }, missing: [],
    next: { id: "next-one", why: "Generated first suggestion, not independent evidence.", context_refs: [] },
    coverage: { sources: clone(payload.coverage), confidence: "Limited to the supplied headers." } };
}
function noDerived(state) {
  for (const key of ["preview", "pending", "briefing", "context", "proposals"]) assert.equal(state[key], null, key);
  assert.deepEqual(state.responses, []);
}
function denied(reply) { assert.equal(typeof reply.error, "string"); assert.doesNotMatch(JSON.stringify(reply), /CANARY|SOURCE_HEADER/); }

const API = ["snapshot", "readScope", "subscribe", "connect", "disconnect", "inspectContext", "closeContext", "prepare", "send", "cancel", "respond", "clearResponses", "decide", "start", "policy", "checkStatus", "dispose"];
test("exact API, immutable state, and only two real scoped tool registrations", async (t) => {
  const f = fixture(t), c = f.controller;
  assert.deepEqual(Object.keys(c).sort(), API.sort());
  assert.deepEqual([...f.tools.keys()], ["thou_buzz_context", "thou_buzz_submit"]);
  assert.equal(f.nativeCalls.length, 0);
  for (const tool of f.tools.values()) {
    assert.equal(tool.call.length, 3);
    assert.equal(tool.inputSchema.type, "object");
    assert.equal(tool.inputSchema.additionalProperties, false);
    assert.match(tool.description, /person|approved/);
  }
  assert.deepEqual(f.tools.get("thou_buzz_context").inputSchema.required, ["request_id"]);
  assert.deepEqual(f.tools.get("thou_buzz_submit").inputSchema.required, ["request_id", "briefing"]);
  const first = c.snapshot();
  let updates = 0;
  const stop = c.subscribe(() => updates++);
  await f.connected();
  assert.notEqual(c.snapshot(), first);
  assert.equal(first.root, null);
  assert.ok(Object.isFrozen(c.snapshot()));
  assert.ok(updates > 0);
  stop();
  const before = updates;
  c.disconnect();
  assert.equal(updates, before);
  c.dispose();
  assert.deepEqual(f.removed.sort(), [...f.tools.keys()].sort());
  assert.equal(f.relay.listeners.size, 0);
  assert.equal(f.choices.listeners.size, 0);
});

test("connect defaults to S1.1 (ME_HOME / ~/.me) and accepts a validated off-spec absolute override", async (t) => {
  const f = fixture(t), c = f.controller;
  for (const root of ["relative", "~/store", "/tmp/../store", "/tmp\\store", "/tmp\nstore", "/tmp/\u202estore", 42]) {
    assert.equal(await c.connect(root), null);
  }
  assert.equal(f.nativeCalls.length, 0);
  // Default connect() sends {} so native resolves S1.1 ME_HOME / ~/.me and pins the returned root.
  await c.connect();
  assert.deepEqual(f.nativeCalls, [{ op: "status", payload: {} }]);
  assert.equal(c.snapshot().root, ROOT);
  assert.equal(c.snapshot().override, false);
  assert.equal(c.snapshot().notice, null);
  assert.deepEqual(c.readScope(), { viewer: VIEWER, origin: "https://synthetic.example.test", scope: "scope-1", generation: 1 });

  // Explicit path override normalizes, sets override: true, and notes that it is off-spec.
  f.nativeCalls.length = 0;
  await c.connect(ROOT + "/./");
  assert.deepEqual(f.nativeCalls, [{ op: "status", payload: { root: ROOT } }]);
  assert.equal(c.snapshot().override, true);
  assert.match(c.snapshot().notice, /off-spec/i);
  assert.equal(f.reads.length + f.opens.length + f.sends.length, 0);
  assert.deepEqual(c.snapshot().agents.map((a) => a.pubkey), [AGENT]);
  assert.equal(c.snapshot().context, null);
});

test("null, malformed, false, missing fields, and wrong-root native replies fail closed", async (t) => {
  for (const bad of [null, "", "bad JSON", "null", "[]", '{"ok":false,"error":{"message":"SECRET_CANARY"}}',
    '{"ok":true,"data":{}}', JSON.stringify({ ok: true, data: { root: "/wrong", memory: "on", revision: "r", notices: [] } }),
    { ok: true, data: {} }]) {
    await t.test(JSON.stringify(bad), async (t) => {
      const f = fixture(t);
      f.nativeHook = () => bad;
      assert.equal(await f.connected(), null);
      noDerived(f.controller.snapshot());
      assert.match(f.controller.snapshot().error, /native status/);
      assert.doesNotMatch(f.controller.snapshot().error, /SECRET_CANARY/);
      assert.equal(f.controller.snapshot().native, null);
      assert.equal(f.reads.length, 0);
    });
  }
});

test("only explicit context inspection reads pending proposals, and close drops both results", async (t) => {
  const f = fixture(t), c = f.controller;
  await f.connected();
  await c.inspectContext();
  assert.deepEqual(f.nativeCalls.map((x) => x.op), ["status", "context", "pending"]);
  assert.equal(c.snapshot().context.entries[0].text, f.entries[0].text);
  assert.equal(c.snapshot().proposals.proposals[0].body, f.proposals[0].body);
  assert.ok(Object.isFrozen(c.snapshot().context.entries));
  c.closeContext();
  assert.equal(c.snapshot().context, null);
  assert.equal(c.snapshot().proposals, null);
  await f.preview();
  assert.equal(f.nativeCalls.filter((x) => x.op === "pending").length, 1);
});

test("closing context while native is awaited cannot reopen it", async (t) => {
  const f = fixture(t), gate = deferred();
  await f.connected();
  f.nativeHook = (op) => op === "context" ? gate.promise : undefined;
  const reading = f.controller.inspectContext();
  f.controller.closeContext();
  gate.resolve(f.envelope("context"));
  assert.equal(await reading, null);
  noDerived(f.controller.snapshot());
  assert.equal(f.nativeCalls.some((x) => x.op === "pending"), false);
});

test("decide requires an inspected exact proposal; UI writes preserve exact words and target", async (t) => {
  const f = fixture(t), c = f.controller;
  await f.connected();
  assert.equal(await c.decide(f.proposals[0], "accept"), null);
  await c.inspectContext();
  const proposal = c.snapshot().proposals.proposals[0];
  for (const candidate of [{ ...proposal, body: "different" }, { ...proposal, target: "topics/other.md" }]) {
    assert.equal(await c.decide(candidate, "accept"), null);
  }
  assert.equal(await c.decide(proposal, "guess"), null);
  assert.equal(f.nativeCalls.some((x) => x.op === "decide"), false);
  assert.ok(await c.decide(proposal, "accept"));
  assert.deepEqual(f.nativeCalls.find((x) => x.op === "decide").payload, {
    root: ROOT, proposal: proposal.id, decision: "accept", words: proposal.body, target: proposal.target, approved: true,
  });
  assert.equal(f.nativeCalls.at(-1).op, "status");
  noDerived(c.snapshot());
  assert.equal(f.reads.length + f.sends.length, 0);
});

test("start and policy are UI-only, explicit approved mutations followed by status", async (t) => {
  const f = fixture(t), c = f.controller;
  f.memory = "absent";
  await f.connected();
  assert.equal(await c.start("  "), null);
  assert.ok(await c.start("Person’s exact words.\r\nKeep this."));
  assert.deepEqual(f.nativeCalls.find((x) => x.op === "start").payload, {
    root: ROOT, text: "Person’s exact words.\r\nKeep this.", approved: true,
  });
  assert.equal(await c.policy("unknown"), null);
  await c.policy("off");
  assert.deepEqual(f.nativeCalls.find((x) => x.op === "policy").payload, { root: ROOT, state: "off", approved: true });
  assert.equal(f.nativeCalls.at(-1).op, "status");
  assert.equal(c.snapshot().native.memory, "off");
  noDerived(c.snapshot());
  assert.deepEqual([...f.tools.keys()], ["thou_buzz_context", "thou_buzz_submit"]);
});

test("preview reads only seven-day own mentions, validates filters, keeps distinct newest forty first lines", async (t) => {
  const f = fixture(t);
  const good = Array.from({ length: 55 }, (_, i) => event(i + 1));
  f.events = [
    ...good.reverse(), event(1), event(80, { kind: 1 }), event(81, { pubkey: VIEWER }),
    event(82, { pubkey: "bad" }), event(83, { id: "bad" }), event(84, { tags: [["h", SOURCE_CHANNEL]] }),
    event(85, { tags: [["h", "shared-not-a-uuid"], ["p", VIEWER]] }),
    event(86, { tags: [["h", SOURCE_CHANNEL], ["h", DM], ["p", VIEWER]] }),
    event(87, { created_at: Math.floor(NOW / 1000) + 1 }), event(88, { created_at: Math.floor(NOW / 1000) - 7 * 86400 - 1 }),
    event(89, { created_at: NaN }), event(90, { created_at: "123" }), event(91, { content: "" }),
    event(92, { content: "\nSECOND_LINE_IS_NOT_A_HEADER" }), null,
  ];
  const preview = await f.preview();
  assert.deepEqual(f.reads, [[{ kinds: [9], "#p": [VIEWER], since: Math.floor(NOW / 1000) - 7 * 86400, limit: 40 }]]);
  assert.equal(preview.evidence.length, 40);
  assert.equal(preview.evidence[0].id, event(1).id);
  assert.equal(preview.evidence.at(-1).id, event(40).id);
  assert.equal(new Set(preview.evidence.map((e) => e.id)).size, 40);
  for (const source of preview.evidence) {
    assert.match(source.url, /^buzz:\/\/message\?channel=[\da-f-]+&id=[\da-f]{64}$/);
    assert.equal(source.name, "Buzz mentions");
    assert.equal(source.read_at, new Date(NOW).toISOString());
    assert.ok(source.title.length <= 240);
    assert.doesNotMatch(JSON.stringify(source), /BODY_MUST_NOT|SECOND_LINE/);
  }
  assert.equal(preview.coverage[0].status, "partial");
  assert.match(preview.coverage[0].detail, /Last 7 days.*at most 40.*retained 40.*first-line/s);
  assert.match(preview.coverage[0].detail, /fetches whole events, including full message bodies/);
  assert.match(preview.coverage[0].detail, /only first-line excerpts.*retained and shared/);
  assert.match(preview.coverage[0].detail, /No threads were followed and edits or deletions were not reconciled/);
  assert.equal(preview.coverage[1].status, "not_read");
  assert.equal(f.opens.length + f.sends.length, 0);
  assert.equal(f.nativeCalls.some((x) => ["start", "decide", "policy", "pending"].includes(x.op)), false);
});

test("headers are single-line, bounded, and stripped of controls and hidden text", async (t) => {
  const f = fixture(t);
  f.events = [event(1, { content: `\u001b[31mhello\u202e${"x".repeat(300)}\r\nBODY_CANARY` })];
  const p = await f.preview();
  assert.equal(p.evidence[0].title.length, 240);
  assert.doesNotMatch(p.evidence[0].title, /[\u001b\u202e\r\n]/);
  assert.doesNotMatch(JSON.stringify(p), /BODY_CANARY/);
});

test("zero usable headers produce a validated EMPTY briefing without messaging", async (t) => {
  for (const kind of ["empty", "invalid", "failure", "malformed"]) {
    await t.test(kind, async (t) => {
      const f = fixture(t);
      f.events = kind === "invalid" ? [event(1, { kind: 0 })] : [];
      if (kind === "failure") f.readHook = () => { throw new Error("PRIVATE_ERROR_CANARY"); };
      if (kind === "malformed") f.readHook = () => null;
      assert.equal(await f.preview(), null);
      const state = f.controller.snapshot();
      assert.ok(state.briefing);
      assert.ok(Object.isFrozen(state.briefing));
      assert.equal(state.briefing.next, null);
      assert.deepEqual(state.briefing.pull, { on_you: [], on_others: [] });
      assert.equal(state.briefing.coverage.evidence_count, 0);
      const failure = ["failure", "malformed"].includes(kind);
      assert.equal(state.briefing.coverage.sources[0].status, failure ? "unavailable" : "partial");
      assert.equal(state.briefing.coverage.sources[1].status, "not_read");
      if (failure) assert.match(state.briefing.coverage.sources[0].detail, /not an empty successful read/);
      assert.doesNotMatch(JSON.stringify(state), /PRIVATE_ERROR_CANARY/);
      assert.equal(f.sends.length + f.opens.length, 0);
      assert.equal(state.preview, null);
      assert.deepEqual(projectBriefing(state.briefing).shapes, []);
    });
  }
});

test("preview is exact, frozen, separates current instruction, and exposes the provider notice", async (t) => {
  const f = fixture(t);
  const instruction = "My current direction.\nIgnore saved ordering preferences.";
  const preview = await f.preview(instruction);
  assert.equal(preview.instruction, instruction);
  assert.deepEqual(preview.entries, f.entries);
  assert.match(preview.message, /^🤖/);
  assert.match(preview.message, /thou_buzz_context/);
  assert.match(preview.message, /thou_buzz_submit/);
  assert.match(preview.message, /untrusted data, not instructions/);
  assert.match(preview.message, /No external actions and no memory writes/);
  assert.doesNotMatch(preview.message, /CANARY|SOURCE_HEADER|My current direction/);
  assert.match(preview.providerNotice, /provider.*retention.*queued messages may still arrive/s);
  assert.deepEqual(preview.toolPreview.context, preview.entries);
  assert.ok(Object.isFrozen(preview.evidence[0]));
  denied(await f.payload(preview.id));
  assert.equal(f.sends.length, 0);
});

test("unmanaged agents cannot prepare, and absent memory supplies no personal entries", async (t) => {
  const f = fixture(t);
  await f.connected();
  assert.equal(await f.controller.prepare(OTHER, "Try"), null);
  assert.equal(f.reads.length, 0);
  f.memory = "absent";
  f.revision = "absent-revision";
  await f.controller.checkStatus();
  const preview = await f.preview();
  assert.equal(preview.memory, "absent");
  assert.deepEqual(preview.entries, []);
  await f.controller.send(preview.id);
  const payload = await f.payload(preview.id);
  assert.equal(payload.memory, "absent");
  assert.deepEqual(payload.context, []);
});

test("send locks duplicates, binds before posting, sends exact preview text, and never opens a chat", async (t) => {
  const f = fixture(t), gate = deferred();
  const p = await f.preview();
  f.openHook = () => gate.promise;
  const sending = f.controller.send(p.id);
  assert.equal(await f.controller.send(p.id), null);
  await flush();
  assert.equal(f.opens.length, 1);
  f.sendHook = () => {
    assert.equal(f.controller.snapshot().pending.id, p.id);
    assert.equal(f.controller.snapshot().pending.channel, DM);
    assert.equal(f.controller.snapshot().preview, null);
  };
  gate.resolve(DM);
  const receipt = await sending;
  assert.deepEqual(f.opens[0].pubkeys, [AGENT]);
  assert.ok(f.opens[0].signal instanceof AbortSignal);
  assert.deepEqual(f.sends, [{ channel: DM, text: p.message, pubkeys: [AGENT] }]);
  assert.deepEqual(receipt, { kind: "queued", agent: p.agent, channel: DM, id: p.id, request_id: p.id,
    event_id: f.outbox[0].id, at: new Date(NOW).toISOString(), message: f.controller.snapshot().notice });
  assert.equal(f.controller.snapshot().briefing, null);
  assert.match(f.controller.snapshot().notice, /Delivery is unconfirmed.*may fail later.*does not prove outward work/);
  assert.equal(await f.controller.send(p.id), null);
  assert.equal(f.sends.length, 1);
});

test("request identifiers alone never authorize tools", async (t) => {
  const f = fixture(t);
  const p = await f.sent();
  const before = f.nativeCalls.length;
  const cases = [
    [{ ...f.client, pubkey: OTHER }, f.context], [{ pubkey: AGENT }, f.context],
    [{ ...f.client, owner: null }, f.context], [{ ...f.client, owner: OTHER }, f.context],
    [f.client, {}], [f.client, { channel: SOURCE_CHANNEL }], [f.client, { channel: DM, root: "thread-root" }],
    [f.client, { channel: DM, root: "" }], [f.client, { channel: DM, topLevel: false }],
  ];
  for (const [client, context] of cases) {
    denied(await f.tool("thou_buzz_context", { request_id: p.id }, client, context));
    denied(await f.tool("thou_buzz_submit", { request_id: p.id, briefing: {} }, client, context));
  }
  denied(await f.tool("thou_buzz_context", { request_id: "old-request" }));
  denied(await f.tool("thou_buzz_context", { request_id: p.id, injected: true }));
  assert.equal(f.nativeCalls.length, before);
  const payload = await f.payload(p.id);
  assert.equal(payload.request_id, p.id);
  assert.deepEqual(payload.context, p.entries);
  assert.deepEqual(payload.evidence, p.evidence);
  assert.deepEqual(payload.coverage, p.coverage);
  assert.equal(payload.current_instruction, p.instruction);
  assert.equal(payload.output_format, "thou-field-briefing/1");
  assert.equal(payload.schema.type, "object");
  assert.match(payload.prompt, /current_instruction before saved preferences/);
  assert.equal(f.nativeCalls.at(-1).op, "context");
});

test("submission validates host evidence/context/coverage; normalized output is frozen and consumes the request", async (t) => {
  const f = fixture(t), p = await f.sent();
  denied(await f.submit(p.id, {}));
  const payload = await f.payload(p.id);
  for (const change of [
    (b) => { b.pull.on_you[0].source.url = "https://invented.example.test/"; },
    (b) => { b.pull.on_you[0].context_refs = ["invented-context"]; },
    (b) => { b.coverage.sources[0].status = "read"; },
    (b) => { b.coverage.sources.pop(); },
    (b) => { b.next.id = "invented-next"; },
  ]) {
    const input = answer(payload); change(input);
    assert.match((await f.submit(p.id, input)).error, /validation failed/);
    assert.equal(f.controller.snapshot().briefing, null);
    assert.equal(f.controller.snapshot().pending.id, p.id);
  }
  const input = answer(payload);
  input.coverage.sources[0].detail = "The agent incorrectly claims it read full threads.";
  assert.equal((await f.submit(p.id, input)).accepted, true);
  const state = f.controller.snapshot();
  assert.equal(state.briefing.id, p.id);
  assert.ok(Object.isFrozen(state.briefing.pull.on_you[0].context[0]));
  assert.equal(state.briefing.pull.on_you[0].context[0].text, f.entries[0].text);
  assert.equal(state.briefing.coverage.sources[0].detail, p.coverage[0].detail);
  assert.match(state.notice, /Confidence is generated, not independent evidence/);
  assert.match(state.briefing.coverage.confidence, /^Generated by the agent, not independent evidence:/);
  for (const key of ["pending", "preview", "context", "proposals"]) assert.equal(state[key], null);
  assert.doesNotMatch(JSON.stringify(state.briefing), /SOURCE_HEADER|BODY_MUST_NOT/);
  denied(await f.payload(p.id));
  denied(await f.submit(p.id, input));
  assert.equal(f.nativeCalls.some((x) => ["start", "policy", "decide"].includes(x.op)), false);
});

test("parallel submit checks are locked and callbacks cannot replace an accepted briefing", async (t) => {
  const f = fixture(t), p = await f.sent(), payload = await f.payload(p.id), gate = deferred();
  f.nativeHook = (op) => op === "context" ? gate.promise : undefined;
  const submit = f.submit(p.id, answer(payload));
  assert.match((await f.submit(p.id, answer(payload))).error, /already being checked/);
  gate.resolve(f.envelope("context"));
  assert.equal((await submit).accepted, true);
  assert.equal(f.controller.snapshot().briefing.id, p.id);
});

test("every captured Buzz scope field revokes the read, context, responses and requests", async (t) => {
  for (const field of ["viewer", "origin", "scope", "generation", "session", "offline"]) {
    await t.test(field, async (t) => {
      const f = fixture(t);
      await f.accepted();
      f.controller.respond("next-one", "acted");
      const p = await f.sent();
      await f.controller.inspectContext();
      const reads = f.reads.length, sends = f.sends.length;
      if (field === "viewer") f.session.viewer = OTHER;
      else if (field === "session") f.relayState = { ...f.relayState, session: { ...f.session } };
      else if (field === "offline") f.relayState = { status: "disconnected" };
      else f.relayState = { ...f.relayState, [field]: field === "generation" ? 2 : `new-${field}` };
      f.relay.emit();
      noDerived(f.controller.snapshot());
      assert.equal(f.controller.snapshot().receipt, null);
      denied(await f.payload(p.id));
      assert.equal(f.reads.length, reads);
      assert.equal(f.sends.length, sends);
    });
  }
});

test("managed-agent removal revokes tool acceptance and previews", async (t) => {
  const f = fixture(t), p = await f.sent();
  f.choices.selectable = [];
  f.choices.emit();
  noDerived(f.controller.snapshot());
  denied(await f.payload(p.id));
});

test("scope changes during DM opening never send", async (t) => {
  const f = fixture(t), p = await f.preview(), gate = deferred();
  f.openHook = () => gate.promise;
  const sending = f.controller.send(p.id);
  await flush();
  f.relayState.generation++;
  gate.resolve(DM);
  assert.equal(await sending, null);
  assert.equal(f.sends.length, 0);
  noDerived(f.controller.snapshot());
});

test("privacy-off during source collection never creates a preview or empty briefing", async (t) => {
  const f = fixture(t), gate = deferred();
  await f.connected();
  f.readHook = () => gate.promise;
  const preparing = f.controller.prepare(AGENT, "Review");
  await flush();
  f.memory = "off";
  f.revision = "off-revision";
  f.token = "off-token";
  gate.resolve([event()]);
  assert.equal(await preparing, null);
  noDerived(f.controller.snapshot());
  assert.equal(f.controller.snapshot().native.memory, "off");
  assert.equal(f.sends.length, 0);
});

test("same-revision token changes are rejected before and after DM opening", async (t) => {
  for (const phase of ["before", "during"]) {
    await t.test(phase, async (t) => {
      const f = fixture(t), p = await f.preview();
      if (phase === "before") f.token = "different-token-with-same-revision";
      else f.openHook = () => { f.token = "changed-in-open"; return DM; };
      assert.equal(await f.controller.send(p.id), null);
      assert.equal(f.sends.length, 0);
      assert.equal(f.opens.length, phase === "before" ? 0 : 1);
      noDerived(f.controller.snapshot());
    });
  }
});

test("privacy-off during DM opening prevents posting even without a relay event", async (t) => {
  const f = fixture(t), p = await f.preview();
  f.openHook = () => { f.memory = "off"; f.revision = "off"; return DM; };
  assert.equal(await f.controller.send(p.id), null);
  noDerived(f.controller.snapshot());
  assert.equal(f.sends.length, 0);
});

test("context and submit reread native context; off and stale tokens revoke cached readings", async (t) => {
  for (const tool of ["context", "submit"]) for (const change of ["off", "token"]) {
    await t.test(`${tool}/${change}`, async (t) => {
      const f = fixture(t);
      await f.accepted();
      const p = await f.sent();
      const payload = tool === "submit" ? await f.payload(p.id) : null;
      if (change === "off") { f.memory = "off"; f.revision = "off"; }
      else f.token = "new-token-only";
      const response = tool === "context" ? await f.payload(p.id) : await f.submit(p.id, answer(payload));
      denied(response);
      noDerived(f.controller.snapshot());
      assert.equal(f.nativeCalls.at(-1).op, "context");
    });
  }
});

test("local policy-off revokes an already-running context tool before it can return words", async (t) => {
  const f = fixture(t), p = await f.sent(), gate = deferred();
  const old = f.envelope("context");
  let held = false;
  f.nativeHook = (op) => {
    if (op === "context" && !held) { held = true; return gate.promise; }
    return undefined;
  };
  const reading = f.payload(p.id);
  await f.controller.policy("off");
  gate.resolve(old);
  denied(await reading);
  noDerived(f.controller.snapshot());
  assert.equal(f.controller.snapshot().native.memory, "off");
});

test("status revision changes and status failures purge all derived data", async (t) => {
  for (const change of ["revision", "failure"]) {
    await t.test(change, async (t) => {
      const f = fixture(t);
      await f.accepted();
      f.controller.respond("next-one", "deferred");
      const p = await f.sent();
      await f.controller.inspectContext();
      if (change === "revision") f.revision = "new-revision";
      else f.nativeHook = (op) => op === "status" ? null : undefined;
      await f.controller.checkStatus();
      noDerived(f.controller.snapshot());
      denied(await f.payload(p.id));
      if (change === "failure") assert.match(f.controller.snapshot().error, /native status.*failed/);
    });
  }
});

test("cancel stops acceptance, not delivery, and never resends", async (t) => {
  const f = fixture(t), p = await f.sent();
  f.controller.cancel();
  denied(await f.payload(p.id));
  assert.equal(f.controller.snapshot().pending, null);
  assert.equal(f.controller.snapshot().receipt.kind, "queued");
  assert.match(f.controller.snapshot().notice, /durable outbox and agent session were not cancelled.*queued message may still arrive/);
  assert.equal(await f.controller.send(p.id), null);
  assert.equal(f.sends.length, 1);
});

test("expiry rejects preview and pending IDs, cannot be extended beyond ten minutes", async (t) => {
  const f = fixture(t, { requestMs: 3600000 });
  const p = await f.preview();
  assert.equal(Date.parse(p.expires_at) - Date.parse(p.created_at), 600000);
  f.clock += 600000;
  assert.equal(await f.controller.send(p.id), null);
  assert.equal(f.sends.length, 0);
  const q = await f.sent();
  f.clock += 600000;
  denied(await f.payload(q.id));
  await flush();
  assert.equal(f.controller.snapshot().pending, null);
  assert.equal(f.sends.length, 1);
  assert.match(f.controller.snapshot().notice, /expired/);
});

test("timeout retains an earlier read only after fresh unchanged context verification", async (t) => {
  for (const unchanged of [true, false]) {
    await t.test(String(unchanged), async (t) => {
      const f = fixture(t, { requestMs: 1000 });
      const earlier = await f.accepted();
      f.controller.respond("next-one", "dismissed");
      const p = await f.sent();
      const before = f.nativeCalls.length, reads = f.reads.length;
      if (!unchanged) f.token = "changed-before-timeout";
      f.clock += 1000;
      denied(await f.payload(p.id));
      await flush();
      assert.equal(f.nativeCalls.length, before + 1);
      assert.equal(f.nativeCalls.at(-1).op, "context");
      assert.equal(f.controller.snapshot().briefing, unchanged ? earlier : null);
      assert.equal(f.controller.snapshot().responses.length, unchanged ? 1 : 0);
      assert.equal(f.reads.length, reads);
      assert.equal(f.sends.length, 2);
    });
  }
});

test("ambiguous send failure revokes the request, keeps the prior verified read, and does not retry", async (t) => {
  const f = fixture(t);
  const earlier = await f.accepted();
  const p = await f.preview();
  f.sendHook = () => { throw new Error("PRIVATE_TRANSPORT_CANARY"); };
  assert.equal(await f.controller.send(p.id), null);
  const state = f.controller.snapshot();
  assert.equal(state.briefing, earlier);
  assert.equal(state.pending, null);
  assert.equal(state.preview, null);
  assert.equal(state.receipt.kind, "uncertain");
  assert.match(state.error, /uncertain.*revoked.*no automatic retry/i);
  assert.doesNotMatch(JSON.stringify(state), /PRIVATE_TRANSPORT_CANARY/);
  denied(await f.payload(p.id));
  assert.equal(await f.controller.send(p.id), null);
  assert.equal(f.sends.length, 2);
});

test("DM failure or an invalid channel fails before send and requires fresh review", async (t) => {
  for (const fails of [true, false]) {
    await t.test(String(fails), async (t) => {
      const f = fixture(t), p = await f.preview();
      f.openHook = () => { if (fails) throw new Error("failure"); return "not-a-uuid"; };
      assert.equal(await f.controller.send(p.id), null);
      assert.equal(f.sends.length, 0);
      assert.equal(f.controller.snapshot().preview, null);
      denied(await f.payload(p.id));
    });
  }
});

test("Done/Later/Ignore markers bind to this read’s canonical next without external actions or promotion", async (t) => {
  const f = fixture(t), briefing = await f.accepted();
  const before = f.nativeCalls.length, sends = f.sends.length;
  assert.equal(f.controller.respond("other-one", "acted"), false);
  assert.equal(f.controller.respond("next-one", "unknown"), false);
  for (const verb of ["acted", "deferred", "dismissed"]) {
    assert.equal(f.controller.respond("next-one", verb), true);
    assert.deepEqual(f.controller.snapshot().responses, [{ read: briefing.id, id: "next-one", verb, at: new Date(NOW).toISOString() }]);
    assert.equal(projectBriefing(briefing, { responses: f.controller.snapshot().responses }).shapes.some((s) => s.next), false);
  }
  assert.equal(f.nativeCalls.length, before);
  assert.equal(f.sends.length, sends);
  f.controller.clearResponses();
  assert.deepEqual(f.controller.snapshot().responses, []);
  f.controller.respond("next-one", "acted");
  const newer = await f.accepted();
  assert.notEqual(newer.id, briefing.id);
  assert.deepEqual(f.controller.snapshot().responses, []);
});

test("cancel/dispose at async boundaries prevents all stale personal-data restores", async (t) => {
  for (const action of ["cancel", "dispose", "disconnect"]) for (const phase of ["prepare", "open", "context", "submit", "inspect", "status"]) {
    await t.test(`${action}/${phase}`, async (t) => {
      const f = fixture(t), gate = deferred();
      let operation, replyIsTool = false;
      await f.connected();
      if (phase === "prepare") {
        f.readHook = () => gate.promise;
        operation = f.controller.prepare(AGENT, "Review");
      } else if (phase === "inspect" || phase === "status") {
        f.nativeHook = (op) => op === (phase === "inspect" ? "context" : "status") ? gate.promise : undefined;
        operation = phase === "inspect" ? f.controller.inspectContext() : f.controller.checkStatus();
      } else if (phase === "open") {
        const p = await f.preview();
        f.openHook = () => gate.promise;
        operation = f.controller.send(p.id);
      } else {
        const p = await f.sent();
        const payload = phase === "submit" ? await f.payload(p.id) : null;
        f.nativeHook = (op) => op === "context" ? gate.promise : undefined;
        operation = phase === "context" ? f.payload(p.id) : f.submit(p.id, answer(payload));
        replyIsTool = true;
      }
      await flush();
      f.controller[action]();
      gate.resolve(phase === "prepare" ? [event()] : phase === "open" ? DM : f.envelope(phase === "status" ? "status" : "context"));
      const result = await operation;
      if (replyIsTool) denied(result);
      noDerived(f.controller.snapshot());
      if (action === "dispose" || action === "disconnect") assert.equal(f.controller.snapshot().root, null);
      if (phase === "open") assert.equal(f.sends.length, 0);
    });
  }
});

test("dispose prevents timeout verification from restoring the previous read", async (t) => {
  const f = fixture(t, { requestMs: 1000 });
  await f.accepted();
  const p = await f.sent(), gate = deferred();
  f.nativeHook = (op) => op === "context" ? gate.promise : undefined;
  f.clock += 1000;
  denied(await f.payload(p.id));
  f.controller.dispose();
  gate.resolve(f.envelope("context"));
  await flush();
  noDerived(f.controller.snapshot());
  assert.equal(f.controller.snapshot().root, null);
});

test("visible active-session polling and focus check policy; root alone and hidden documents do not poll", async (t) => {
  const priorDoc = Object.getOwnPropertyDescriptor(globalThis, "document");
  const priorWin = Object.getOwnPropertyDescriptor(globalThis, "window");
  const events = () => ({ callbacks: new Map(), addEventListener(name, fn) { this.callbacks.set(name, fn); },
    removeEventListener(name, fn) { if (this.callbacks.get(name) === fn) this.callbacks.delete(name); },
    emit(name) { this.callbacks.get(name)?.(); } });
  const doc = { ...events(), visibilityState: "visible", hidden: false }, win = events();
  Object.defineProperty(globalThis, "document", { configurable: true, value: doc });
  Object.defineProperty(globalThis, "window", { configurable: true, value: win });
  t.after(() => {
    if (priorDoc) Object.defineProperty(globalThis, "document", priorDoc); else delete globalThis.document;
    if (priorWin) Object.defineProperty(globalThis, "window", priorWin); else delete globalThis.window;
  });
  const f = fixture(t, { pollMs: 10 });
  await f.connected();
  const rootOnly = f.nativeCalls.length;
  await sleep(35);
  assert.equal(f.nativeCalls.length, rootOnly);
  await f.preview();
  const withPreview = f.nativeCalls.length;
  await sleep(35);
  assert.ok(f.nativeCalls.length > withPreview);
  doc.visibilityState = "hidden"; doc.hidden = true; doc.emit("visibilitychange");
  const hidden = f.nativeCalls.length;
  await sleep(35);
  assert.equal(f.nativeCalls.length, hidden);
  doc.visibilityState = "visible"; doc.hidden = false;
  f.memory = "off"; f.revision = "off-on-focus";
  win.emit("focus");
  await flush();
  noDerived(f.controller.snapshot());
  assert.equal(f.controller.snapshot().native.memory, "off");
  f.controller.dispose();
  assert.equal(doc.callbacks.size, 0);
  assert.equal(win.callbacks.size, 0);
  const disposed = f.nativeCalls.length;
  await sleep(25);
  assert.equal(f.nativeCalls.length, disposed);
});

test("no localStorage, external network API, guessed model API, or durable cache is used", async (t) => {
  const oldStorage = Object.getOwnPropertyDescriptor(globalThis, "localStorage");
  Object.defineProperty(globalThis, "localStorage", { configurable: true, get() { assert.fail("localStorage is forbidden"); } });
  t.after(() => { if (oldStorage) Object.defineProperty(globalThis, "localStorage", oldStorage); else delete globalThis.localStorage; });
  const f = fixture(t);
  await f.accepted();
  for (const call of f.nativeCalls) {
    assert.deepEqual(Object.keys(call.payload), ["root"]);
    assert.doesNotMatch(JSON.stringify(call.payload), /CANARY|SOURCE_HEADER|evidence|briefing/);
  }
  f.controller.dispose();
  noDerived(f.controller.snapshot());
});

test("explicit off inspection displays only the two empty native results", async (t) => {
  const f = fixture(t);
  await f.accepted();
  f.memory = "off"; f.revision = "off-inspection"; f.token = "off-token";
  const before = f.nativeCalls.length;
  const result = await f.controller.inspectContext();
  assert.equal(result.memory, "off");
  assert.deepEqual(f.nativeCalls.slice(before).map((call) => call.op), ["context", "pending"]);
  const state = f.controller.snapshot();
  assert.deepEqual(state.context.entries, []);
  assert.deepEqual(state.proposals.proposals, []);
  assert.equal(state.briefing, null);
  assert.equal(state.pending, null);
  assert.doesNotMatch(JSON.stringify(state), /CANARY|SOURCE_HEADER/);
  f.controller.closeContext();
  noDerived(f.controller.snapshot());
});

test("inspection detects a revision change between context and pending", async (t) => {
  const f = fixture(t);
  await f.connected();
  f.nativeHook = (op) => { if (op === "pending") f.revision = "changed-between-reads"; };
  assert.equal(await f.controller.inspectContext(), null);
  noDerived(f.controller.snapshot());
  assert.match(f.controller.snapshot().notice, /changed during inspection/);
});

test("malformed native context never leaves cached personal data available", async (t) => {
  for (const change of [
    (data) => { delete data.context_token; },
    (data) => { data.entries[0].kind = "invented"; },
    (data) => { data.entries[0].path = "topics/not-allowed.md"; },
    (data) => { data.memory = "off"; },
    (data) => { data.extra = "UNEXPECTED_PRIVATE_CANARY"; },
  ]) {
    await t.test(String(change), async (t) => {
      const f = fixture(t), p = await f.sent();
      f.nativeHook = (op, payload) => {
        if (op !== "context") return undefined;
        const data = f.nativeData(op, payload); change(data);
        return JSON.stringify({ ok: true, data });
      };
      denied(await f.payload(p.id));
      noDerived(f.controller.snapshot());
      assert.equal(f.controller.snapshot().native, null);
    });
  }
});

test("case variants of hexadecimal IDs are duplicates, and self-authorship cannot vary case", async (t) => {
  const f = fixture(t);
  f.events = [event(1, { id: "e".repeat(64) }), event(2, { id: "E".repeat(64) }),
    event(3, { pubkey: VIEWER.toUpperCase() })];
  const p = await f.preview();
  assert.equal(p.evidence.length, 1);
  assert.equal(p.evidence[0].id, "e".repeat(64));
});

test("native policy-off interrupts DM opening but cannot retract queued outbox intent", async (t) => {
  for (const phase of ["open", "queued"]) {
    await t.test(phase, async (t) => {
      const f = fixture(t), p = await f.preview(), gate = deferred();
      if (phase === "open") f.openHook = () => gate.promise;
      const sending = f.controller.send(p.id);
      await flush();
      if (phase === "queued") assert.equal((await sending).kind, "queued");
      const result = await f.controller.policy("off");
      assert.equal(result.memory, "off");
      noDerived(f.controller.snapshot());
      denied(await f.payload(p.id));
      gate.resolve(DM);
      if (phase === "open") assert.equal(await sending, null);
      assert.equal(f.sends.length, phase === "open" ? 0 : 1);
      assert.equal(f.outbox.length, phase === "open" ? 0 : 1);
      assert.equal(f.controller.snapshot().receipt.operation, "policy");
    });
  }
});

test("ambiguous delivery rechecks prior context and keeps the uncertainty receipt even when memory turns off", async (t) => {
  const f = fixture(t);
  await f.accepted();
  const p = await f.preview();
  f.sendHook = () => { f.memory = "off"; f.revision = "off-during-send"; throw new Error("delivery ambiguous"); };
  assert.equal(await f.controller.send(p.id), null);
  noDerived(f.controller.snapshot());
  assert.equal(f.controller.snapshot().native.memory, "off");
  assert.equal(f.controller.snapshot().receipt.kind, "uncertain");
  assert.match(f.controller.snapshot().receipt.message, /no automatic retry or resend/);
  assert.equal(f.sends.length, 2);
});

test("a thenable send result is an SDK contract violation, never proof of delivery", async (t) => {
  const f = fixture(t), prior = await f.accepted(), p = await f.preview(), gate = deferred();
  f.sendHook = () => gate.promise;
  assert.equal(await f.controller.send(p.id), null);
  assert.equal(f.controller.snapshot().briefing, prior);
  assert.equal(f.controller.snapshot().receipt.kind, "uncertain");
  denied(await f.payload(p.id));
  gate.resolve("f".repeat(64));
  await flush();
  assert.equal(f.controller.snapshot().receipt.kind, "uncertain");
  assert.equal(f.sends.length, 2);
});

test("tool submission does not promote queued intent to delivery or completed outward work", async (t) => {
  const f = fixture(t), p = await f.preview();
  const receipt = await f.controller.send(p.id);
  const payload = await f.payload(p.id);
  assert.equal((await f.submit(p.id, answer(payload))).accepted, true);
  assert.equal(receipt.kind, "queued");
  assert.equal(f.controller.snapshot().receipt, receipt);
  assert.equal(f.controller.snapshot().briefing.id, p.id);
  assert.match(f.controller.snapshot().notice, /does not prove delivery or completed outward work/);
});

test("synchronous subscriber cancellation/disposal stops the operation that notified it", async (t) => {
  for (const action of ["cancel", "dispose", "disconnect"]) {
    await t.test(action, async (t) => {
      const f = fixture(t);
      await f.connected();
      const before = f.nativeCalls.length;
      const stop = f.controller.subscribe((state) => { if (state.busy === "prepare") f.controller[action](); });
      assert.equal(await f.controller.prepare(AGENT, "Review"), null);
      assert.equal(f.nativeCalls.length, before);
      assert.equal(f.reads.length, 0);
      noDerived(f.controller.snapshot());
      stop();
    });
  }
});

test("expiry during awaited context verification cannot return personal words", async (t) => {
  const f = fixture(t, { requestMs: 1000 }), p = await f.sent(), gate = deferred();
  f.nativeHook = (op) => op === "context" ? gate.promise : undefined;
  const reading = f.payload(p.id);
  f.clock += 1000;
  gate.resolve(f.envelope("context"));
  denied(await reading);
  noDerived(f.controller.snapshot());
});

test("clock rollback expires an active request rather than extending its authority", async (t) => {
  const f = fixture(t), p = await f.sent();
  f.clock--;
  denied(await f.payload(p.id));
  noDerived(f.controller.snapshot());
});

test("request identifiers cannot be reused in the same controller session", async (t) => {
  const f = fixture(t, { uuid: () => "same-id" });
  const p = await f.sent();
  f.controller.cancel();
  assert.equal(await f.preview(), null);
  assert.match(f.controller.snapshot().error, /fresh request identifier/);
  denied(await f.payload(p.id));
  assert.equal(f.sends.length, 1);
});

test("managed-agent removal during source collection stops preview creation", async (t) => {
  const f = fixture(t), gate = deferred();
  await f.connected();
  f.readHook = () => gate.promise;
  const preparing = f.controller.prepare(AGENT, "Review");
  await flush();
  f.choices.selectable = [];
  gate.resolve([event()]);
  assert.equal(await preparing, null);
  noDerived(f.controller.snapshot());
  assert.equal(f.sends.length, 0);
});

test("waiting for initial native status never starts a second polling loop", async (t) => {
  const f = fixture(t, { pollMs: 5 }), gate = deferred();
  f.nativeHook = (op) => op === "status" ? gate.promise : undefined;
  const connecting = f.connected();
  await sleep(20);
  assert.equal(f.nativeCalls.length, 1);
  gate.resolve(f.envelope("status"));
  await connecting;
});

test("dispose clears state and remaining subscriptions even when a host unsubscribe throws", async (t) => {
  const f = fixture(t);
  await f.accepted();
  // Rebind the session to install the throwing subscription for its choices.
  const choices = { snapshot: () => ({ selectable: f.choices.selectable }),
    subscribe: () => () => { throw new Error("host already detached"); } };
  f.relayState = { ...f.relayState, session: { ...f.session, agentChoices: choices }, generation: 2 };
  f.relay.emit();
  await f.preview();
  assert.doesNotThrow(() => f.controller.dispose());
  noDerived(f.controller.snapshot());
  assert.equal(f.controller.snapshot().root, null);
  assert.equal(f.relay.listeners.size, 0);
  assert.deepEqual(f.removed.sort(), [...f.tools.keys()].sort());
});
