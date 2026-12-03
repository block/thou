// Thou for Buzz: API v1 local-folder host over the standalone Field engine.
// Exports inject and apply only. Every string is rendered as text.
import { coverageLine, projectBriefing, textSections } from "./briefing.js";
import { createController } from "./controller.js";
import { BUZZ_STYLE_CSS } from "./styles.js";
import { mountField } from "../../field/engine.js";

const BUZZ_LINK = /^buzz:\/\/message\?channel=([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})&id=([0-9a-fA-F]{64})$/;
const ALLOWED_SCHEMES = Object.freeze(["https:", "buzz:"]);
const CAPABILITIES = Object.freeze({
  act: true,
  tell: false,
  start: false,
  zoom: false,
  fullscreen: false,
});

export const inject = ["react", "pages", "host", "relay", "navigation", "agents"];

export function apply(ctx) {
  const React = ctx.react;
  const h = React.createElement;
  const controller = createController(ctx);
  let styleEl = null;

  if (typeof document !== "undefined" && document.head) {
    styleEl = document.createElement("style");
    styleEl.setAttribute("data-thou-buzz", "1");
    styleEl.textContent = BUZZ_STYLE_CSS;
    document.head.appendChild(styleEl);
  }

  async function openSourceUrl(url, event, setNavError) {
    const match = typeof url === "string" ? BUZZ_LINK.exec(url) : null;
    if (!match) return;
    event?.preventDefault?.();
    const captured = controller.readScope();
    const conn = ctx.relay?.snapshot?.();
    if (!conn || conn.status !== "ready" || !conn.session?.viewer || !conn.origin
        || typeof ctx.navigation?.open !== "function") {
      setNavError("Connect to Buzz to open this message in classic Buzz.");
      return;
    }
    if (!captured || conn.session.viewer !== captured.viewer || conn.origin !== captured.origin
        || conn.scope !== captured.scope || conn.generation !== captured.generation) {
      setNavError("Buzz account, community, or connection changed since this read. Refresh before opening.");
      return;
    }
    try {
      const result = await ctx.navigation.open({
        version: 1,
        kind: "conversation",
        scope: { viewer: captured.viewer, communityOrigin: captured.origin },
        channelId: match[1],
        messageId: match[2],
      });
      if (!result || result.status !== "opened") {
        setNavError("Buzz could not open this conversation. Check channel access and try again.");
      } else {
        setNavError(null);
      }
    } catch {
      setNavError("Buzz could not open this conversation. Try again.");
    }
  }

  function FieldSurface({ briefing, responses, expanded, busy, onRespond, onReadAsText, onOpenUrl }) {
    const hostRef = React.useRef(null);
    const engineRef = React.useRef(null);
    const handlersRef = React.useRef({});

    handlersRef.current = {
      act(item, verb) {
        return onRespond(item.id, verb);
      },
      openItem(item, event) {
        if (typeof item?.url === "string" && item.url.startsWith("buzz://")) {
          void onOpenUrl(item.url, event);
        }
      },
      onReadAsText,
    };

    React.useEffect(() => {
      const node = hostRef.current;
      if (!node) return undefined;
      const engine = mountField(node, {
        hostName: "Buzz",
        allowedSchemes: ALLOWED_SCHEMES,
        can: CAPABILITIES,
      });
      engineRef.current = engine;
      return () => {
        engineRef.current = null;
        engine.destroy();
      };
    }, []);

    React.useEffect(() => {
      const engine = engineRef.current;
      if (!engine || !briefing) return;
      const projected = projectBriefing(briefing, {
        responses,
        expanded,
        openLabel: (item) => (typeof item?.source?.url === "string" && item.source.url.startsWith("buzz://") ? "Open in Buzz" : "Open source"),
      });
      const receipt = `${coverageLine(briefing)} Read at ${briefing.read_at}.`;
      const model = {
        ...projected,
        memory: briefing.memory,
        coverage: { ...projected.coverage, receipt },
      };
      engine.update(
        model,
        {
          act: (item, verb) => handlersRef.current.act(item, verb),
          openItem: (item, event) => handlersRef.current.openItem(item, event),
          onReadAsText: () => handlersRef.current.onReadAsText(),
        },
        { busy: !!busy, allowedSchemes: ALLOWED_SCHEMES },
      );
    }, [briefing, responses, expanded, busy]);

    return h("div", { className: "thou-buzz-field-host", ref: hostRef });
  }

  function SourceAnchor({ url, label, onOpenUrl }) {
    const isBuzz = typeof url === "string" && BUZZ_LINK.test(url);
    return h(
      "a",
      {
        className: "thou-buzz-link",
        href: url,
        target: isBuzz ? undefined : "_blank",
        rel: isBuzz ? undefined : "noopener noreferrer",
        onClick: isBuzz ? (event) => void onOpenUrl(url, event) : undefined,
      },
      label || (isBuzz ? "Open in Buzz" : "Open source"),
    );
  }

  function TextBriefing({ briefing, responses, onRespond, onOpenUrl }) {
    const sections = textSections(briefing, { responses });
    return h(
      "div",
      { className: "thou-buzz-text" },
      h("div", { className: "thou-buzz-meta" }, `Read at ${briefing.read_at} · Memory: ${briefing.memory}`),
      sections.map((section) =>
        h(
          "section",
          { key: section.heading, className: "thou-buzz-section" },
          h("h2", null, section.heading),
          section.note ? h("div", { className: "thou-buzz-meta" }, section.note) : null,
          section.recommendation
            ? h(
                "div",
                { className: "thou-buzz-item" },
                h("div", { className: "thou-buzz-meta" }, "Why this next move"),
                h("div", null, section.recommendation.why),
                section.recommendation.context.length
                  ? h(
                      "div",
                      { className: "thou-buzz-meta" },
                      `Context: ${section.recommendation.context.map((entry) => `${entry.path}: ${entry.text}`).join(" | ")}`,
                    )
                  : null,
              )
            : null,
          section.items.map((item) =>
            h(
              "article",
              { key: item.id, className: "thou-buzz-item" },
              h("div", { className: "thou-buzz-item-title" }, item.title),
              h("div", { className: "thou-buzz-meta" }, `${item.kind} · ${item.source.name}`),
              h("div", null, item.change),
              h("div", { className: "thou-buzz-meta" }, item.why),
              item.context.length
                ? h(
                    "div",
                    { className: "thou-buzz-meta" },
                    `Grounded in: ${item.context.map((entry) => `${entry.path}: ${entry.text}`).join(" | ")}`,
                  )
                : null,
              h(
                "div",
                { className: "thou-buzz-row" },
                item.source.url
                  ? h(SourceAnchor, {
                      url: item.source.url,
                      label: BUZZ_LINK.test(item.source.url) ? "Open in Buzz" : "Open source",
                      onOpenUrl,
                    })
                  : h("span", { className: "thou-buzz-meta" }, "No source link (blind spot)"),
                briefing.next?.id === item.id
                  ? [
                      h("button", { key: "acted", type: "button", className: "thou-buzz-btn", onClick: () => onRespond(item.id, "acted") }, "Done"),
                      h("button", { key: "deferred", type: "button", className: "thou-buzz-btn", onClick: () => onRespond(item.id, "deferred") }, "Later"),
                      h("button", { key: "dismissed", type: "button", className: "thou-buzz-btn", onClick: () => onRespond(item.id, "dismissed") }, "Ignore"),
                    ]
                  : null,
              ),
            ),
          ),
        ),
      ),
    );
  }

  function ThouPage() {
    const [state, setState] = React.useState(() => controller.snapshot());
    const [agentPubkey, setAgentPubkey] = React.useState("");
    const [instruction, setInstruction] = React.useState("");
    const [startText, setStartText] = React.useState("");
    const [viewMode, setViewMode] = React.useState("field");
    const [expanded, setExpanded] = React.useState(false);
    const [navError, setNavError] = React.useState(null);

    React.useEffect(() => {
      const snap = controller.snapshot();
      setState(snap);
      const stop = controller.subscribe(() => setState(controller.snapshot()));
      if (!snap.root && !snap.busy) void controller.connect();
      return stop;
    }, []);

    React.useEffect(() => {
      if (!state.agents.length) {
        if (agentPubkey) setAgentPubkey("");
      } else if (!state.agents.some((agent) => agent.pubkey === agentPubkey)) {
        setAgentPubkey(state.agents[0].pubkey);
      }
    }, [state.agents, agentPubkey]);

    const onOpenUrl = (url, event) => openSourceUrl(url, event, setNavError);
    const memory = state.native?.memory || null;
    const busy = !!state.busy;

    return h(
      "div",
      { className: "thou-buzz-root" },
      // Store header bar: auto-mounts S1.1 ($ME_HOME else ~/.me) and displays the path (H1.8)
      h(
        "div",
        { className: "thou-buzz-bar" },
        h("span", { className: "thou-buzz-title" }, "Thou"),
        h(
          "span",
          { className: "thou-buzz-pill", title: "Resolved store location (S1.1: $ME_HOME or ~/.me)" },
          state.root ? `store: ${state.root}` : "store: $ME_HOME or ~/.me",
        ),
        !state.root
          ? h(
              "button",
              {
                type: "button",
                className: "thou-buzz-btn thou-buzz-btn-primary",
                disabled: busy,
                onClick: () => void controller.connect(),
              },
              "Mount store",
            )
          : null,
        state.root
          ? h("button", { type: "button", className: "thou-buzz-btn", disabled: busy, onClick: () => void controller.checkStatus() }, "Status")
          : null,
        state.root
          ? h("button", { type: "button", className: "thou-buzz-btn", disabled: busy, onClick: () => controller.disconnect() }, "Disconnect")
          : null,
        memory ? h("span", { className: "thou-buzz-pill" }, `memory: ${memory}`) : null,
        state.native?.revision ? h("span", { className: "thou-buzz-pill" }, `rev: ${state.native.revision}`) : null,
        state.root && (memory === "on" || memory === "off")
          ? h(
              "button",
              {
                type: "button",
                className: "thou-buzz-btn",
                disabled: busy,
                onClick: () => void controller.policy(memory === "on" ? "off" : "on"),
              },
              memory === "on" ? "Turn memory off" : "Turn memory on",
            )
          : null,
        state.root && (memory === "on" || memory === "off")
          ? h(
              "button",
              {
                type: "button",
                className: "thou-buzz-btn",
                disabled: busy,
                onClick: () => (state.context ? controller.closeContext() : void controller.inspectContext()),
              },
              state.context ? "Close context" : "Context & proposals",
            )
          : null,
      ),

      // Briefing request bar (explicit prepare -> preview -> send)
      state.root
        ? h(
            "div",
            { className: "thou-buzz-bar" },
            h(
              "select",
              {
                className: "thou-buzz-select",
                value: agentPubkey,
                "aria-label": "Managed agent",
                disabled: busy || !state.agents.length,
                onChange: (event) => setAgentPubkey(event.target.value),
              },
              state.agents.length
                ? state.agents.map((agent) => h("option", { key: agent.pubkey, value: agent.pubkey }, agent.name || agent.pubkey.slice(0, 12)))
                : h("option", { value: "" }, "No owned managed agents"),
            ),
            h("input", {
              className: "thou-buzz-input",
              type: "text",
              value: instruction,
              placeholder: "Optional current instruction for this bounded briefing",
              "aria-label": "Current instruction",
              onChange: (event) => setInstruction(event.target.value),
            }),
            h(
              "button",
              {
                type: "button",
                className: "thou-buzz-btn",
                disabled: busy || !agentPubkey,
                onClick: () => void controller.prepare(agentPubkey, instruction),
              },
              state.busy === "prepare" ? "Preparing…" : "Prepare briefing",
            ),
            state.briefing
              ? h(
                  "button",
                  {
                    type: "button",
                    className: "thou-buzz-btn",
                    onClick: () => setViewMode((m) => (m === "field" ? "text" : "field")),
                  },
                  viewMode === "field" ? "Read as text" : "Back to Field",
                )
              : null,
            state.briefing && viewMode === "field"
              ? h(
                  "button",
                  {
                    type: "button",
                    className: "thou-buzz-btn",
                    onClick: () => setExpanded((v) => !v),
                  },
                  expanded ? "Show 5 marks" : "Show up to 14",
                )
              : null,
            state.responses.length
              ? h(
                  "button",
                  {
                    type: "button",
                    className: "thou-buzz-btn",
                    onClick: () => controller.clearResponses(),
                  },
                  `Clear responses (${state.responses.length})`,
                )
              : null,
          )
        : null,

      // Honest errors, notices, and receipts
      state.error ? h("div", { className: "thou-buzz-banner thou-buzz-error", role: "alert" }, state.error) : null,
      navError ? h("div", { className: "thou-buzz-banner thou-buzz-error", role: "alert" }, navError) : null,
      state.notice ? h("div", { className: "thou-buzz-banner thou-buzz-notice", role: "status" }, state.notice) : null,
      state.receipt
        ? h(
            "div",
            { className: "thou-buzz-banner thou-buzz-notice" },
            `Receipt (${state.receipt.kind}${state.receipt.operation ? `:${state.receipt.operation}` : ""}) at ${state.receipt.at}${state.receipt.message ? ` — ${state.receipt.message}` : ""}`,
          )
        : null,

      // Explicit store start panel when store is absent
      state.root && memory === "absent"
        ? h(
            "section",
            { className: "thou-buzz-panel" },
            h("h2", null, "Start public thou store"),
            h("div", { className: "thou-buzz-meta" }, `No store exists at ${state.root}. Starting one requires your own words and explicit approval.`),
            h("textarea", {
              className: "thou-buzz-textarea",
              value: startText,
              placeholder: "Write your own initial me.md text…",
              "aria-label": "Initial store text",
              onChange: (event) => setStartText(event.target.value),
            }),
            h(
              "div",
              { className: "thou-buzz-row" },
              h(
                "button",
                {
                  type: "button",
                  className: "thou-buzz-btn thou-buzz-btn-primary",
                  disabled: busy || !startText.trim(),
                  onClick: () => void controller.start(startText),
                },
                "Approve and start store",
              ),
            ),
          )
        : null,

      // Explicit context & pending proposals inspection sheet
      state.context
        ? h(
            "section",
            { className: "thou-buzz-panel" },
            h("h2", null, `Store context (${state.context.memory})`),
            state.context.entries.length
              ? h(
                  "ul",
                  { className: "thou-buzz-list" },
                  state.context.entries.map((entry) =>
                    h("li", { key: entry.id }, `${entry.path} (${entry.kind}): ${entry.text}`),
                  ),
                )
              : h("div", { className: "thou-buzz-meta" }, "No personal entries loaded."),
            h("h3", null, "Pending proposals"),
            state.proposals?.proposals?.length
              ? state.proposals.proposals.map((proposal) =>
                  h(
                    "div",
                    { key: proposal.id, className: "thou-buzz-item" },
                    h("div", { className: "thou-buzz-meta" }, `${proposal.id} → ${proposal.target}`),
                    h("pre", { className: "thou-buzz-pre" }, proposal.body),
                    h(
                      "div",
                      { className: "thou-buzz-row" },
                      h(
                        "button",
                        {
                          type: "button",
                          className: "thou-buzz-btn thou-buzz-btn-primary",
                          disabled: busy,
                          onClick: () => void controller.decide(proposal, "accept"),
                        },
                        "Approve & accept",
                      ),
                      h(
                        "button",
                        {
                          type: "button",
                          className: "thou-buzz-btn",
                          disabled: busy,
                          onClick: () => void controller.decide(proposal, "refuse"),
                        },
                        "Refuse",
                      ),
                    ),
                  ),
                )
              : h("div", { className: "thou-buzz-meta" }, "No pending proposals."),
          )
        : null,

      // Explicit send preview panel (no background send)
      state.preview
        ? h(
            "section",
            { className: "thou-buzz-panel" },
            h("h2", null, `Review before sending to ${state.preview.agent.name || state.preview.agent.pubkey.slice(0, 12)}`),
            h("div", { className: "thou-buzz-meta" }, state.preview.providerNotice),
            h("div", { className: "thou-buzz-meta" }, `Memory: ${state.preview.memory} · Native entries: ${state.preview.entries.length} · Mention headers: ${state.preview.evidence.length} · Expires: ${state.preview.expires_at}`),
            h("pre", { className: "thou-buzz-pre" }, state.preview.message),
            h(
              "ul",
              { className: "thou-buzz-list" },
              state.preview.evidence.map((ev) =>
                h("li", { key: ev.id }, `${ev.name}: ${ev.title} (${ev.url})`),
              ),
            ),
            h(
              "div",
              { className: "thou-buzz-row" },
              h(
                "button",
                {
                  type: "button",
                  className: "thou-buzz-btn thou-buzz-btn-primary",
                  disabled: busy,
                  onClick: () => void controller.send(state.preview.id),
                },
                "Approve & Send",
              ),
              h("button", { type: "button", className: "thou-buzz-btn", disabled: busy, onClick: () => controller.cancel() }, "Cancel"),
            ),
          )
        : null,

      // Pending agent response panel
      state.pending
        ? h(
            "section",
            { className: "thou-buzz-panel" },
            h("h2", null, `Waiting on ${state.pending.agent.name || state.pending.agent.pubkey.slice(0, 12)}`),
            h("div", { className: "thou-buzz-meta" }, `Request ${state.pending.id} · Expires ${state.pending.expires_at}`),
            h(
              "div",
              { className: "thou-buzz-row" },
              h("button", { type: "button", className: "thou-buzz-btn", onClick: () => controller.cancel() }, "Cancel locally"),
            ),
          )
        : null,

      // Main briefing stage: standalone Field engine or six-section text view
      state.briefing
        ? h(
            "div",
            { className: "thou-buzz-stage" },
            viewMode === "field"
              ? h(FieldSurface, {
                  briefing: state.briefing,
                  responses: state.responses,
                  expanded,
                  busy,
                  onRespond: (id, verb) => controller.respond(id, verb),
                  onReadAsText: () => setViewMode("text"),
                  onOpenUrl,
                })
              : h(TextBriefing, {
                  briefing: state.briefing,
                  responses: state.responses,
                  onRespond: (id, verb) => controller.respond(id, verb),
                  onOpenUrl,
                }),
            h("div", { className: "thou-buzz-receipt" }, `${coverageLine(state.briefing)} Read at ${state.briefing.read_at}.`),
          )
        : h(
            "div",
            { className: "thou-buzz-panel" },
            h(
              "div",
              { className: "thou-buzz-meta" },
              state.root
                ? "Mounted. Inspect context & proposals, or select a managed agent and click Prepare briefing to review before sending."
                : "Mounting your thou store from $ME_HOME or ~/.me (H1.1 / S1.1). Nothing is created or sent automatically.",
            ),
          ),
    );
  }

  const stopPage = ctx.pages?.register?.({ id: "home", title: "Thou", primary: true, component: ThouPage });

  return () => {
    try { if (typeof stopPage === "function") stopPage(); } catch { /* Already detached. */ }
    try { styleEl?.remove?.(); } catch { /* Already detached. */ }
    styleEl = null;
    controller.dispose();
  };
}
