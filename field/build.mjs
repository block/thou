// Builds one self-contained standalone page, dist/field.html, that draws any
// thou-field-briefing/1 bundle as a Field. Zero external packages, zero host code.
//   node field/build.mjs [briefing.json] [--out /path/to/field.html]

import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { FIELD_CSS } from "./styles.js";
import { validateBriefing } from "./adapter.js";

const here = dirname(fileURLToPath(import.meta.url));
const STANDALONE_SCHEMES = Object.freeze(["https:", "http:"]);

function stripModuleBoilerplate(code, localImports) {
  let out = code;
  for (const spec of localImports) {
    out = out.replace(new RegExp(`^import\\s+[\\s\\S]*?from\\s+["']${spec}["'];?\\s*$`, "gm"), "");
  }
  out = out.replace(/^export\s+\{[\s\S]*?\}\s*(?:from\s+["'][^"']+["'])?;?\s*$/gm, "");
  out = out.replace(/^export\s+(?=(?:const|let|var|function|async\s+function|class)\b)/gm, "");
  return out;
}

export function buildStandaloneHtml({
  briefingPath = join(here, "fixtures/briefing.json"),
  outPath = join(here, "dist/field.html"),
} = {}) {
  const bundleData = JSON.parse(readFileSync(briefingPath, "utf8"));
  const nowMs = typeof bundleData.now === "number"
    ? bundleData.now
    : typeof bundleData.now === "string"
      ? Date.parse(bundleData.now)
      : Date.now();
  // Fail fast at build time if the input violates thou-field-briefing/1.
  validateBriefing(bundleData.briefing, {
    requestId: bundleData.requestId || "local-read",
    now: Number.isFinite(nowMs) ? nowMs : Date.now(),
    memory: bundleData.memory || "on",
    contextEntries: Array.isArray(bundleData.contextEntries) ? bundleData.contextEntries : [],
    sourceEvidence: Array.isArray(bundleData.sourceEvidence) ? bundleData.sourceEvidence : [],
    sourceCoverage: bundleData.sourceCoverage,
    allowedSchemes: STANDALONE_SCHEMES,
  });

  const stylesCode = readFileSync(join(here, "styles.js"), "utf8");
  const adapterCode = readFileSync(join(here, "adapter.js"), "utf8");
  const engineCode = readFileSync(join(here, "engine.js"), "utf8");
  const pageCode = readFileSync(join(here, "page.js"), "utf8");

  const bundle = [
    "// Bundled from field/styles.js, field/adapter.js, field/engine.js, field/page.js",
    stripModuleBoilerplate(stylesCode, []),
    stripModuleBoilerplate(adapterCode, []),
    stripModuleBoilerplate(engineCode, ["./adapter.js", "./styles.js"]),
    stripModuleBoilerplate(pageCode, ["./engine.js", "./adapter.js"]),
    `start(document.getElementById("root"), ${JSON.stringify(bundleData).replace(/</g, "\\u003c")});`,
  ].join("\n\n");

  const html = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>thou: your briefing as a field</title>
<style>
html,body{margin:0;height:100%}
#root{position:fixed;inset:0}
${FIELD_CSS}
.thou-standalone-text{position:fixed;inset:0;overflow:auto;padding:24px;background:var(--paper,#fff);color:var(--ink-strong,#000);font:0.9375rem/1.55 var(--font-sans,system-ui,sans-serif)}
.thou-standalone-head{display:flex;flex-wrap:wrap;align-items:center;gap:10px;margin-bottom:20px}
.thou-standalone-head button{all:unset;cursor:pointer;padding:6px 12px;border-radius:999px;border:1px solid var(--ink3,#666);color:var(--ink-strong,#000);font:500 0.75rem/1 var(--font-sans,system-ui,sans-serif)}
.thou-standalone-head button:focus-visible{outline:2px solid var(--field-blue,#002FA7);outline-offset:2px}
.thou-standalone-sec{max-width:720px;margin:0 0 22px}
.thou-standalone-sec h2{font-size:0.8125rem;text-transform:uppercase;letter-spacing:.05em;color:var(--ink2,#4c4c4c);margin:0 0 8px}
.thou-standalone-card{padding:12px 14px;border:1px solid var(--rule,#e5e5e5);border-radius:8px;margin-bottom:10px}
.thou-standalone-title{font-weight:600;margin-bottom:4px}
.thou-standalone-meta,.thou-standalone-note{font-size:0.8125rem;color:var(--ink2,#4c4c4c);margin:4px 0}
.thou-standalone-text a{color:var(--field-blue,#002FA7);text-decoration:underline;font-size:0.8125rem}
.thou-standalone-text[hidden]{display:none}
</style>
</head>
<body>
<div id="root"></div>
<script type="module">
${bundle}
</script>
</body>
</html>
`;

  mkdirSync(dirname(outPath), { recursive: true });
  writeFileSync(outPath, html, "utf8");
  return { outPath, bytes: Buffer.byteLength(html, "utf8") };
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const args = process.argv.slice(2);
  let briefingPath = join(here, "fixtures/briefing.json");
  let outPath = join(here, "dist/field.html");
  for (let i = 0; i < args.length; i++) {
    if (args[i] === "--out" && args[i + 1]) {
      outPath = resolve(args[++i]);
    } else if (!args[i].startsWith("--")) {
      briefingPath = resolve(args[i]);
    } else {
      console.error("Usage: node field/build.mjs [briefing.json] [--out /path/to/field.html]");
      process.exit(2);
    }
  }
  const { outPath: wrote, bytes } = buildStandaloneHtml({ briefingPath, outPath });
  console.log(`wrote ${wrote} (${(bytes / 1024).toFixed(1)} KB)`);
}
