// Host-agnostic Field frame contract, unified briefing validator, and adapter
// validation for thou. Zero external dependencies. Zero host-product strings.
// Only validateBriefing's frozen return value may enter frameFromBriefing,
// coverageLine, or textSections.

export const BRIEFING_FORMAT = "thou-field-briefing/1";
export const FRAME_FORMAT = "thou-field-frame/1";
export const DEFAULT_ALLOWED_SCHEMES = Object.freeze(["https:"]);
export const DENIED_SCHEMES = Object.freeze(["javascript:", "data:", "file:", "vbscript:", "blob:"]);
export const DEFAULT_FIELD_MAX = 5;

const DENIED_SCHEME_SET = new Set(DENIED_SCHEMES);

const MAX_ITEMS = 40;
const KINDS = new Set(["decision", "reply", "review", "movement", "meeting-notes", "meeting", "gap"]);
const STATUSES = new Set(["read", "partial", "not_read", "unavailable"]);
const RESPONSES = new Set(["acted", "deferred", "dismissed"]);
const FORM = Object.freeze({
  decision: "ask",
  reply: "ask",
  review: "look",
  movement: "look",
  "meeting-notes": "look",
  meeting: "look",
  gap: "stuck",
});
const VERB = Object.freeze({
  decision: "decide",
  reply: "reply",
  review: "review",
  movement: "read",
  "meeting-notes": "read",
  meeting: "review",
  gap: "check",
});

const VALIDATED = new WeakSet();
const CONTROL = /[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f-\u009f]/u;
const HIDDEN = /[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]/u;

const FIELD_FILLER = new Set([
  "about", "after", "again", "also", "back", "been", "before", "being", "between",
  "both", "check", "comment", "commented", "could", "does", "done", "each", "from",
  "have", "here", "into", "just", "keep", "last", "left", "like", "make", "more",
  "most", "much", "need", "needs", "next", "note", "only", "open", "other", "over",
  "part", "pull", "reply", "request", "review", "said", "same", "send", "sent",
  "should", "some", "still", "such", "sure", "take", "than", "that", "their",
  "them", "then", "there", "these", "they", "thing", "this", "those", "thread",
  "through", "time", "today", "update", "very", "wait", "waiting", "want", "week",
  "well", "were", "what", "when", "where", "which", "while", "will", "with",
  "work", "would", "your",
]);

function fail(path, reason) {
  // Never echo source text, personal context, or arbitrary unknown field names.
  throw new TypeError(`${path}: ${reason}`);
}

function record(value, path, required, optional = []) {
  if (!value || typeof value !== "object" || Array.isArray(value)
      || ![Object.prototype, null].includes(Object.getPrototypeOf(value))) {
    fail(path, "expected a plain object");
  }
  const fields = Object.getOwnPropertyDescriptors(value);
  const allowed = new Set([...required, ...optional]);
  for (const key of Reflect.ownKeys(fields)) {
    const field = fields[key];
    if (typeof key !== "string" || !allowed.has(key) || !field.enumerable || !("value" in field)) {
      fail(path, "unknown fields or non-data properties are not allowed");
    }
  }
  if (required.some((key) => !Object.hasOwn(fields, key))) fail(path, "a required field is missing");
  return value;
}

function list(value, path, max) {
  if (!Array.isArray(value) || Object.getPrototypeOf(value) !== Array.prototype || value.length > max) {
    fail(path, `expected a plain array with at most ${max} entries`);
  }
  const fields = Object.getOwnPropertyDescriptors(value);
  if (Reflect.ownKeys(fields).length !== value.length + 1) fail(path, "expected a plain, dense array");
  for (let i = 0; i < value.length; i++) {
    if (!fields[i]?.enumerable || !("value" in fields[i])) fail(path, "expected a plain, dense array");
  }
  return value;
}

function text(value, path, max, { multiline = false, empty = false } = {}) {
  if (typeof value !== "string" || value.length > max || (!empty && !value.trim())
      || CONTROL.test(value) || HIDDEN.test(value) || (!multiline && /[\r\n\t\u2028\u2029]/u.test(value))) {
    fail(path, `expected ${empty ? "" : "meaningful "}${multiline ? "" : "single-line "}text of at most ${max} characters`);
  }
  // Preserve native context's exact words; do not silently rewrite any text.
  return value;
}

