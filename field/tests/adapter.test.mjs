import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import {
  BRIEFING_FORMAT,
  FRAME_FORMAT,
  coverageLine,
  frameFromBriefing,
  safeSourceUrl,
  textSections,
  validateAdapter,
  validateBriefing,
  validateCapabilities,
} from "../adapter.js";

const here = dirname(fileURLToPath(import.meta.url));
const fixture = JSON.parse(readFileSync(join(here, "../fixtures/briefing.json"), "utf8"));

function validateFixture(overrides = {}) {
  const b = overrides.briefing ?? structuredClone(fixture.briefing);
  return validateBriefing(b, {
    requestId: overrides.requestId ?? fixture.requestId,
    now: overrides.now ?? Date.parse(fixture.now),
    memory: overrides.memory ?? fixture.memory,
    contextEntries: overrides.contextEntries ?? fixture.contextEntries,
    sourceEvidence: overrides.sourceEvidence ?? fixture.sourceEvidence,
    sourceCoverage: overrides.sourceCoverage ?? fixture.sourceCoverage,
    allowedSchemes: overrides.allowedSchemes ?? ["https:", "http:"],
    urlValidators: overrides.urlValidators ?? null,
  });
}

test("validateCapabilities fails closed to false for every flag", () => {
  assert.deepEqual(validateCapabilities(), { act: false, tell: false, start: false, zoom: false, fullscreen: false });
  assert.deepEqual(validateCapabilities({ zoom: "yes", act: 1, start: true }), {
    act: false, tell: false, start: true, zoom: false, fullscreen: false,
  });
});

test("validateAdapter requires handlers matching every enabled capability", () => {
  assert.throws(() => validateAdapter({}), /adapter\.name/);
  assert.throws(() => validateAdapter({ name: "Host" }), /adapter\.read/);
  assert.throws(() => validateAdapter({ name: "Host", read: () => ({}) }), /adapter\.open/);
  assert.throws(() => validateAdapter({ name: "Host", read: () => ({}), open: () => {}, can: { zoom: true } }), /adapter\.levels/);
  assert.throws(() => validateAdapter({ name: "Host", read: () => ({}), open: () => {}, can: { act: true } }), /adapter\.act/);
  assert.throws(() => validateAdapter({ name: "Host", read: () => ({}), open: () => {}, can: { start: true } }), /adapter\.start/);
  assert.throws(() => validateAdapter({ name: "Host", read: () => ({}), open: () => {}, can: { start: true }, start: () => {} }), /adapter\.checkRule/);
  assert.throws(() => validateAdapter({ name: "Host", read: () => ({}), open: () => {}, can: { tell: true } }), /adapter\.tell/);
  assert.throws(() => validateAdapter({ name: "Host", read: () => ({}), open: () => {}, checkRule: "bad" }), /adapter\.checkRule/);

  const ok = validateAdapter({
    name: "Synthetic Host",
    can: { act: true, zoom: true, start: true },
    levels: ["You", "Team", "Company"],
    read: () => ({}),
    open: () => {},
    act: () => true,
    start: () => ({ sent: true }),
    checkRule: () => ({ allowed: true }),
  });
  assert.equal(ok.name, "Synthetic Host");
  assert.deepEqual(ok.levels, ["You", "Team", "Company"]);
  assert.equal(ok.can.zoom, true);
  assert.equal(ok.can.tell, false);
  assert.equal(typeof ok.checkRule, "function");
});

test("safeSourceUrl enforces adapter-declared scheme allowlist, hard denylist, and optional per-scheme validator", () => {
  assert.equal(safeSourceUrl("https://example.test/a"), "https://example.test/a");
  assert.equal(safeSourceUrl("http://example.test/a"), null);
  assert.equal(safeSourceUrl("http://example.test/a", ["https:", "http:"]), "http://example.test/a");
  // Hard denylist: blocked even if an adapter attempts to allowlist them.
  for (const [bad, scheme] of [
    ["javascript:alert(1)", "javascript:"],
    ["data:text/html,hi", "data:"],
    ["file:///etc/passwd", "file:"],
    ["vbscript:msgbox(1)", "vbscript:"],
    ["blob:https://example.test/123", "blob:"],
  ]) {
    assert.equal(safeSourceUrl(bad), null);
    assert.equal(safeSourceUrl(bad, ["https:", scheme]), null);
    assert.throws(() => validateAdapter({ name: "Bad", read: () => ({}), open: () => {}, allowedSchemes: [scheme] }), /denied URL schemes/);
  }
  assert.equal(safeSourceUrl("https://user:pass@example.test/"), null);
  assert.equal(safeSourceUrl("https://example.test/\u200b"), null);
  assert.equal(safeSourceUrl("custom://item/42"), null);
  assert.equal(
    safeSourceUrl("custom://item/42", ["https:", "custom:"], { "custom:": (u) => /^custom:\/\/item\/\d+$/.test(u) }),
    "custom://item/42",
  );
  assert.equal(
    safeSourceUrl("custom://bad/x", ["https:", "custom:"], { "custom:": (u) => /^custom:\/\/item\/\d+$/.test(u) }),
    null,
  );
});

