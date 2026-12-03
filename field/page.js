// Standalone local browser surface for Field over thou.
// Uses the canonical field/adapter.js validator and field/engine.js renderer.
// Capabilities: act only (session-only B5 host state, inspectable & clearable);
// zoom, start, tell, and fullscreen are disabled (fail closed).
import {
  coverageLine,
  frameFromBriefing,
  safeSourceUrl,
  textSections,
  validateAdapter,
  validateBriefing,
} from "./adapter.js";
import { mountField } from "./engine.js";

const STANDALONE_SCHEMES = Object.freeze(["https:", "http:"]);

function validateBundle(bundle) {
  if (!bundle || typeof bundle !== "object") {
    throw new TypeError("Standalone Field expects a briefing bundle object.");
  }
  const nowMs = typeof bundle.now === "number"
    ? bundle.now
    : typeof bundle.now === "string"
      ? Date.parse(bundle.now)
      : Date.now();
  return validateBriefing(bundle.briefing, {
    requestId: bundle.requestId || "local-read",
    now: Number.isFinite(nowMs) ? nowMs : Date.now(),
    memory: bundle.memory || "on",
    contextEntries: Array.isArray(bundle.contextEntries) ? bundle.contextEntries : [],
    sourceEvidence: Array.isArray(bundle.sourceEvidence) ? bundle.sourceEvidence : [],
    sourceCoverage: bundle.sourceCoverage,
    allowedSchemes: STANDALONE_SCHEMES,
  });
}

export function createStandaloneAdapter(rawBundle) {
  const briefing = validateBundle(rawBundle);
  // Session-only B5 host state: never writes to the thou store or browser storage.
  let responses = [];

  const adapter = validateAdapter({
    name: "thou",
    can: { act: true, tell: false, start: false, zoom: false, fullscreen: false },
    levels: ["You"],
    allowedSchemes: STANDALONE_SCHEMES,
    read() {
      return frameFromBriefing(briefing, { responses });
    },
    open(mark) {
      const valid = safeSourceUrl(mark?.url, STANDALONE_SCHEMES);
      if (valid && typeof window !== "undefined" && typeof window.open === "function") {
        window.open(valid, "_blank", "noopener,noreferrer");
      }
    },
    act(mark, verb) {
      if (!mark || briefing.next?.id !== mark.id) return false;
      if (!["acted", "deferred", "dismissed"].includes(verb)) return false;
      const entry = { read: briefing.id, id: mark.id, verb, at: new Date().toISOString() };
      responses = [...responses.filter((r) => r.id !== mark.id), entry];
      return true;
    },
  });

  return {
    adapter,
    briefing,
    getResponses() { return responses.map((r) => ({ ...r })); },
    clearResponses() { responses = []; },
    sections() { return textSections(briefing, { responses }); },
    receipt() { return `${coverageLine(briefing)} Read at ${briefing.read_at}.`; },
  };
}

export function start(container, rawBundle) {
  const doc = container.ownerDocument;
  const host = createStandaloneAdapter(rawBundle);
  let textOpen = false;

  const fieldWrap = doc.createElement("div");
  fieldWrap.className = "thou-field-root";
  fieldWrap.style.height = "100%";

  const textDrawer = doc.createElement("div");
  textDrawer.className = "thou-standalone-text";
  textDrawer.hidden = true;

  container.replaceChildren(fieldWrap, textDrawer);

  const engine = mountField(fieldWrap, {
    hostName: host.adapter.name,
    can: host.adapter.can,
    levels: host.adapter.levels,
    allowedSchemes: host.adapter.allowedSchemes,
  });

  function renderText() {
    textDrawer.replaceChildren();
    const header = doc.createElement("div");
    header.className = "thou-standalone-head";

    const backBtn = doc.createElement("button");
    backBtn.type = "button";
    backBtn.textContent = "Back to Field";
    backBtn.addEventListener("click", () => {
      textOpen = false;
      sync();
    });
    header.appendChild(backBtn);

    const responses = host.getResponses();
    if (responses.length) {
      const clearBtn = doc.createElement("button");
      clearBtn.type = "button";
      clearBtn.textContent = `Clear session responses (${responses.length})`;
      clearBtn.addEventListener("click", () => {
        host.clearResponses();
        sync();
      });
      header.appendChild(clearBtn);
    }

    const meta = doc.createElement("span");
    meta.className = "thou-standalone-meta";
    meta.textContent = `Read at ${host.briefing.read_at} · Memory: ${host.briefing.memory}`;
    header.appendChild(meta);
    textDrawer.appendChild(header);

    if (host.briefing.memory === "off") {
      const memNotice = doc.createElement("p");
      memNotice.className = "thou-standalone-note";
      memNotice.textContent = "Memory is off — aims and watches were not read.";
      textDrawer.appendChild(memNotice);
    }

    for (const sec of host.sections()) {
      const section = doc.createElement("section");
      section.className = "thou-standalone-sec";
      const h2 = doc.createElement("h2");
      h2.textContent = sec.heading;
      section.appendChild(h2);

      if (sec.note) {
        const note = doc.createElement("p");
        note.className = "thou-standalone-note";
        note.textContent = sec.note;
        section.appendChild(note);
      }
      if (sec.recommendation) {
        const rec = doc.createElement("p");
        rec.className = "thou-standalone-note";
        rec.textContent = `Why next: ${sec.recommendation.why}`;
        section.appendChild(rec);
      }
      for (const item of sec.items) {
        const card = doc.createElement("article");
        card.className = "thou-standalone-card";
        const title = doc.createElement("div");
        title.className = "thou-standalone-title";
        title.textContent = item.title;
        const detail = doc.createElement("div");
        detail.className = "thou-standalone-meta";
        detail.textContent = `${item.kind} · ${item.source.name} — ${item.change}`;
        const why = doc.createElement("div");
        why.className = "thou-standalone-note";
        why.textContent = item.why;
        card.append(title, detail, why);

        const validUrl = safeSourceUrl(item.source.url, host.adapter.allowedSchemes);
        if (validUrl) {
          const link = doc.createElement("a");
          link.href = validUrl;
          link.target = "_blank";
          link.rel = "noopener noreferrer";
          link.textContent = "Open source";
          card.appendChild(link);
        }
        section.appendChild(card);
      }
      textDrawer.appendChild(section);
    }
  }

  function sync() {
    fieldWrap.hidden = textOpen;
    textDrawer.hidden = !textOpen;
    if (textOpen) {
      renderText();
      return;
    }
    const frame = host.adapter.read("You");
    engine.update(frame, {
      act(mark, verb) {
        const ok = host.adapter.act(mark, verb);
        if (ok) sync();
        return ok;
      },
      openItem(mark, event) {
        if (event) event.preventDefault();
        host.adapter.open(mark, event);
      },
      onReadAsText() {
        textOpen = true;
        sync();
      },
    });
  }

  sync();
  return {
    sync,
    destroy() { engine.destroy(); },
  };
}
