// Buzz host shell styles + standalone Field engine styles.
// Uses Buzz host CSS variables with safe light/dark fallbacks.
import { FIELD_CSS } from "../../field/styles.js";

const SHELL_CSS = [
  ".thou-buzz-root{display:flex;flex-direction:column;min-height:100%;height:100%;background:var(--bg-primary,#f9f8f6);color:var(--text-primary,#1a1917);font:400 0.875rem/1.45 var(--font-sans,ui-sans-serif,system-ui,-apple-system,sans-serif)}",
  ".thou-buzz-bar{display:flex;flex-wrap:wrap;align-items:center;gap:8px;padding:10px 14px;border-bottom:1px solid var(--border-subtle,rgba(26,25,23,.12));background:var(--bg-secondary,transparent)}",
  ".thou-buzz-title{font-weight:600;margin-right:4px}",
  ".thou-buzz-input{min-width:220px;flex:1 1 240px;padding:6px 10px;border:1px solid var(--border-subtle,rgba(26,25,23,.2));border-radius:6px;background:var(--bg-primary,#fff);color:inherit;font:inherit}",
  ".thou-buzz-select{padding:6px 8px;border:1px solid var(--border-subtle,rgba(26,25,23,.2));border-radius:6px;background:var(--bg-primary,#fff);color:inherit;font:inherit}",
  ".thou-buzz-btn{padding:6px 11px;border:1px solid var(--border-subtle,rgba(26,25,23,.22));border-radius:6px;background:transparent;color:inherit;font:inherit;cursor:pointer}",
  ".thou-buzz-btn:hover:not(:disabled){border-color:var(--accent,#002fa7);color:var(--accent,#002fa7)}",
  ".thou-buzz-btn:disabled{opacity:.45;cursor:default}",
  ".thou-buzz-btn-primary{border-color:var(--accent,#002fa7);background:var(--accent,#002fa7);color:#fff}",
  ".thou-buzz-btn-primary:hover:not(:disabled){opacity:.9;color:#fff}",
  ".thou-buzz-pill{padding:2px 8px;border-radius:999px;font:400 0.75rem/1.5 var(--font-mono,ui-monospace,monospace);border:1px solid var(--border-subtle,rgba(26,25,23,.18));color:var(--text-secondary,#555)}",
  ".thou-buzz-banner{margin:8px 14px 0;padding:8px 12px;border-radius:6px;font-size:0.8125rem;white-space:pre-wrap}",
  ".thou-buzz-error{border:1px solid rgba(180,40,35,.35);background:rgba(180,40,35,.08)}",
  ".thou-buzz-notice{border:1px solid var(--border-subtle,rgba(26,25,23,.16));background:var(--bg-secondary,rgba(26,25,23,.03))}",
  ".thou-buzz-panel{margin:10px 14px;padding:12px 14px;border:1px solid var(--border-subtle,rgba(26,25,23,.16));border-radius:8px;background:var(--bg-secondary,rgba(26,25,23,.02));display:flex;flex-direction:column;gap:10px}",
  ".thou-buzz-panel h2,.thou-buzz-panel h3{margin:0;font-size:0.9375rem;font-weight:600}",
  ".thou-buzz-textarea{width:100%;min-height:72px;padding:8px 10px;border:1px solid var(--border-subtle,rgba(26,25,23,.2));border-radius:6px;background:var(--bg-primary,#fff);color:inherit;font:inherit;box-sizing:border-box}",
  ".thou-buzz-row{display:flex;flex-wrap:wrap;align-items:center;gap:8px}",
  ".thou-buzz-pre{margin:0;padding:8px 10px;border-radius:6px;background:var(--bg-primary,rgba(0,0,0,.04));font:400 0.75rem/1.45 var(--font-mono,ui-monospace,monospace);white-space:pre-wrap;word-break:break-word;max-height:220px;overflow:auto}",
  ".thou-buzz-list{margin:0;padding-left:18px;display:flex;flex-direction:column;gap:6px}",
  ".thou-buzz-stage{position:relative;flex:1 1 auto;min-height:420px;display:flex;flex-direction:column}",
  ".thou-buzz-field-host{position:relative;flex:1 1 auto;min-height:420px}",
  ".thou-buzz-text{padding:16px 20px 28px;max-width:760px;display:flex;flex-direction:column;gap:18px;overflow:auto}",
  ".thou-buzz-section{display:flex;flex-direction:column;gap:8px}",
  ".thou-buzz-section h2{margin:0;font-size:0.8125rem;text-transform:uppercase;letter-spacing:.05em;color:var(--text-secondary,#666)}",
  ".thou-buzz-item{padding:10px 12px;border:1px solid var(--border-subtle,rgba(26,25,23,.14));border-radius:8px;display:flex;flex-direction:column;gap:4px}",
  ".thou-buzz-item-title{font-weight:600}",
  ".thou-buzz-meta{font:400 0.75rem/1.4 var(--font-mono,ui-monospace,monospace);color:var(--text-secondary,#666)}",
  ".thou-buzz-link{color:var(--accent,#002fa7);text-decoration:underline;cursor:pointer}",
  ".thou-buzz-receipt{padding:8px 14px;border-top:1px solid var(--border-subtle,rgba(26,25,23,.12));font:400 0.75rem/1.45 var(--font-mono,ui-monospace,monospace);color:var(--text-secondary,#666)}",
].join("\n");

export const BUZZ_STYLE_CSS = `${FIELD_CSS}\n${SHELL_CSS}`;