test("B4: unattributed or disallowed-scheme items are rejected and only validated objects project", () => {
  const valid = validateFixture();
  assert.equal(valid.format, BRIEFING_FORMAT);
  assert.ok(Object.isFrozen(valid));

  const badUrl = structuredClone(fixture.briefing);
  badUrl.moved[0].source.url = "javascript:alert(1)";
  assert.throws(() => validateFixture({ briefing: badUrl }), TypeError);

  const forgedSource = structuredClone(fixture.briefing);
  forgedSource.moved[0].source.url = "https://example.test/not-in-evidence";
  assert.throws(() => validateFixture({ briefing: forgedSource }), /host-supplied evidence/);

  assert.throws(() => frameFromBriefing(structuredClone(valid)), /validateBriefing/);
});

test("frameFromBriefing maps five parts, blue watches only, and B6 receipt", () => {
  const validated = validateFixture();
  const frame = frameFromBriefing(validated);
  assert.equal(frame.format, FRAME_FORMAT);
  assert.equal(frame.memory, "on");
  const lead = frame.shapes.find((s) => s.id === "pull-beta-cut");
  const moved = frame.shapes.find((s) => s.id === "moved-release-notes");
  const other = frame.shapes.find((s) => s.id === "pull-audit-signoff");
  const gap = frame.shapes.find((s) => s.id === "missing-soak-numbers");
  assert.equal(lead.next, true);
  assert.equal(lead.yours, true);
  assert.equal(lead.watch, true);
  assert.equal(moved.watch, false);
  assert.equal(other.yours, false);
  assert.equal(gap.form, "stuck");
  assert.deepEqual(frame.coverage.checked, ["Code", "Docs"]);
  assert.deepEqual(frame.coverage.partial, ["Chat"]);
  assert.deepEqual(frame.coverage.missed, ["Calendar", "Mail"]);
  assert.match(frame.coverage.receipt, /Calendar \(unavailable; Calendar connector was not enabled/);
});

test("B5 / Experiment 0011: setting aside the suggested move never promotes a replacement next", () => {
  const validated = validateFixture();
  const responses = [{ read: validated.id, id: "pull-beta-cut", verb: "acted" }];
  const frame = frameFromBriefing(validated, { responses });
  assert.equal(frame.shapes.some((s) => s.id === "pull-beta-cut"), false);
  assert.equal(frame.shapes.some((s) => s.next), false);

  const sections = textSections(validated, { responses });
  const nextSec = sections.find((s) => s.heading === "What to do next");
  assert.deepEqual(nextSec.items, []);
  assert.match(nextSec.note, /no replacement was selected/i);
});

test("H1.5: memory off rejects context references and strips all blue watches", () => {
  assert.throws(() => validateFixture({ memory: "off" }), /memory on/);

  const noRefs = structuredClone(fixture.briefing);
  for (const list of [noRefs.moved, noRefs.pull.on_you, noRefs.pull.on_others, noRefs.missing]) {
    for (const item of list) item.context_refs = [];
  }
  noRefs.next.context_refs = [];
  const validated = validateFixture({ memory: "off", briefing: noRefs });
  const frame = frameFromBriefing(validated);
  assert.equal(frame.memory, "off");
  assert.equal(frame.shapes.some((s) => s.watch), false);
  assert.equal(frame.groups.some((g) => g.watch), false);
});

test("B6: empty read stays honest and includes the coverage receipt", () => {
  const emptyBriefing = {
    format: BRIEFING_FORMAT,
    moved: [],
    pull: { on_you: [], on_others: [] },
    missing: [],
    next: null,
    coverage: {
      sources: [
        { name: "Code", status: "read", detail: "last 24h" },
        { name: "Calendar", status: "unavailable", detail: "offline" },
      ],
      confidence: "Low — Calendar was offline.",
    },
  };
  const validated = validateBriefing(emptyBriefing, {
    requestId: "empty-1",
    now: Date.parse("2026-12-03T14:00:00Z"),
    memory: "on",
    contextEntries: [],
    sourceEvidence: [],
    sourceCoverage: emptyBriefing.coverage.sources,
  });
  const frame = frameFromBriefing(validated);
  assert.equal(frame.shapes.length, 0);
  assert.match(frame.quiet, /Nothing found in what was read/);
  assert.match(frame.quiet, /Calendar \(unavailable; offline\)/);
  assert.equal(frame.coverage.receipt, `${coverageLine(validated)} Read at ${validated.read_at}.`);
});

test("B6: missing items never count toward the 5-mark cap and unlinked blind spots stay visible as text", () => {
  const mkItem = (id, url = `https://example.test/${id}`, sourceName = "Tracker", kind = "review") => ({
    id,
    title: `Item ${id} title`,
    kind,
    source: url === null ? { name: sourceName } : { name: sourceName, url },
    change: `Change for ${id}`,
    why: `Why ${id} matters`,
    context_refs: [],
  });
  const onYou = [1, 2, 3, 4, 5].map((n) => mkItem(`y${n}`));
  const gapLinked = mkItem("gap-linked", "https://example.test/gap-linked", "Tracker", "gap");
  const gapUnlinked = mkItem("gap-calendar", null, "Calendar", "gap");
  const evidence = [...onYou, gapLinked].map((it) => ({
    id: `ev-${it.id}`,
    name: it.source.name,
    url: it.source.url,
    title: it.title,
    read_at: "2026-12-03T17:00:00Z",
  }));
  const coverage = [
    { name: "Tracker", status: "read", detail: "Read open items." },
    { name: "Calendar", status: "not_read", detail: "Calendar was not read." },
  ];
  const validated = validateBriefing(
    {
      format: BRIEFING_FORMAT,
      moved: [],
      pull: { on_you: onYou, on_others: [] },
      missing: [gapLinked, gapUnlinked],
      next: { id: "y1", why: "Oldest item", context_refs: [] },
      coverage: { sources: coverage, confidence: "Medium — Calendar unread." },
    },
    {
      requestId: "b6-probe",
      now: Date.parse("2026-12-03T17:00:00Z"),
      memory: "on",
      contextEntries: [],
      sourceEvidence: evidence,
      sourceCoverage: coverage,
    },
  );

  // Sparse 5-mark view must keep all 5 on_you items AND both missing items (7 total).
  const sparse = frameFromBriefing(validated, { expanded: false });
  assert.equal(sparse.shapes.length, 7);
  assert.equal(sparse.shapes.some((s) => s.id === "gap-linked"), true);
  const unlinkedShape = sparse.shapes.find((s) => s.id === "gap-calendar");
  assert.ok(unlinkedShape, "unlinked missing blind spot must appear in sparse Field");
  assert.equal(unlinkedShape.url, null);
  assert.equal(unlinkedShape.open, null);
  assert.equal(unlinkedShape.missing, true);
  assert.equal(unlinkedShape.form, "stuck");

  // Read as text also keeps both linked and unlinked missing items.
  const missingSec = textSections(validated).find((s) => s.heading === "What is missing");
  assert.deepEqual(missingSec.items.map((i) => i.id), ["gap-linked", "gap-calendar"]);
  assert.equal(missingSec.items[1].source.url, null);

  // Negative B4/B6 checks:
  // 1) Non-missing item without URL is rejected.
  assert.throws(
    () =>
      validateBriefing(
        {
          format: BRIEFING_FORMAT,
          moved: [mkItem("m-unlinked", null, "Calendar", "movement")],
          pull: { on_you: [], on_others: [] },
          missing: [],
          next: null,
          coverage: { sources: coverage, confidence: "Low" },
        },
        { requestId: "bad-1", now: Date.parse("2026-12-03T17:00:00Z"), memory: "on", sourceEvidence: evidence, sourceCoverage: coverage },
      ),
    /required field is missing/,
  );
  // 2) Unlinked missing item naming a source NOT disclosed in coverage is rejected.
  assert.throws(
    () =>
      validateBriefing(
        {
          format: BRIEFING_FORMAT,
          moved: [],
          pull: { on_you: [], on_others: [] },
          missing: [mkItem("gap-ghost", null, "GhostSource", "gap")],
          next: null,
          coverage: { sources: coverage, confidence: "Low" },
        },
        { requestId: "bad-2", now: Date.parse("2026-12-03T17:00:00Z"), memory: "on", sourceEvidence: evidence, sourceCoverage: coverage },
      ),
    /disclosed in coverage/,
  );
  // 3) Linked missing item whose URL is not in host evidence is still rejected.
  assert.throws(
    () =>
      validateBriefing(
        {
          format: BRIEFING_FORMAT,
          moved: [],
          pull: { on_you: [], on_others: [] },
          missing: [mkItem("gap-forged", "https://example.test/forged", "Tracker", "gap")],
          next: null,
          coverage: { sources: coverage, confidence: "Low" },
        },
        { requestId: "bad-3", now: Date.parse("2026-12-03T17:00:00Z"), memory: "on", sourceEvidence: evidence, sourceCoverage: coverage },
      ),
    /host-supplied evidence/,
  );
});