function id(value, path) {
  if (typeof value !== "string" || !/^[a-z0-9][a-z0-9._:-]{0,127}$/i.test(value)) {
    fail(path, "expected an identifier of at most 128 characters");
  }
  return value;
}

function sourceName(value, path) {
  text(value, path, 120);
  if (value !== value.trim()) fail(path, "source names must not have surrounding whitespace");
  return value;
}

function timestamp(value, path) {
  const ms = typeof value === "number" ? value
    : typeof value === "string" && value.length <= 64
      && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$/u.test(value) ? Date.parse(value) : NaN;
  if (!Number.isFinite(ms) || !Number.isInteger(ms) || Math.abs(ms) > 8640000000000000) {
    fail(path, "expected a valid timestamp");
  }
  return new Date(ms).toISOString();
}

function freeze(value) {
  if (value && typeof value === "object" && !Object.isFrozen(value)) {
    for (const child of Object.values(value)) freeze(child);
    Object.freeze(value);
  }
  return value;
}

function normalizeSchemeSet(allowedSchemes) {
  const raw = Array.isArray(allowedSchemes) && allowedSchemes.length ? allowedSchemes : DEFAULT_ALLOWED_SCHEMES;
  return new Set(raw.map((s) => String(s).toLowerCase()));
}

/**
 * Validate a source URL against an adapter-declared scheme allowlist and
 * optional per-scheme structural validators (B4). Returns the exact original
 * string when valid, or null when invalid.
 */
