import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { buildStandaloneHtml } from "../build.mjs";

test("buildStandaloneHtml produces a self-contained HTML file with no external host dependencies", (t) => {
  const dir = mkdtempSync(join(tmpdir(), "thou-field-html-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const outPath = join(dir, "field.html");
  const { bytes } = buildStandaloneHtml({ outPath });
  assert.ok(bytes > 10_000);
  const html = readFileSync(outPath, "utf8");
  assert.ok(html.includes("<!doctype html>"));
  assert.ok(html.includes("thou-field-root"));
  assert.ok(html.includes("Ship the offline sync beta before Friday"));
  // Zero leftover Buzz / Me plugin coupling.
  assert.equal(html.includes("me-md"), false);
  assert.equal(html.includes("Back to Buzz"), false);
  assert.equal(html.includes("innerHTML"), false);

  // Bundled inline module must parse cleanly as JavaScript (no duplicate bindings).
  const match = /<script type="module">\n([\s\S]*?)\n<\/script>/.exec(html);
  assert.ok(match, "expected inline module script");
  assert.doesNotThrow(() => new Function(match[1]));
});