export function safeSourceUrl(value, allowedSchemes = DEFAULT_ALLOWED_SCHEMES, urlValidators = null) {
  if (typeof value !== "string" || !value || value.length > 2048) return null;
  if (CONTROL.test(value) || HIDDEN.test(value) || /[\r\n\t\u2028\u2029\s\\]/u.test(value)) return null;
  let decoded;
  try {
    decoded = decodeURIComponent(value);
  } catch {
    return null;
  }
  if (CONTROL.test(decoded) || HIDDEN.test(decoded) || /[\r\n\t]/u.test(decoded)) return null;

  const allowed = normalizeSchemeSet(allowedSchemes);
  const schemeMatch = /^([a-z][a-z0-9+.-]*:)/i.exec(value);
  if (!schemeMatch) return null;
  const scheme = schemeMatch[1].toLowerCase();
  if (DENIED_SCHEME_SET.has(scheme)) return null;
  if (!allowed.has(scheme)) return null;

  const customValidator = urlValidators && typeof urlValidators[scheme] === "function" ? urlValidators[scheme] : null;
  if (customValidator) {
    return customValidator(value) === true ? value : null;
  }

  if (scheme === "https:" || scheme === "http:") {
    if (!value.startsWith(`${scheme}//`)) return null;
    let parsed;
    try {
      parsed = new URL(value);
    } catch {
      return null;
    }
    const authority = value.slice(`${scheme}//`.length).split(/[/?#]/u)[0];
    if (!authority || !parsed.hostname || parsed.protocol !== scheme) return null;
    if (parsed.username || parsed.password || authority.includes("@")) return null;
    return value;
  }

  let parsed;
  try {
    parsed = new URL(value);
  } catch {
    return null;
  }
  if (parsed.protocol.toLowerCase() !== scheme) return null;
  if (parsed.username || parsed.password) return null;
  return value;
}

function requireSafeUrl(value, path, allowedSchemes, urlValidators) {
  text(value, path, 2048);
  const checked = safeSourceUrl(value, allowedSchemes, urlValidators);
  if (!checked) fail(path, "only URLs matching the adapter's allowed schemes without credentials or controls are allowed");
  return checked;
}

/** Words that can name a theme: lowercase, >3 chars, not filler. */
export function fieldTerms(textValue) {
  return String(textValue || "")
    .toLowerCase()
    .split(/[^a-z0-9]+/)
    .filter((w) => w.length > 3 && !FIELD_FILLER.has(w))
    .map((w) => (w.length > 4 && w.endsWith("s") && !w.endsWith("ss") ? w.slice(0, -1) : w));
}

/** Deterministic 0..1 hash so a source or orbit keeps a stable angle. */
export function fieldHash(textValue) {
  let n = 2166136261;
  for (const ch of String(textValue || "")) n = Math.imul(n ^ ch.codePointAt(0), 16777619) >>> 0;
  return n / 4294967296;
}

/**
 * Group items ({ id, words }) by watched terms first (blue), then by shared
 * non-filler word while at least two items share one.
 */
export function fieldThemes(items, matters = []) {
  const theme = new Map();
  for (const item of items) {
    const hit = matters.find((m) => m.words.some((w) => item.words.includes(w)));
    if (hit) theme.set(item.id, { key: `watch:${hit.text}`, name: hit.text, watch: true });
  }
  for (;;) {
    const count = new Map();
    for (const item of items) {
      if (theme.has(item.id)) continue;
      for (const w of new Set(item.words)) count.set(w, (count.get(w) || 0) + 1);
    }
    const best = [...count]
      .filter(([, n]) => n > 1)
      .sort((x, y) => y[1] - x[1] || (x[0] < y[0] ? -1 : 1))[0];
    if (!best) break;
    const name = best[0][0].toUpperCase() + best[0].slice(1);
    for (const item of items) {
      if (!theme.has(item.id) && item.words.includes(best[0])) {
        theme.set(item.id, { key: `word:${best[0]}`, name, watch: false });
      }
    }
  }
  return theme;
}

/** Normalize host capability flags. Every capability fails closed (false). */
export function validateCapabilities(can = {}) {
  const c = can && typeof can === "object" ? can : {};
  return Object.freeze({
    act: c.act === true,
    tell: c.tell === true,
    start: c.start === true,
    zoom: c.zoom === true,
    fullscreen: c.fullscreen === true,
  });
}

/**
 * Validate a HostAdapter contract:
 *   {
 *     name: string,
 *     can: { act, tell, start, zoom, fullscreen },
 *     levels?: string[],          // required when can.zoom is true (>= 2 scopes)
 *     allowedSchemes?: string[],  // URL schemes permitted for Open links
 *     urlValidators?: Record<string, (url: string) => boolean>,
 *     read(scope),                // -> Frame (thou-field-frame/1)
 *     open(mark, event),          // navigation only; no writes
 *     act?(mark, verb),           // required if can.act
 *     tell?(text),                // required if can.tell
 *     start?(text, agent),        // required if can.start
 *     checkRule?(op, payload),    // optional: enforces rules.md (H8.2/H8.7)
 *   }
 */
export function validateAdapter(adapter) {
  if (!adapter || typeof adapter !== "object") throw new TypeError("adapter: expected an object");
  const name = typeof adapter.name === "string" && adapter.name.trim() ? adapter.name.trim() : "";
  if (!name) throw new TypeError("adapter.name: expected a non-empty host name");
  const can = validateCapabilities(adapter.can);
  if (typeof adapter.read !== "function") throw new TypeError("adapter.read: expected a function");
  if (typeof adapter.open !== "function") throw new TypeError("adapter.open: expected a function");
  if (can.act && typeof adapter.act !== "function") throw new TypeError("adapter.act: required when can.act is true");
  if (can.tell && typeof adapter.tell !== "function") throw new TypeError("adapter.tell: required when can.tell is true");
  if (can.start && typeof adapter.start !== "function") throw new TypeError("adapter.start: required when can.start is true");
  if (can.start && typeof adapter.checkRule !== "function") {
    throw new TypeError("adapter.checkRule: required when can.start is true (H8.2/H8.7)");
  }
  if (adapter.checkRule !== undefined && typeof adapter.checkRule !== "function") {
    throw new TypeError("adapter.checkRule: expected a function when provided");
  }
  const levels = Array.isArray(adapter.levels) && adapter.levels.length
    ? adapter.levels.map((l) => String(l || "").trim()).filter(Boolean)
    : ["You"];
  if (can.zoom && levels.length < 2) {
    throw new TypeError("adapter.levels: at least two scopes are required when can.zoom is true");
  }
  const allowedSchemes = Array.isArray(adapter.allowedSchemes) && adapter.allowedSchemes.length
    ? adapter.allowedSchemes.map((s) => String(s).toLowerCase())
    : [...DEFAULT_ALLOWED_SCHEMES];
  if (allowedSchemes.some((s) => DENIED_SCHEME_SET.has(s))) {
    throw new TypeError("adapter.allowedSchemes: denied URL schemes (javascript:, data:, file:, vbscript:, blob:) are never allowed");
  }
  const urlValidators = adapter.urlValidators && typeof adapter.urlValidators === "object"
    ? Object.freeze({ ...adapter.urlValidators })
    : null;
  return Object.freeze({
    name,
    can,
    levels: Object.freeze(levels),
    allowedSchemes: Object.freeze(allowedSchemes),
    urlValidators,
    read: adapter.read,
    open: adapter.open,
    act: can.act ? adapter.act : null,
    tell: can.tell ? adapter.tell : null,
    start: can.start ? adapter.start : null,
    checkRule: adapter.checkRule || null,
  });
}

function nativeContext(entries, memory) {
  list(entries, "contextEntries", 128);
  const contexts = new Map();
  // H1.5: do not inspect or retain cached personal words while memory is off/absent.
  if (memory !== "on") return contexts;
  let size = 0;
  entries.forEach((entry, i) => {
    const path = `contextEntries[${i}]`;
    record(entry, path, ["id", "path", "kind", "text"]);
    const key = id(entry.id, `${path}.id`);
    if (contexts.has(key)) fail(path, "duplicate context identifier");
    if (!["person", "watch"].includes(entry.kind)
        || entry.path !== (entry.kind === "person" ? "me.md" : "watches.md")) {
      fail(path, "expected native person/me.md or watch/watches.md context");
    }
    const words = text(entry.text, `${path}.text`, 65536, { multiline: true });
    size += words.length;
    if (size > 262144) fail("contextEntries", "context exceeds 262144 characters");
    contexts.set(key, { id: key, path: entry.path, kind: entry.kind, text: words });
  });
  return contexts;
}

function evidenceIndex(entries, allowedSchemes, urlValidators) {
  list(entries, "sourceEvidence", 200);
  const sources = new Map();
  const ids = new Set();
  let size = 0;
  entries.forEach((entry, i) => {
    const path = `sourceEvidence[${i}]`;
    record(entry, path, ["id", "name", "url", "title", "read_at"], ["text"]);
    const key = id(entry.id, `${path}.id`);
    if (ids.has(key)) fail(path, "duplicate evidence identifier");
    ids.add(key);
    const name = sourceName(entry.name, `${path}.name`);
    const url = requireSafeUrl(entry.url, `${path}.url`, allowedSchemes, urlValidators);
    text(entry.title, `${path}.title`, 500);
    timestamp(entry.read_at, `${path}.read_at`);
    if (Object.hasOwn(entry, "text")) {
      size += text(entry.text, `${path}.text`, 65536, { multiline: true, empty: true }).length;
      if (size > 1048576) fail("sourceEvidence", "evidence text exceeds 1048576 characters");
    }
    if (!sources.has(name)) sources.set(name, new Set());
    if (sources.get(name).has(url)) fail(path, "duplicate evidence source URL");
    sources.get(name).add(url);
  });
  // Retain attribution and counts only, never raw evidence bodies or titles.
  return sources;
}

/**
 * Validate a parsed five-part briefing (`thou-field-briefing/1`) against
 * host-owned identity, evidence, native context, and adapter URL policy.
 * Throws TypeError on rejection. Returns a deeply frozen, WeakSet-branded
 * session object.
 */
export function validateBriefing(
  input,
  {
    requestId,
    now = Date.now(),
    contextEntries = [],
    memory = "on",
    sourceEvidence = [],
    sourceCoverage,
    allowedSchemes = DEFAULT_ALLOWED_SCHEMES,
    urlValidators = null,
  } = {},
) {
  const readId = id(requestId, "requestId");
  if (typeof now !== "number") fail("now", "expected host epoch milliseconds");
  const readAt = timestamp(now, "now");
  if (!["on", "off", "absent"].includes(memory)) fail("memory", "expected on, off, or absent");
  record(input, "briefing", ["format", "moved", "pull", "missing", "next", "coverage"]);
  if (input.format !== BRIEFING_FORMAT) fail("briefing.format", `expected ${BRIEFING_FORMAT}`);

  const contexts = nativeContext(contextEntries, memory);
  const evidence = evidenceIndex(sourceEvidence, allowedSchemes, urlValidators);
  const ledger = sourceCoverage === undefined ? null : new Map();
  if (ledger) {
    list(sourceCoverage, "sourceCoverage", 40).forEach((source, i) => {
      const path = `sourceCoverage[${i}]`;
      record(source, path, ["name", "status", "detail"]);
      const name = sourceName(source.name, `${path}.name`);
      if (ledger.has(name)) fail(path, "duplicate host coverage source name");
      if (!STATUSES.has(source.status)) fail(`${path}.status`, "unknown coverage status");
      ledger.set(name, { name, status: source.status, detail: text(source.detail, `${path}.detail`, 2000, { multiline: true }) });
    });
    for (const name of evidence.keys()) {
      if (!["read", "partial"].includes(ledger.get(name)?.status)) {
        fail("sourceCoverage", "every evidence source must be marked read or partial in the host ledger");
      }
    }
  }

  function refs(values, path) {
    list(values, path, 16);
    if (memory !== "on" && values.length) fail(path, "context references require memory on");
    const seen = new Set();
    const references = values.map((value) => {
      const key = id(value, path);
      if (seen.has(key)) fail(path, "duplicate context reference");
      if (!contexts.has(key)) fail(path, "unknown context reference");
      seen.add(key);
      return key;
    });
    return { context_refs: references, context: references.map((key) => contexts.get(key)) };
  }

  const ids = new Set();
  const unlinkedMissingSources = [];
  function items(values, path, { allowUnlinked = false } = {}) {
    return list(values, path, MAX_ITEMS).map((value, i) => {
      const at = `${path}[${i}]`;
      record(value, at, ["id", "title", "kind", "source", "change", "why", "context_refs"]);
      const key = id(value.id, `${at}.id`);
      if (ids.has(key)) fail(at, "duplicate item identifier across briefing sections");
      ids.add(key);
      if (ids.size > MAX_ITEMS) fail("briefing", `at most ${MAX_ITEMS} unique items are allowed`);
      if (!KINDS.has(value.kind)) fail(`${at}.kind`, "unknown item kind");
      record(value.source, `${at}.source`, allowUnlinked ? ["name"] : ["name", "url"], allowUnlinked ? ["url"] : []);
      const name = sourceName(value.source.name, `${at}.source.name`);
      let url = null;
      const hasUrl = Object.hasOwn(value.source, "url") && value.source.url !== null && value.source.url !== undefined;
      if (hasUrl || !allowUnlinked) {
        url = requireSafeUrl(value.source.url, `${at}.source.url`, allowedSchemes, urlValidators);
        if (!evidence.get(name)?.has(url)) fail(`${at}.source`, "source name and URL must exactly match host-supplied evidence");
      } else {
        // B6: a blind spot about what was not read may omit source.url, provided
        // source.name names a source disclosed in coverage.
        unlinkedMissingSources.push({ path: `${at}.source`, name });
      }
      return {
        id: key,
        title: text(value.title, `${at}.title`, 280),
        kind: value.kind,
        source: { name, url },
        change: text(value.change, `${at}.change`, 4000, { multiline: true }),
        why: text(value.why, `${at}.why`, 4000, { multiline: true }),
        ...refs(value.context_refs, `${at}.context_refs`),
      };
    });
  }

  record(input.pull, "briefing.pull", ["on_you", "on_others"]);
  const moved = items(input.moved, "briefing.moved");
  const pull = {
    on_you: items(input.pull.on_you, "briefing.pull.on_you"),
    on_others: items(input.pull.on_others, "briefing.pull.on_others"),
  };
  const missing = items(input.missing, "briefing.missing", { allowUnlinked: true });
  let next = null;
  if (input.next !== null) {
    record(input.next, "briefing.next", ["id", "why", "context_refs"]);
    const key = id(input.next.id, "briefing.next.id");
    if (!pull.on_you.some((item) => item.id === key)) {
      fail("briefing.next.id", "the one recommendation must point to an on_you item");
    }
    next = {
      id: key,
      why: text(input.next.why, "briefing.next.why", 4000, { multiline: true }),
      ...refs(input.next.context_refs, "briefing.next.context_refs"),
    };
  }

  record(input.coverage, "briefing.coverage", ["sources", "confidence"]);
  const named = new Set();
  const proposed = list(input.coverage.sources, "briefing.coverage.sources", 40).map((source, i) => {
    const path = `briefing.coverage.sources[${i}]`;
    record(source, path, ["name", "status", "detail"]);
    const name = sourceName(source.name, `${path}.name`);
    if (named.has(name)) fail(path, "duplicate coverage source name");
    named.add(name);
    if (!STATUSES.has(source.status)) fail(`${path}.status`, "unknown coverage status");
    if (ledger) {
      if (ledger.get(name)?.status !== source.status) {
        fail(path, "coverage names and statuses must exactly match the host ledger");
      }
    } else {
      const hasEvidence = evidence.has(name);
      const claimsRead = source.status === "read" || source.status === "partial";
      if (hasEvidence !== claimsRead) {
        fail(path, "coverage read/partial status must agree with host evidence source names");
      }
    }
    return { name, status: source.status, detail: text(source.detail, `${path}.detail`, 2000, { multiline: true }) };
  });
  if (ledger && [...ledger.keys()].some((name) => !named.has(name))) {
    fail("briefing.coverage.sources", "every host coverage source must be disclosed");
  }
  if ([...evidence.keys()].some((name) => !named.has(name))) {
    fail("briefing.coverage.sources", "every supplied evidence source must be disclosed");
  }
  for (const entry of unlinkedMissingSources) {
    if (!named.has(entry.name)) {
      fail(entry.path, "an unlinked missing item must name a source disclosed in coverage");
    }
  }
  const count = sourceEvidence.length;
  const coverage = {
    // Host ledger details and order win; generated text cannot rewrite query depth.
    sources: ledger ? [...ledger.values()] : proposed,
    confidence: text(input.coverage.confidence, "briefing.coverage.confidence", 1000, { multiline: true }),
    evidence_count: count,
    depth: ledger
      ? `Source depth: ${count} host-supplied record${count === 1 ? "" : "s"}; only the scope described in the host coverage details above was checked.`
      : count
        ? `Source depth: ${count} host-supplied record${count === 1 ? "" : "s"} only; no broader source or surrounding-thread coverage is claimed.`
        : "Source depth: no source records were supplied; no sources were read.",
  };
  const result = freeze({ format: BRIEFING_FORMAT, id: readId, read_at: readAt, memory, moved, pull, missing, next, coverage });
  VALIDATED.add(result);
  return result;
}

function requireBriefing(briefing) {
  if (!VALIDATED.has(briefing)) fail("briefing", "use the return value of validateBriefing in this session");
}

function asideFor(briefing, responses) {
  return new Set(
    (Array.isArray(responses) ? responses : [])
      .filter((entry) => entry && entry.read === briefing.id && RESPONSES.has(entry.verb))
      .map((entry) => entry.id),
  );
}

/** Always show this receipt alongside the field; the caller adds read_at. */
export function coverageLine(briefing) {
  requireBriefing(briefing);
  const bare = (text) => String(text).trim().replace(/\.+$/, "");
  const describe = (source) => `${source.name} (${source.status === "unavailable" ? "unavailable; " : ""}${bare(source.detail)})`;
  const names = (statuses) => briefing.coverage.sources.filter((source) => statuses.includes(source.status)).map(describe).join("; ");
  return [
    `Read: ${names(["read"]) || "none listed"}.`,
    `Partly: ${names(["partial"]) || "none listed"}.`,
    `Not read: ${names(["not_read", "unavailable"]) || "none listed"}.`,
    `Confidence: ${bare(briefing.coverage.confidence)}.`,
    briefing.coverage.depth,
  ].join(" ");
}

/**
 * Project a validated briefing into the canonical Field Frame (`thou-field-frame/1`).
 * Never promotes a replacement `next` when the suggested move is set aside (B5).
 */
export function frameFromBriefing(briefing, { responses = [], expanded = false, openLabel = "Open source" } = {}) {
  requireBriefing(briefing);
  const aside = asideFor(briefing, responses);
  const max = expanded === true ? 14 : DEFAULT_FIELD_MAX;
  const nonMissing = [
    ...briefing.pull.on_you.map((item) => ({ item, yours: true, missing: false })),
    ...briefing.pull.on_others.map((item) => ({ item, yours: false, missing: false })),
    ...briefing.moved.map((item) => ({ item, yours: false, missing: false })),
  ];
  const missingEntries = briefing.missing.map((item) => ({ item, yours: false, missing: true }));
  const totalCount = nonMissing.length + missingEntries.length;
  const leftNonMissing = nonMissing.filter(({ item }) => !aside.has(item.id));
  const leftMissing = missingEntries.filter(({ item }) => !aside.has(item.id));
  const lead = leftNonMissing.find(({ item }) => item.id === briefing.next?.id);
  // B5: never replace an answered or absent next with another ring/action target.
  const ordered = lead ? [lead, ...leftNonMissing.filter((entry) => entry !== lead)] : leftNonMissing;
  // B6: brevity never cuts blind spots; missing items do not count toward the cap.
  const nonMissingKept = ordered.slice(0, max);
  const kept = [
    ...nonMissingKept.filter((entry) => entry.yours),
    ...leftMissing,
    ...nonMissingKept.filter((entry) => !entry.yours),
  ];
  const groups = new Map();
  const labelFor = typeof openLabel === "function" ? openLabel : () => openLabel;
  const shapes = kept.map(({ item, yours, missing }, rank) => {
    const group = `source:${item.source.name}`;
    const watch = briefing.memory === "on" && item.context.some((entry) => entry.kind === "watch");
    if (!groups.has(group)) groups.set(group, { id: group, name: item.source.name, watch: false, best: rank, size: 0 });
    const set = groups.get(group);
    set.watch ||= watch;
    const at = set.size++;
    return {
      id: item.id,
      title: item.title,
      kind: item.kind,
      verb: VERB[item.kind],
      where: item.source.name,
      url: item.source.url,
      from: "read",
      open: item.source.url ? labelFor(item) : null,
      rank,
      of: kept.length,
      group,
      watch,
      at,
      form: missing ? "stuck" : FORM[item.kind],
      yours,
      missing,
      next: item.id === lead?.item.id,
      detail: item,
    };
  });
  const sourceNames = (statuses) =>
    briefing.coverage.sources.filter((source) => statuses.includes(source.status)).map((source) => source.name);
  const receipt = `${coverageLine(briefing)} Read at ${briefing.read_at}.`;
  return {
    format: FRAME_FORMAT,
    memory: briefing.memory,
    max,
    focus: null,
    shapes,
    groups: [...groups.values()],
    orbits: [],
    coverage: {
      checked: sourceNames(["read"]),
      partial: sourceNames(["partial"]),
      missed: sourceNames(["not_read", "unavailable"]),
      receipt,
    },
    quiet: shapes.length
      ? null
      : `${totalCount ? "All items in this read have been set aside; no replacement was selected." : "Nothing found in what was read."} ${coverageLine(briefing)}`,
    stale: null,
  };
}

/**
 * Six sections in contract order (pull has two directions). items always holds
 * full normalized items, never strings. Empty sections carry a bounded note.
 */
export function textSections(briefing, { responses = [] } = {}) {
  requireBriefing(briefing);
  const aside = asideFor(briefing, responses);
  const section = (heading, values) => {
    const items = values.filter((item) => !aside.has(item.id));
    return {
      heading,
      items,
      ...(items.length
        ? {}
        : {
            note: values.length
              ? "The items in this section were set aside for this read."
              : "No items were returned in this section of the bounded read.",
          }),
    };
  };
  const lead = briefing.next && !aside.has(briefing.next.id)
    ? briefing.pull.on_you.find((item) => item.id === briefing.next.id)
    : null;
  return [
    section("What moved", briefing.moved),
    section("Where the pull is: on you", briefing.pull.on_you),
    section("Where the pull is: on others", briefing.pull.on_others),
    section("What is missing", briefing.missing),
    {
      heading: "What to do next",
      items: lead ? [lead] : [],
      recommendation: lead ? briefing.next : null,
      ...(!lead
        ? {
            note: briefing.next
              ? "The one suggested move was set aside for this read; no replacement was selected."
              : "No next move was proposed from the supplied evidence.",
          }
        : {}),
    },
    { heading: "Coverage", items: [], note: coverageLine(briefing) },
  ];
}
